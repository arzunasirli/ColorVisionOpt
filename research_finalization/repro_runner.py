"""R2 reproduction runner (stdlib only). Executes ONE matrix command in a scratch clone and writes a receipt.

    python3 research_finalization/repro_runner.py --clone CLONE --row 3 --label "..." --out RECEIPTS \
        --cmd 'PYTHONPATH=src:. .venv/bin/python -B -m triobjective.run_math5' [--timeout 900] [--keep]

Safety: refuses to run unless CLONE is a git clone whose path contains 'scratchpad' (never the real repo).
After the command it (1) records wall time and peak RSS (/usr/bin/time -l), (2) compares every tracked file the
command changed against its HEAD version, ignoring timing/provenance fields, (3) saves the regenerated files outside
the repo, and (4) restores the clone to HEAD (tracked files) and removes new untracked files, so the next row starts
from the accepted state. Unless --keep.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
import subprocess
import sys
import time
from pathlib import Path

VOLATILE = re.compile(r"(time|runtime|wall|elapsed|seconds|_s$|^s$|rss|mem|date|stamp|platform|version|python|host|"
                      r"speedup|per_second|rate|duration|throughput|cpu|pid|workers)", re.I)
REL_TOL = 1e-9


def sh(cmd, cwd, **kw):
    return subprocess.run(cmd, cwd=cwd, shell=isinstance(cmd, str), capture_output=True, text=True, errors="replace", **kw)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def walk(a, b, path, diffs, ignored):
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b), key=str):
            p = f"{path}/{k}"
            if VOLATILE.search(str(k)):
                if k in a and k in b and a[k] != b[k]:
                    ignored.append(p)
                continue
            if k not in a or k not in b:
                diffs.append((p, "missing in " + ("new" if k in a else "accepted")))
            else:
                walk(a[k], b[k], p, diffs, ignored)
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            diffs.append((path, f"length {len(a)} vs {len(b)}"))
        for i, (x, y) in enumerate(zip(a, b)):
            walk(x, y, f"{path}[{i}]", diffs, ignored)
    elif isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool):
        if a != b and abs(a - b) > REL_TOL * max(1.0, abs(a), abs(b)):
            diffs.append((path, f"{a!r} vs {b!r}"))
    elif a != b:
        diffs.append((path, f"{str(a)[:60]!r} vs {str(b)[:60]!r}"))


def load(path_or_text, name):
    if name.endswith(".json"):
        return json.loads(path_or_text)
    rows = list(csv.reader(io.StringIO(path_or_text)))
    head = rows[0] if rows else []
    return [dict(zip(head, r)) for r in rows[1:]] if rows else []


def compare_file(clone, rel):
    new = (clone / rel).read_text(errors="replace") if (clone / rel).exists() else None
    old = sh(["git", "show", f"HEAD:{rel}"], clone).stdout
    out = {"file": rel, "accepted_sha256": hashlib.sha256(old.encode()).hexdigest() if old else None,
           "new_sha256": sha(clone / rel) if new is not None else None}
    if new is None:
        out["verdict"] = "deleted"
        return out
    if new == old:
        out["verdict"] = "byte_identical"
        return out
    if rel.endswith((".json", ".csv")):
        try:
            a, b = load(old, rel), load(new, rel)
            diffs, ignored = [], []
            walk(a, b, "", diffs, ignored)
            out["volatile_fields_differing"] = len(ignored)
            out["substantive_differences"] = len(diffs)
            out["first_differences"] = diffs[:8]
            out["verdict"] = "equal_up_to_volatile_fields" if not diffs else "DIFFERS"
            return out
        except Exception as e:  # unparsable
            out["note"] = f"compare error: {e}"
    out["verdict"] = "changed_unparsed"
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--clone", required=True)
    ap.add_argument("--row", required=True)
    ap.add_argument("--label", default="")
    ap.add_argument("--out", required=True)
    ap.add_argument("--cmd", required=True)
    ap.add_argument("--timeout", type=int, default=900)
    ap.add_argument("--regen", default=None, help="directory outside the repo to keep regenerated files")
    ap.add_argument("--keep", action="store_true")
    a = ap.parse_args()
    clone = Path(a.clone).resolve()
    if "scratchpad" not in str(clone) or not (clone / ".git").exists():
        sys.exit("refusing: not a scratch clone")
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    tag = f"row{a.row}"
    log = out / f"{tag}.log"
    head = sh("git rev-parse HEAD", clone).stdout.strip()
    pre = sh("git status --porcelain", clone).stdout
    t0 = time.time()
    try:
        p = subprocess.run(f"/usr/bin/time -l bash -c {json.dumps(a.cmd)}", cwd=clone, shell=True,
                           capture_output=True, text=True, timeout=a.timeout)
        rc, so, se, to = p.returncode, p.stdout, p.stderr, False
    except subprocess.TimeoutExpired as e:
        rc, so, se, to = -9, (e.stdout or b"").decode() if isinstance(e.stdout, bytes) else (e.stdout or ""), \
            (e.stderr or b"").decode() if isinstance(e.stderr, bytes) else (e.stderr or ""), True
    wall = time.time() - t0
    log.write_text(f"$ {a.cmd}\n--- stdout ---\n{so}\n--- stderr ---\n{se}\n")
    m = re.search(r"(\d+)\s+maximum resident set size", se)
    rss_mb = int(m.group(1)) / 2**20 if m else None
    changed = [l[3:] for l in sh("git status --porcelain", clone).stdout.splitlines()
               if l[3:] and not l[3:].startswith("research_finalization")]
    tracked_changed = [l[3:] for l in sh("git status --porcelain", clone).stdout.splitlines()
                       if l[:2].strip() == "M"]
    untracked = [l[3:] for l in sh("git status --porcelain", clone).stdout.splitlines() if l.startswith("??")
                 and not l[3:].startswith("research_finalization")]
    comps = [compare_file(clone, f) for f in tracked_changed]
    if a.regen:
        r = Path(a.regen) / tag
        r.mkdir(parents=True, exist_ok=True)
        for f in tracked_changed + untracked:
            src = clone / f
            if src.is_file():
                dst = r / f
                dst.parent.mkdir(parents=True, exist_ok=True)
                dst.write_bytes(src.read_bytes())
    receipt = {"row": a.row, "label": a.label, "command": a.cmd, "clone_head": head, "return_code": rc,
               "timed_out": to, "wall_s": round(wall, 2), "peak_rss_mb": round(rss_mb, 1) if rss_mb else None,
               "tracked_files_changed": len(tracked_changed), "new_untracked_files": untracked[:30],
               "file_comparisons": comps, "preexisting_dirty_state": pre.strip()[:300],
               "log": str(log.name), "stdout_tail": so[-1500:]}
    (out / f"{tag}.json").write_text(json.dumps(receipt, indent=1) + "\n")
    if not a.keep:
        sh("git checkout -q -- .", clone)
        sh("git clean -fdq -- . ':!research_finalization'", clone)
    print(json.dumps({k: receipt[k] for k in ("row", "return_code", "wall_s", "peak_rss_mb", "tracked_files_changed")}))
    for c in comps:
        print(" ", c["verdict"], c["file"], c.get("substantive_differences", ""), c.get("first_differences", "")[:3] if c.get("first_differences") else "")
    print(so[-1200:])


if __name__ == "__main__":
    main()
