"""Job manager for live analysis and optimization (standard library only).

- One active job at a time; a second submission is refused with an explicit "busy" error.
- Each job gets its own directory under studio/runtime/jobs/<id>/ with input/ (validated copies only) and out/.
- The worker runs in its own process group with CPU, file-size and open-file limits; a watchdog enforces a wall-clock
  limit and a resident-memory limit and kills the whole group on breach (TIMEOUT / RESOURCE_LIMIT outcomes).
- Uploaded files: at most one HTML entry plus CSS files, flat names, UTF-8 text, size-limited. Archives are refused.
"""

import json
import os
import re
import resource
import shutil
import signal
import subprocess
import threading
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT / "studio" / "runtime" / "jobs"
EXAMPLES = ROOT / "studio" / "examples"
PYTHON = Path(os.environ.get("STUDIO_ENGINE_PYTHON", ROOT / ".venv" / "bin" / "python"))

# Limits (environment overrides exist so tests can exercise the timeout and memory paths quickly)
ENGINE_BUDGET_S = float(os.environ.get("STUDIO_ENGINE_BUDGET_S", 120))   # passed to the engine as its deadline
WALL_LIMIT_S = float(os.environ.get("STUDIO_WALL_LIMIT_S", 180))         # hard kill of the worker process group
MEMORY_LIMIT_MB = float(os.environ.get("STUDIO_MEMORY_LIMIT_MB", 3072))  # resident memory of worker + Chromium
CPU_LIMIT_S = 900              # RLIMIT_CPU per process
KEEP_JOBS = 30

NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
MAX_HTML, MAX_CSS, MAX_TOTAL, MAX_FILES = 512 * 1024, 1024 * 1024, 2 * 1024 * 1024, 8
ARCHIVE_EXT = (".zip", ".tar", ".gz", ".tgz", ".bz2", ".xz", ".7z", ".rar", ".jar")
ORDERS = {"minimum_deviation": [2, 1, 3], "separation_first": [1, 2, 3]}
POLICIES = ("F5", "P")


class InputError(ValueError):
    pass


class Busy(RuntimeError):
    pass


def validate_options(opts):
    opts = opts or {}
    order = opts.get("objective", "minimum_deviation")
    policy = opts.get("policy", "F5")
    budget = opts.get("role_budget", 64)
    grouping = opts.get("group_roles", False)
    if order not in ORDERS:
        raise InputError(f"Unsupported objective order {order!r}; supported: {', '.join(ORDERS)}.")
    if policy not in POLICIES:
        raise InputError(f"Unsupported semantic policy {policy!r}; supported: F5, P.")
    if not isinstance(budget, int) or isinstance(budget, bool) or not 8 <= budget <= 256:
        raise InputError("Role budget must be an integer between 8 and 256.")
    if not isinstance(grouping, bool):
        raise InputError("Safe grouping must be true or false.")
    return {"objective": order, "order": ORDERS[order], "policy": policy, "role_budget": budget, "group_roles": grouping}


def validate_files(files):
    if not isinstance(files, dict) or not files:
        raise InputError("No files were supplied.")
    if len(files) > MAX_FILES:
        raise InputError(f"At most {MAX_FILES} files are accepted.")
    seen, html, total, out = set(), [], 0, {}
    for name, text in files.items():
        if not isinstance(name, str) or not NAME_RE.match(name) or ".." in name:
            raise InputError(f"Rejected file name {name!r}: use a flat name of letters, digits, '.', '_' or '-'.")
        low = name.lower()
        if low.endswith(ARCHIVE_EXT):
            raise InputError(f"Archives are not accepted ({name}). Upload the HTML and CSS files directly.")
        if not low.endswith((".html", ".htm", ".css")):
            raise InputError(f"Unsupported file type {name!r}: only .html, .htm and .css are accepted.")
        if low in seen:
            raise InputError(f"Duplicate file name {name!r}.")
        seen.add(low)
        if not isinstance(text, str):
            raise InputError(f"{name} must be UTF-8 text.")
        data = text.encode("utf-8")
        limit = MAX_CSS if low.endswith(".css") else MAX_HTML
        if len(data) > limit:
            raise InputError(f"{name} exceeds {limit // 1024} KB.")
        total += len(data)
        if low.endswith((".html", ".htm")):
            html.append(name)
        out[name] = data
    if total > MAX_TOTAL:
        raise InputError(f"Upload exceeds {MAX_TOTAL // 1024} KB in total.")
    if len(html) != 1:
        raise InputError(f"Exactly one HTML file is required (found {len(html)}).")
    return html[0], out


