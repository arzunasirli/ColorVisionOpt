"""Job manager for live analysis and optimization (standard library only).

- One active job at a time; a second submission is refused with an explicit "busy" error.
- Each job gets its own directory under studio/runtime/jobs/<id>/ with input/ (validated copies only) and out/.
- The worker runs in its own process group with CPU, file-size and open-file limits; a watchdog enforces a wall-clock
  limit and a resident-memory limit and kills the whole group on breach (TIMEOUT / RESOURCE_LIMIT outcomes).
- Uploaded files: at most one HTML entry plus CSS files, flat names, UTF-8 text, size-limited. Archives are refused.
"""

import hashlib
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


class NotFound(LookupError):
    pass


class ExportRefused(RuntimeError):
    def __init__(self, reasons):
        super().__init__("; ".join(reasons))
        self.reasons = reasons


DECISIONS = ("accept", "reject", "defer")
REVIEW_KEYS = {"decisions", "group_decisions", "category_decisions", "approve_design", "acknowledge_unsupported"}
JOB_ID = re.compile(r"[0-9a-f]{12}")
MAX_DECISIONS = 2000


HEX_RE = re.compile(r"^#[0-9a-f]{6}$")
MAX_GROUPS, MAX_GROUP_COLORS = 6, 12


def validate_groups(groups):
    """User-confirmed categorical colour groups: every pair of colours in a group must stay distinguishable."""
    if groups is None:
        return []
    if not isinstance(groups, list) or len(groups) > MAX_GROUPS:
        raise InputError(f"categorical_groups must be a list of at most {MAX_GROUPS} groups.")
    out, seen = [], set()
    for g in groups:
        if not isinstance(g, dict) or set(g) - {"name", "property", "colors"}:
            raise InputError("Each colour group needs a name, a paint property and a list of colours.")
        name, prop, colors = g.get("name"), g.get("property", "background-color"), g.get("colors")
        if not isinstance(name, str) or not 0 < len(name.strip()) <= 60:
            raise InputError("Each colour group needs a short name.")
        if not isinstance(prop, str) or not re.fullmatch(r"[a-z-]{1,32}", prop):
            raise InputError(f"Unsupported paint property {prop!r}.")
        if not isinstance(colors, list) or not all(isinstance(c, str) and HEX_RE.match(c.lower()) for c in colors):
            raise InputError("Colours must be given as #rrggbb values.")
        colors = sorted({c.lower() for c in colors})
        if not 2 <= len(colors) <= MAX_GROUP_COLORS:
            raise InputError(f"A colour group needs 2 to {MAX_GROUP_COLORS} different colours.")
        for c in colors:
            if (prop, c) in seen:
                raise InputError(f"Colour {c} appears in more than one group.")
            seen.add((prop, c))
        out.append({"name": name.strip(), "property": prop, "colors": colors})
    return out


def config_sha256(options):
    core = {k: options.get(k) for k in ("objective", "policy", "role_budget", "group_roles")}
    if options.get("categorical_groups"):
        core["categorical_groups"] = options["categorical_groups"]   # confirmed relations change the optimization problem
    return hashlib.sha256(json.dumps(core, sort_keys=True).encode()).hexdigest()


def _table(name, value):
    if not isinstance(value, dict) or len(value) > MAX_DECISIONS:
        raise InputError(f"review.{name} must be an object with at most {MAX_DECISIONS} entries.")
    out = {}
    for k, v in value.items():
        if not isinstance(k, str) or not 0 < len(k) <= 64 or not isinstance(v, str) or len(v) > 16:
            raise InputError(f"review.{name} entries must map identifiers to short text values.")
        out[k] = v          # unknown ids or values are passed on so the engine reports them as stale or invalid
    return out


