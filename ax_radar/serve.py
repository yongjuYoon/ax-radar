"""Read-only page server: answers `/` and `/index.html`, never maps a path to a file, keeps no access log."""
import sys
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
        timeout = 10  # seconds; a silent client must not hold a thread forever

        def version_string(self) -> str:
            return self.server_version

        def end_headers(self) -> None:
            # Also covers responses built by http.server itself (send_error: 501, 400, ...).
            for name, value in HEADERS:
                self.send_header(name, value)
            super().end_headers()

        def _send(self, status: int, content_type: str, body: str) -> None:
            data = body.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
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
            except Exception as error:
                lines = str(error).strip().splitlines()
                first = lines[0] if lines else ""
                print(f"오류: 화면을 만들 수 없음: {type(error).__name__}: {first}", file=sys.stderr)
                # Only the messages of our own errors are safe to show; others may hold file paths.
                shown = f"오류: {first}" if isinstance(error, (ValueError, yaml.YAMLError)) else "오류: 화면을 만들 수 없음"
                self._send(500, "text/plain; charset=utf-8", shown + "\n")
                return
            self._send(200, "text/html; charset=utf-8", page)

        do_GET = _respond
        do_HEAD = _respond

        def log_message(self, format, *args):
            pass

    return Handler


class QuietServer(ThreadingHTTPServer):
    def handle_error(self, request, client_address) -> None:
        """Write nothing: no client address and no traceback (disconnects are routine)."""


def make_server(host: str, port: int, build: Callable[[], str]) -> ThreadingHTTPServer:
    """Bind only; the caller runs `serve_forever`."""
    return QuietServer((host, port), make_handler(build))
