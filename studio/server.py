"""Local server for the ColorVisionOpt research studio (standard library only).

Serves the static client from studio/web/ and the accepted dashboard renders read-only from
experiments/phase3a/renders/ under /renders/. Binds to 127.0.0.1 only.

The /api/ prefix is reserved for the later Python backend (live optimization, uploads,
approvals, export). In this stage it returns 501 so the client never depends on it.

Usage (repository root):
    python3 studio/server.py [--port 8765]
"""

import argparse
import json
import re
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "studio" / "web"
RENDERS = ROOT / "experiments" / "phase3a" / "renders"
RENDER_NAME = re.compile(r"^[a-z0-9_-]+\.png$")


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
            return self._json(501, {"error": "The analysis backend is not part of this stage."})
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

    def log_message(self, fmt, *args):  # quiet, single-line logs
        print("[studio]", self.address_string(), fmt % args)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--port", type=int, default=8765)
    args = ap.parse_args()
    if not (WEB / "data" / "manifest.json").is_file():
        raise SystemExit("Prepared data missing: run `python3 -B studio/prepare_data.py` first.")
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