def examples():
    return json.loads((EXAMPLES / "examples.json").read_text())


class JobManager:
    def __init__(self):
        RUNTIME.mkdir(parents=True, exist_ok=True)
        self.lock = threading.Lock()
        self.active = None   # job id

    # ------------------------------------------------------------------ submission
    def submit(self, body):
        mode = body.get("mode")
        if mode not in ("analyze", "optimize"):
            raise InputError("mode must be 'analyze' or 'optimize'.")
        opts = validate_options(body.get("options"))
        src = body.get("source") or {}
        if "example" in src:
            ex = {e["id"]: e for e in examples()}.get(src["example"])
            if not ex:
                raise InputError(f"Unknown example {src['example']!r}.")
            entry, files = "index.html", {n: (EXAMPLES / ex["id"] / n).read_bytes() for n in ex["files"]}
            label = ex["title"]
        elif "files" in src:
            entry, files = validate_files(src["files"])
            label = f"Uploaded: {entry}"
        else:
            raise InputError("source must name a bundled example or supply files.")
        with self.lock:
            if self.active:
                raise Busy(f"Job {self.active} is still running; one job at a time.")
            jid = uuid.uuid4().hex[:12]
            job = RUNTIME / jid
            (job / "input").mkdir(parents=True)
            for name, data in files.items():
                target = (job / "input" / name).resolve()
                if not target.is_relative_to((job / "input").resolve()):
                    raise InputError(f"Rejected path {name!r}.")
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
            params = {"id": jid, "mode": mode, "entry": entry, "label": label, "source": src.get("example", "upload"),
                      "options": opts, "engine_budget_s": ENGINE_BUDGET_S, "wall_limit_s": WALL_LIMIT_S,
                      "memory_limit_mb": MEMORY_LIMIT_MB, "created": time.time()}
            (job / "params.json").write_text(json.dumps(params, indent=1))
            self._write_status(job, {"state": "queued", "phase": "starting", "elapsed_s": 0})
            self.active = jid
        threading.Thread(target=self._run, args=(jid,), daemon=True).start()
        self._prune()
        return jid

    # ------------------------------------------------------------------ execution
    def _run(self, jid):
        job = RUNTIME / jid
        env = {"PATH": "/usr/bin:/bin", "HOME": os.environ.get("HOME", "/tmp"), "PYTHONPATH": "src:experiments:.",
               "OPENBLAS_NUM_THREADS": "1", "VECLIB_MAXIMUM_THREADS": "1", "OMP_NUM_THREADS": "1",
               "MPLCONFIGDIR": str(ROOT / ".cache" / "phase1a" / "matplotlib"),
               "PLAYWRIGHT_BROWSERS_PATH": str(ROOT / ".cache" / "phase1a" / "chromium")}

        def limits():
            resource.setrlimit(resource.RLIMIT_CPU, (CPU_LIMIT_S, CPU_LIMIT_S))
            resource.setrlimit(resource.RLIMIT_FSIZE, (256 * 2**20, 256 * 2**20))
            soft, hard = resource.getrlimit(resource.RLIMIT_NOFILE)
            resource.setrlimit(resource.RLIMIT_NOFILE, (min(4096, hard), hard))

        t0 = time.monotonic()
        log = open(job / "worker.log", "wb")
        try:
            proc = subprocess.Popen([str(PYTHON), "-B", str(ROOT / "studio" / "engine" / "worker.py"), str(job)], cwd=ROOT, env=env,
                                    stdout=log, stderr=subprocess.STDOUT, start_new_session=True, preexec_fn=limits)
        except OSError as exc:
            with self.lock:
                self._write_status(job, {"state": "finished", "phase": "done", "outcome": "INTERNAL_ERROR", "detail": f"Could not start worker: {exc}", "final": True})
                self.active = None
            return
        outcome, peak = None, 0
        while proc.poll() is None:
            time.sleep(0.5)
            rss = self._group_rss_mb(proc.pid)
            peak = max(peak, rss)
            if time.monotonic() - t0 > WALL_LIMIT_S:
                outcome = ("TIMEOUT", f"Wall-clock limit of {WALL_LIMIT_S:.0f} s reached; the job was stopped.")
            elif rss > MEMORY_LIMIT_MB:
                outcome = ("RESOURCE_LIMIT", f"Memory limit of {MEMORY_LIMIT_MB} MB exceeded ({rss:.0f} MB); the job was stopped.")
            elif (job / "cancel").exists():
                outcome = ("CANCELLED", "Stopped at the user's request.")
            if outcome:
                self._kill(proc)
                break
        proc.wait()
        log.close()
        st = self._state(jid)
        if outcome:
            st.update(state="finished", phase="done", outcome=outcome[0], detail=outcome[1])
        elif st.get("state") != "finished":
            st.update(state="finished", phase="done", outcome="INTERNAL_ERROR",
                      detail=f"Worker exited with code {proc.returncode} without a result.")
        st.update(wall_s=round(time.monotonic() - t0, 2), group_peak_rss_mb=round(peak, 1), exit_code=proc.returncode, final=True)
        with self.lock:   # publish the final state and free the slot atomically, so "final" always means "slot free"
            self._write_status(job, st)
            if self.active == jid:
                self.active = None

    @staticmethod
    def _kill(proc):
        try:
            os.killpg(proc.pid, signal.SIGTERM)
            proc.wait(timeout=5)
        except (ProcessLookupError, subprocess.TimeoutExpired):
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass

    @staticmethod
    def _group_rss_mb(pgid):
        try:
            out = subprocess.run(["/bin/ps", "-axo", "pgid=,rss="], capture_output=True, text=True, timeout=5).stdout
        except (OSError, subprocess.TimeoutExpired):
            return 0
        return sum(int(r) for g, r in (line.split() for line in out.splitlines() if line.strip()) if int(g) == pgid) / 1024

    # ------------------------------------------------------------------ queries
    @staticmethod
    def _write_status(job, st):
        tmp = job / "status.json.tmp"
        tmp.write_text(json.dumps(st))
        tmp.replace(job / "status.json")

    @staticmethod
    def _state(jid):
        try:
            return json.loads((RUNTIME / jid / "status.json").read_text())
        except (OSError, ValueError):
            return {}

    def get(self, jid):
        job = RUNTIME / jid
        if not re.fullmatch(r"[0-9a-f]{12}", jid) or not job.is_dir():
            return None
        params = json.loads((job / "params.json").read_text())
        out = {"id": jid, "params": {k: params[k] for k in ("mode", "label", "source", "options", "engine_budget_s", "wall_limit_s", "memory_limit_mb", "created")},
               "status": self._state(jid), "files": sorted(p.name for p in (job / "out").glob("*.png")) if (job / "out").is_dir() else []}
        for name in ("analysis", "summary"):
            p = job / "out" / f"{name}.json"
            if p.is_file():
                out[name] = json.loads(p.read_text())
        return out

    def list(self):
        jobs = []
        for d in sorted(RUNTIME.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True)[:KEEP_JOBS]:
            if (d / "params.json").is_file():
                p = json.loads((d / "params.json").read_text())
                jobs.append({"id": d.name, "mode": p["mode"], "label": p["label"], "created": p["created"], "status": self._state(d.name)})
        return jobs

    def artifact(self, jid, name):
        if not re.fullmatch(r"[0-9a-f]{12}", jid) or not re.fullmatch(r"[a-z]+(-render)?(-(protanopia|deuteranopia|tritanopia))?\.png", name):
            return None
        p = RUNTIME / jid / "out" / name
        return p.read_bytes() if p.is_file() else None

    def cancel(self, jid):
        job = RUNTIME / jid
        if re.fullmatch(r"[0-9a-f]{12}", jid) and job.is_dir() and self._state(jid).get("state") != "finished":
            (job / "cancel").touch()
            return True
        return False

    def _prune(self):
        dirs = sorted((d for d in RUNTIME.iterdir() if d.is_dir()), key=lambda p: p.stat().st_mtime, reverse=True)
        for d in dirs[KEEP_JOBS:]:
            if d.name != self.active:
                shutil.rmtree(d, ignore_errors=True)
