"""Fetch (or verify) the four third-party archives read by `external_validation/phase4a/analyze.py`.

    python3 external_validation/fetch_raw.py            # download missing files, verify SHA-256
    python3 external_validation/fetch_raw.py --verify-only
    python3 external_validation/fetch_raw.py --only regan.zip osf-data.zip

URLs, sizes and hashes come from `dataset_inventory.json` (the archives' `local_name` entries). Files land in
`external_validation/raw/`, which is git-ignored: **do not redistribute them** (see ACQUISITION.md for each licence;
the OSF deposit declares none). A file whose SHA-256 does not match is deleted and the run fails. The Zenodo archive
also has its publisher MD5 checked. `curl` is tried first because some Python builds cannot verify TLS behind a proxy;
`urllib` is the fallback. Standard library only.
"""

import argparse
import hashlib
import json
import subprocess
import sys
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
RAW = HERE / "raw"
NEEDED = ("osf-data.zip", "osf-code.zip", "regan.zip", "open_data.zip")


def entries():
    inv = json.loads((HERE / "dataset_inventory.json").read_text())
    out = {}
    for ds in inv["datasets"]:
        for f in ds.get("files", []):
            name = Path(f["local_name"]).name
            if name in NEEDED:
                out[name] = f
    missing = set(NEEDED) - set(out)
    if missing:
        sys.exit(f"inventory lacks entries for {sorted(missing)}")
    return out


def digest(path, algo):
    h = hashlib.new(algo)
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def download(url, dest):
    r = subprocess.run(["curl", "-fsSL", "--max-time", "900", "-o", str(dest), url], capture_output=True)
    if r.returncode == 0:
        return
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "cvo-research-client"}), timeout=120) as resp, \
            open(dest, "wb") as out:
        out.write(resp.read())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--verify-only", action="store_true")
    ap.add_argument("--only", nargs="*", default=None)
    a = ap.parse_args()
    RAW.mkdir(exist_ok=True)
    bad = 0
    for name, f in entries().items():
        if a.only and name not in a.only:
            continue
        dest = RAW / name
        if not dest.exists() and not a.verify_only:
            print(f"downloading {name} ({f['bytes']:,} bytes)", flush=True)
            download(f["download_url"], dest)
        if not dest.exists():
            print(f"MISSING  {name}")
            bad += 1
            continue
        ok = digest(dest, "sha256") == f["sha256"]
        if ok and f.get("publisher_md5"):
            ok = digest(dest, "md5") == f["publisher_md5"]
        print(("OK       " if ok else "MISMATCH ") + name)
        if not ok:
            bad += 1
            if not a.verify_only:
                dest.unlink()
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
