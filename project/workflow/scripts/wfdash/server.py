"""The HTTP side of the dashboard: static files, /api, and the once-a-minute `wf.py sync`."""
from __future__ import annotations

import json
import subprocess
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from wflow.context import Context

from .snapshot import build

SCRIPTS = Path(__file__).resolve().parent.parent
STATIC = SCRIPTS.parent / "dashboard"
FILES = {"/": ("index.html", "text/html; charset=utf-8"),
         "/styles.css": ("styles.css", "text/css; charset=utf-8"),
         "/app.js": ("app.js", "text/javascript; charset=utf-8")}
_lock = threading.Lock()


def make_handler(ctx: Context) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            port = self.server.server_address[1]
            # Reject other hostnames so a web page cannot read this through DNS rebinding.
            if self.headers.get("Host") not in (f"127.0.0.1:{port}", f"localhost:{port}"):
                return self.reply(403, "text/plain", b"forbidden")
            if self.path in FILES:
                name, kind = FILES[self.path]
                return self.reply(200, kind, (STATIC / name).read_bytes())
            if self.path == "/api":
                try:
                    with _lock:
                        body = json.dumps(build(ctx)).encode()
                except Exception as exc:  # show the problem on the page instead of hanging
                    return self.reply(500, "text/plain", str(exc).encode())
                return self.reply(200, "application/json", body)
            return self.reply(404, "text/plain", b"not found")

        def reply(self, code: int, kind: str, body: bytes):
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    return Handler


def _sync_forever() -> None:
    script = str(SCRIPTS / "wf.py")
    while True:
        subprocess.run([sys.executable, script, "sync"], capture_output=True)
        time.sleep(60)


def serve(ctx: Context, port: int, open_browser: bool) -> None:
    url = f"http://127.0.0.1:{port}/"
    try:
        server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(ctx))
    except OSError:
        print(f"port {port} is busy; the dashboard is probably already running at {url}")
        return
    threading.Thread(target=_sync_forever, daemon=True).start()
    print(f"dashboard: {url}", flush=True)
    if open_browser:
        webbrowser.open(url)
    server.serve_forever()
