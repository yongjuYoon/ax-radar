"""Read-only page server: answers `/` and `/index.html`, never maps a path to a file, keeps no access log."""
import sys
from collections.abc import Callable, Mapping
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


def _base_handler(headers: tuple[tuple[str, str], ...]) -> type[BaseHTTPRequestHandler]:
    class Base(BaseHTTPRequestHandler):
        server_version = "ax-radar"
        sys_version = ""
        timeout = 10  # seconds; a silent client must not hold a thread forever

        def version_string(self) -> str:
            return self.server_version

        def end_headers(self) -> None:
            # Also covers responses built by http.server itself (send_error: 501, 400, ...).
            for name, value in headers:
                self.send_header(name, value)
            super().end_headers()

        def _send(self, status: int, content_type: str, body: str, extra: tuple[tuple[str, str], ...] = ()) -> None:
            data = body.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            for name, value in extra:
                self.send_header(name, value)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(data)

        def log_message(self, format, *args):
            pass

    return Base


def make_handler(build: Callable[[], str]) -> type[BaseHTTPRequestHandler]:
    class Handler(_base_handler(HEADERS)):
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

    return Handler


MAX_BODY = 20000
# app(method, raw_path, request_headers, body, port) -> (status, content_type, text, extra_headers)
App = Callable[[str, str, Mapping[str, str], bytes, int], tuple[int, str, str, tuple[tuple[str, str], ...]]]


def make_app_handler(app: App, headers: tuple[tuple[str, str], ...]) -> type[BaseHTTPRequestHandler]:
    """A GET and POST handler that hands every request to `app`; it never maps a path to a file."""
    class Handler(_base_handler(headers)):
        def _respond(self) -> None:
            parts = self.requestline.split()
            raw = parts[1] if len(parts) == 3 else self.path
            body = b""
            if self.command == "POST":
                try:
                    length = int(self.headers.get("Content-Length") or 0)
                except ValueError:
                    length = -1
                if not 0 <= length <= MAX_BODY:
                    self._send(413, "text/plain; charset=utf-8", "요청이 너무 큼\n")
                    return
                body = self.rfile.read(length)
            try:
                status, content_type, text, extra = app(self.command, raw, self.headers, body, self.server.server_address[1])
            except Exception as error:
                lines = str(error).strip().splitlines()
                first = lines[0] if lines else ""
                print(f"오류: 화면을 만들 수 없음: {type(error).__name__}: {first}", file=sys.stderr)
                shown = f"오류: {first}" if isinstance(error, (ValueError, yaml.YAMLError)) else "오류: 화면을 만들 수 없음"
                self._send(500, "text/plain; charset=utf-8", shown + "\n")
                return
            self._send(status, content_type, text, extra)

        do_GET = _respond
        do_POST = _respond

    return Handler


class QuietServer(ThreadingHTTPServer):
    def handle_error(self, request, client_address) -> None:
        """Write nothing: no client address and no traceback (disconnects are routine)."""


def make_server(host: str, port: int, build: Callable[[], str]) -> ThreadingHTTPServer:
    """Bind only; the caller runs `serve_forever`."""
    return QuietServer((host, port), make_handler(build))


def make_app_server(host: str, port: int, app: App, headers: tuple[tuple[str, str], ...]) -> ThreadingHTTPServer:
    """Bind only; the caller runs `serve_forever`."""
    return QuietServer((host, port), make_app_handler(app, headers))
