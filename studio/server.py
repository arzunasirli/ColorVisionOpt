"""Local server for the ColorVisionOpt research studio (standard library only).

Serves the static client from studio/web/ and the accepted dashboard renders read-only from
experiments/phase3a/renders/ under /renders/. Binds to 127.0.0.1 only.

Live engine API (Studio B), all JSON:
    GET  /api/examples                 bundled example interfaces
    GET  /api/jobs                     recent jobs
    POST /api/jobs                     submit {mode: analyze|optimize, source: {example}|{files}, options}
                                       or a review/approval job {mode: optimize, parent: <job id>, review: {...}, options?}
    GET  /api/jobs/<id>/export/css     verified CSS; refused (409) unless the engine confirms ready_to_apply
    GET  /api/jobs/<id>/export/report  diagnostic JSON report (labelled not application-ready when blocked)
    GET  /api/jobs/<id>                status, analysis and result summary
    GET  /api/jobs/<id>/files/<png>    generated renders (PNG only; uploaded HTML/CSS is never served)
    POST /api/jobs/<id>/cancel         stop a running job
Approvals exist only as bound review jobs; there is no separate approval endpoint.

Usage (repository root):
    python3 studio/server.py [--port 8765]
"""

import argparse
import json
import re
import sys
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "studio" / "web"
RENDERS = ROOT / "experiments" / "phase3a" / "renders"
RENDER_NAME = re.compile(r"^[a-z0-9_-]+\.png$")
MAX_BODY = 3 * 1024 * 1024

sys.path.insert(0, str(ROOT / "studio"))
import jobs as jobs_mod  # noqa: E402

JOBS = None


class StudioHandler(SimpleHTTPRequestHandler):
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map, ".js": "text/javascript", ".json": "application/json"}

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        super().end_headers()

    def _json(self, code, payload):
        body = json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = unquote(urlsplit(self.path).path)
        if path.startswith("/api/"):
            return self._api_get(path)
        if path.startswith("/renders/"):
            name = path[len("/renders/"):]
            target = RENDERS / name
            if not RENDER_NAME.match(name) or not target.is_file():
                return self._json(404, {"error": "render not found", "name": name})
            data = target.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "image/png")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return None
        return super().do_GET()

    def _download(self, code, data, ctype, filename, extra):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        for k, v in extra.items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)
        return None

    def _api_get(self, path):
        parts = path.strip("/").split("/")
        if parts == ["api", "examples"]:
            return self._json(200, jobs_mod.examples())
        if parts == ["api", "jobs"]:
            return self._json(200, JOBS.list("include_test=1" in (urlsplit(self.path).query or "")))
        if len(parts) == 3 and parts[1] == "jobs":
            job = JOBS.get(parts[2])
            return self._json(200, job) if job else self._json(404, {"error": "unknown job"})
        if len(parts) == 5 and parts[1] == "jobs" and parts[3] == "export" and parts[4] in ("css", "report"):
            try:
                if parts[4] == "css":
                    data, extra = JOBS.export_css(parts[2])
                    return self._download(200, data, "text/css; charset=utf-8", f"colorvisionopt-{parts[2]}.css", extra)
                body = json.dumps(JOBS.export_report(parts[2]), indent=1).encode()
                return self._download(200, body, "application/json", f"colorvisionopt-{parts[2]}-report.json", {})
            except jobs_mod.NotFound as exc:
                return self._json(404, {"error": str(exc)})
            except jobs_mod.ExportRefused as exc:
                return self._json(409, {"error": "export refused", "outcome": "NOT_READY", "reasons": exc.reasons})
        if len(parts) == 5 and parts[1] == "jobs" and parts[3] == "files":
            data = JOBS.artifact(parts[2], parts[4])
            if data is None:
                return self._json(404, {"error": "artifact not found"})
            self.send_response(200)
            self.send_header("Content-Type", "image/png")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return None
        return self._json(501, {"error": "Unknown endpoint."})

    def do_POST(self):
        path = unquote(urlsplit(self.path).path)
        host = self.headers.get("Host", "")
        origin = self.headers.get("Origin")
        if origin is not None and origin != f"http://{host}":
            return self._json(403, {"error": "cross-origin request refused"})
        if not self.headers.get("Content-Type", "").startswith("application/json"):
            return self._json(415, {"error": "send application/json"})
        length = int(self.headers.get("Content-Length") or 0)
        if length > MAX_BODY:
            return self._json(413, {"error": f"request body exceeds {MAX_BODY // 2**20} MB"})
        try:
            body = json.loads(self.rfile.read(length) or b"{}")
        except ValueError:
            return self._json(400, {"error": "invalid JSON"})
        parts = path.strip("/").split("/")
        if parts == ["api", "jobs"]:
            try:
                return self._json(202, {"id": JOBS.submit(body if isinstance(body, dict) else {})})
            except jobs_mod.InputError as exc:
                return self._json(400, {"error": str(exc), "outcome": "INVALID_INPUT"})
            except jobs_mod.NotFound as exc:
                return self._json(404, {"error": str(exc), "outcome": "NOT_FOUND"})
            except jobs_mod.Busy as exc:
                return self._json(409, {"error": str(exc), "outcome": "BUSY"})
        if len(parts) == 4 and parts[1] == "jobs" and parts[3] == "cancel":
            return self._json(202 if JOBS.cancel(parts[2]) else 409, {"id": parts[2]})
        return self._json(501, {"error": "Unknown endpoint. Approvals are submitted as review jobs through POST /api/jobs."})

    def log_message(self, fmt, *args):  # quiet, single-line logs
        print("[studio]", self.address_string(), fmt % args)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--port", type=int, default=8765)
    args = ap.parse_args()
    if not (WEB / "data" / "manifest.json").is_file():
        raise SystemExit("Prepared data missing: run `python3 -B studio/prepare_data.py` first.")
    global JOBS
    JOBS = jobs_mod.JobManager()
    server = ThreadingHTTPServer(("127.0.0.1", args.port), partial(StudioHandler, directory=str(WEB)))
    print(f"ColorVisionOpt Studio: http://127.0.0.1:{args.port}/  (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
