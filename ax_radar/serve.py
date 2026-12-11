"""Read-only page server: answers `/` and `/index.html`, never maps a path to a file, keeps no access log."""
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import yaml

from ax_radar.site import CSP

HEADERS = (
    ("Content-Security-Policy", CSP),
    ("Referrer-Policy", "no-referrer"),
    ("X-Content-Type-Options", "nosniff"),
    ("Cache-Control", "no-store"),
)
PAGE_PATHS = ("/", "/index.html")


def make_handler(build: Callable[[], str]) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        server_version = "ax-radar"
        sys_version = ""

        def version_string(self) -> str:
            return self.server_version

        def _send(self, status: int, content_type: str, body: str) -> None:
            data = body.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            for name, value in HEADERS:
                self.send_header(name, value)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(data)

        def _respond(self) -> None:
            # `self.path` has a leading `//` collapsed by http.server; judge the path as sent.
            parts = self.requestline.split()
            raw = parts[1] if len(parts) == 3 else self.path
            if raw.split("?", 1)[0] not in PAGE_PATHS:
                self._send(404, "text/plain; charset=utf-8", "찾을 수 없음\n")
                return
            try:
                page = build()
            except (ValueError, OSError, yaml.YAMLError) as error:
                lines = str(error).splitlines()
                self._send(500, "text/plain; charset=utf-8", f"오류: {lines[0] if lines else ''}\n")
                return
            self._send(200, "text/html; charset=utf-8", page)

        do_GET = _respond
        do_HEAD = _respond

        def log_message(self, format, *args):
            pass

    return Handler


def make_server(host: str, port: int, build: Callable[[], str]) -> ThreadingHTTPServer:
    """Bind only; the caller runs `serve_forever`."""
    return ThreadingHTTPServer((host, port), make_handler(build))