def validate_review(review, parent_review, parent_design_roles):
    """Normalise a review/approval request. Decisions not mentioned are inherited from the parent job and listed as such;
    design approvals and the unsupported-context acknowledgement are never inherited (they bind to one result)."""
    review = {} if review is None else review
    if not isinstance(review, dict):
        raise InputError("review must be an object.")
    extra = set(review) - REVIEW_KEYS
    if extra:
        raise InputError(f"Unknown review fields: {', '.join(sorted(extra))}.")
    out, inherited = {}, []
    for key in ("decisions", "group_decisions", "category_decisions"):
        if key in review:
            out[key] = _table(key, review[key])
        else:
            out[key] = dict((parent_review or {}).get(key, {}))
            if out[key]:
                inherited.append(key)
    design = review.get("approve_design", [])
    if not isinstance(design, list) or not all(isinstance(r, str) for r in design):
        raise InputError("review.approve_design must be a list of role identifiers.")
    unknown = sorted(set(design) - set(parent_design_roles))
    if unknown:
        raise InputError(f"Design approvals refer to changes that this result does not contain: {', '.join(unknown)}.")
    out["approve_design"] = sorted(set(design))
    ack = review.get("acknowledge_unsupported", False)
    if not isinstance(ack, bool):
        raise InputError("review.acknowledge_unsupported must be true or false.")
    out["acknowledge_unsupported"] = ack
    return out, inherited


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
    return {"objective": order, "order": ORDERS[order], "policy": policy, "role_budget": budget, "group_roles": grouping,
            "categorical_groups": validate_groups(opts.get("categorical_groups"))}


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
        parent = body.get("parent")
        parent_params = parent_summary = None
        if parent is not None:
            if mode != "optimize":
                raise InputError("Review and approval requests must use mode 'optimize'.")
            if not isinstance(parent, str) or not JOB_ID.fullmatch(parent) or not (RUNTIME / parent / "params.json").is_file():
                raise NotFound(f"Unknown parent job {parent!r}.")
            parent_params = json.loads((RUNTIME / parent / "params.json").read_text())
            sp = RUNTIME / parent / "out" / "summary.json"
            if parent_params["mode"] != "optimize" or not sp.is_file() or not (RUNTIME / parent / "out" / "engine_result.json").is_file():
                raise InputError("The parent job has no optimization result to review.")
            parent_summary = json.loads(sp.read_text())
            if not (parent_summary.get("fingerprints") or {}).get("result"):
                raise InputError("The parent result carries no fingerprints, so approvals cannot be bound to it.")
            if not self._state(parent).get("final"):
                raise InputError("The parent job has not finished.")
            given = body.get("options") or {}
            if not isinstance(given, dict):
                raise InputError("options must be an object.")
            base = {k: parent_params["options"].get(k) for k in ("objective", "policy", "role_budget", "group_roles", "categorical_groups")}
            body = {**body, "options": {**base, **given}}      # options not mentioned stay as in the parent
        source_job = body.get("source_job")
        if source_job is not None:
            if parent is not None:
                raise InputError("Use either parent (review) or source_job (new run on an analysed interface), not both.")
            if not isinstance(source_job, str) or not JOB_ID.fullmatch(source_job) or not (RUNTIME / source_job / "params.json").is_file():
                raise NotFound(f"Unknown source job {source_job!r}.")
            if not self._state(source_job).get("final") or not (RUNTIME / source_job / "out" / "analysis.json").is_file():
                raise InputError("The source job has no finished analysis.")
        opts = validate_options(body.get("options"))
        review = inherited = None
        if parent is not None:
            roles = [c["role"] for c in parent_summary.get("design_property_changes") or []]
            review, inherited = validate_review(body.get("review"), parent_params.get("review"), roles)
            src = {"files": None}
        else:
            src = body.get("source") or {}
        if parent is not None or source_job is not None:
            origin = parent if parent is not None else source_job
            op = parent_params if parent is not None else json.loads((RUNTIME / origin / "params.json").read_text())
            pin = RUNTIME / origin / "input"
            entry = op["entry"]
            files = {str(f.relative_to(pin)): f.read_bytes() for f in sorted(pin.rglob("*")) if f.is_file()}
            label = op["label"]
            if parent is None:
                src = {"example": op["source"]} if op["source"] != "upload" else {"files": None}
        elif "example" in src:
            ex = {e["id"]: e for e in examples()}.get(src["example"])
            if not ex:
                raise InputError(f"Unknown example {src['example']!r}.")
            entry, files = "index.html", {n: (EXAMPLES / ex["id"] / n).read_bytes() for n in ex["files"]}
            label = ex["title"]
        elif "files" in src and src["files"] is not None:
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
            params = {"id": jid, "mode": mode, "entry": entry, "label": label,
                      "source": parent_params["source"] if parent is not None else src.get("example", "upload"), "source_job": source_job,
                      "options": opts, "parent": parent, "review": review, "review_inherited": inherited,
                      "config_sha256": config_sha256(opts), "test": bool(os.environ.get("STUDIO_TEST_JOBS")), "parent_config_sha256": parent_params and config_sha256(parent_params["options"]), "engine_budget_s": ENGINE_BUDGET_S, "wall_limit_s": WALL_LIMIT_S,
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
        if not JOB_ID.fullmatch(jid) or not job.is_dir():
            return None
        params = json.loads((job / "params.json").read_text())
        out = {"id": jid, "params": {k: params.get(k) for k in ("mode", "label", "source", "options", "engine_budget_s", "wall_limit_s", "memory_limit_mb", "created",
                                                                 "parent", "source_job", "review", "review_inherited", "config_sha256")},
               "status": self._state(jid), "files": sorted(p.name for p in (job / "out").glob("*.png")) if (job / "out").is_dir() else []}
        for name in ("analysis", "summary"):
            p = job / "out" / f"{name}.json"
            if p.is_file():
                out[name] = json.loads(p.read_text())
        return out

    def list(self, include_test=False):
        jobs = []
        for d in sorted(RUNTIME.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True)[:KEEP_JOBS]:
            if (d / "params.json").is_file():
                p = json.loads((d / "params.json").read_text())
                if p.get("test") is not False and not include_test:   # test jobs, and legacy jobs recorded before this marker, are not user history
                    continue
                jobs.append({"id": d.name, "mode": p["mode"], "label": p["label"], "created": p["created"], "status": self._state(d.name)})
        return jobs

    def artifact(self, jid, name):
        if not re.fullmatch(r"[0-9a-f]{12}", jid) or not re.fullmatch(r"[a-z]+(-render)?(-(protanopia|deuteranopia|tritanopia))?\.png", name):
            return None
        p = RUNTIME / jid / "out" / name
        return p.read_bytes() if p.is_file() else None

    # ------------------------------------------------------------------ exports (readiness is enforced here, not in the browser)
    def _finished_result(self, jid):
        if not isinstance(jid, str) or not JOB_ID.fullmatch(jid) or not (RUNTIME / jid / "params.json").is_file():
            raise NotFound("unknown job")
        job = RUNTIME / jid
        if not self._state(jid).get("final"):
            raise ExportRefused(["The job is still running."])
        sp, ep = job / "out" / "summary.json", job / "out" / "engine_result.json"
        if not sp.is_file() or not ep.is_file():
            raise ExportRefused([f"The job produced no optimization result ({self._state(jid).get('outcome')})."])
        return job, json.loads((job / "params.json").read_text()), json.loads(sp.read_text()), json.loads(ep.read_text())

    @staticmethod
    def _application_blockers(params, summary, engine):
        """Independent re-check from the engine's own result file; the stored summary flag is never trusted on its own."""
        rd = engine.get("readiness") or {}
        reasons = list(rd.get("blocking_reasons") or [])
        if rd.get("ready_to_apply") is not True:
            reasons.append("The engine does not report ready_to_apply.")
        if not (rd.get("independent_verification") or {}).get("passed"):
            reasons.append("The independent fresh-page verification has not passed.")
        if not engine.get("palette"):
            reasons.append("The engine produced no palette.")
        pc = params.get("parent_config_sha256")
        if pc and pc != params.get("config_sha256"):
            reasons.append("The approvals were made for a different configuration than the one used for this result.")
        if (summary.get("application") or {}).get("ready") is not True:
            reasons.append("The Studio verification record does not mark this result application-ready.")
        return list(dict.fromkeys(reasons))

    def export_css(self, jid):
        job, params, summary, engine = self._finished_result(jid)
        reasons = self._application_blockers(params, summary, engine)
        css = Path(engine.get("css_override_path") or "")
        expected = (summary.get("application") or {}).get("css_sha256")
        if not reasons:
            if not css.is_file() or not css.resolve().is_relative_to((job / "out").resolve()):
                reasons.append("The verified CSS file is missing.")
            elif hashlib.sha256(css.read_bytes()).hexdigest() != expected:
                reasons.append("The CSS file no longer matches the verified result.")
        if reasons:
            raise ExportRefused(reasons)
        return css.read_bytes(), {"X-CVO-Result-Fingerprint": summary["fingerprints"]["result"], "X-CVO-CSS-SHA256": expected,
                                  "X-CVO-Source-SHA256": summary["fingerprints"]["source_sha256"]}

    def export_report(self, jid):
        job, params, summary, engine = self._finished_result(jid)
        blockers = self._application_blockers(params, summary, engine)
        ready = not blockers
        opt = params["options"]
        rd = summary.get("readiness") or {}
        return {
            "label": "APPLICATION-READY: verified by the engine" if ready else "DIAGNOSTIC REPORT ONLY - NOT APPLICATION-READY",
            "application_ready": ready, "blocking_reasons": blockers,
            "job": {"id": jid, "source": params["label"], "parent_job": params.get("parent"), "created": params["created"],
                    "outcome": self._state(jid).get("outcome"), "wall_s": self._state(jid).get("wall_s")},
            "configuration": {"objective_order": opt["objective"], "semantic_policy": opt["policy"], "role_budget": opt["role_budget"],
                              "safe_grouping": opt["group_roles"], "config_sha256": params["config_sha256"]},
            "solver": {"engine_status": summary.get("engine_status"), **(summary.get("solver") or {}), "abstain_reason": summary.get("abstain_reason")},
            "objectives": {"encoded_vector": summary.get("objectives_encoded"), "worst_case_cvd_delta_e00": summary.get("worst_case_cvd_de00"),
                           "fidelity_delta_e00": summary.get("fidelity_de00"),
                           "modeled_power_uW_per_pixel": {k: (None if v is None else v * 1000) for k, v in ((summary.get("power") or {}).get("worker_full_render_mw_per_px") or {}).items()},
                           "modeled_power_engine_full_render_uW_per_pixel": None if (summary.get("power") or {}).get("engine_full_render_mw_per_px") is None else summary["power"]["engine_full_render_mw_per_px"] * 1000,
                           "modeled_power_note": "Historical HTC Nexus One PowerTutor model at brightness 255; a model estimate, not a measurement. The encoded integer objective is a role-area approximation specific to this page."},
            "verification": {"contrast": summary.get("contrast"), "semantic": summary.get("semantic"), "independent_fresh_page": rd.get("independent_verification"),
                             "scope": ["Supported, rendered contrast contexts of the default page state at up to three scroll positions.",
                                       "Detected semantic state relations and non-collapse floors, audited on computed paints.",
                                       "Markup, text, element geometry and canvas content unchanged.",
                                       "An independent fresh-page re-check of the generated CSS (readiness only)."]},
            "review": {"decisions": params.get("review"), "inherited_from_parent": params.get("review_inherited"),
                       "decisions_applied": (summary.get("review") or {}).get("decisions_applied"), "pending_review_items": rd.get("pending_review_items"),
                       "pending_design_approvals": rd.get("pending_design_approvals"), "unsupported_acknowledged": rd.get("unsupported_acknowledged"),
                       "approval_binding": summary.get("approval_binding")},
            "fingerprints": summary.get("fingerprints"),
            "palette_changes": [{"role": k, "from": (summary.get("original_roles") or {}).get(k, {}).get("hex"), "to": v.get("hex"), "alpha": v.get("alpha")}
                                for k, v in (summary.get("palette") or {}).items() if (summary.get("original_roles") or {}).get(k, {}).get("hex") != v.get("hex")],
            "unsupported_contexts": summary.get("unsupported_contexts"), "design_property_changes": summary.get("design_property_changes"),
            "limitations": [
                "Colour-vision deficiency is simulated (Machado protan and deutan, Brettel tritan); no human outcomes were measured.",
                "Power values are modeled for a historical device; no energy or battery saving is claimed.",
                "Contrast and semantic checks cover detected, supported contexts of the default state; this is not a WCAG conformance audit.",
                "Unsupported contexts keep their original colours and are not validated.",
                "Optimality statements refer to the encoded candidate-domain problem, not to all possible colours.",
            ],
        }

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
