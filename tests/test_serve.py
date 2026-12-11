from dataclasses import replace
import http.client
import shutil
import socket
import threading
from datetime import timedelta
from http.server import ThreadingHTTPServer

import pytest

from ax_radar import serve
from ax_radar.cli import Context, build_site, main
from helpers import NOW, ROOT

PAGE = "<!DOCTYPE html><p>화면 본문</p>"


class Running:
    def __init__(self, build):
        self.server = serve.make_server("127.0.0.1", 0, build)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.01},
                                       daemon=True)
        self.thread.start()

    def request(self, method, path):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        try:
            conn.request(method, path)
            response = conn.getresponse()
            return response.status, response, response.read()
        finally:
            conn.close()

    def stop(self):
        self.server.shutdown()
        self.server.server_close()


@pytest.fixture
def running():
    started = []

    def start(build=lambda: PAGE):
        started.append(Running(build))
        return started[-1]

    yield start
    for item in started:
        item.stop()


def check_headers(response):
    for name, value in serve.HEADERS:
        assert response.getheader(name) == value


@pytest.mark.parametrize("path", ["/", "/index.html", "/?x=1"])
def test_get_page(running, path):
    status, response, body = running().request("GET", path)
    assert status == 200
    assert body.decode("utf-8") == PAGE
    assert response.getheader("Content-Type") == "text/html; charset=utf-8"
    check_headers(response)


def test_head_has_no_body(running):
    status, response, body = running().request("HEAD", "/")
    assert status == 200
    assert body == b""
    assert response.getheader("Content-Length") == str(len(PAGE.encode("utf-8")))
    check_headers(response)


@pytest.mark.parametrize("path", ["/radar.yaml", "/data/items.jsonl", "/../radar.yaml", "/%2e%2e/radar.yaml",
                                  "/index.html/", "/site/index.html", "//"])
def test_other_paths_are_404(running, path):
    status, response, body = running().request("GET", path)
    assert status == 404
    assert PAGE.encode("utf-8") not in body
    assert body.decode("utf-8") == "찾을 수 없음\n"
    assert response.getheader("Content-Type") == "text/plain; charset=utf-8"
    check_headers(response)


def test_post_is_refused(running):
    status, response, _ = running().request("POST", "/")
    assert status in (501, 405)
    check_headers(response)
    assert response.getheader("Server") == "ax-radar"


def test_headers_appear_once(running):
    _, response, _ = running().request("GET", "/")
    names = [name.lower() for name, _ in response.getheaders()]
    for name, _ in serve.HEADERS:
        assert names.count(name.lower()) == 1


def test_handler_has_timeout(running):
    assert serve.make_handler(lambda: PAGE).timeout == 10


def test_unexpected_error_is_500_with_fixed_body(running, capsys):
    state = {"fail": True}

    def build():
        if state["fail"]:
            raise KeyError("x")
        return PAGE

    app = running(build)
    status, _, body = app.request("GET", "/")
    assert status == 500
    assert body.decode("utf-8") == "오류: 화면을 만들 수 없음\n"
    assert capsys.readouterr().err == "오류: 화면을 만들 수 없음: KeyError: 'x'\n"
    state["fail"] = False
    assert app.request("GET", "/")[0] == 200


def test_os_error_does_not_leak_path(running, capsys):
    def build():
        raise FileNotFoundError(2, "No such file or directory", "C:/secret/path/radar.yaml")

    status, _, body = running(build).request("GET", "/")
    assert status == 500
    assert "secret" not in body.decode("utf-8")
    assert body.decode("utf-8") == "오류: 화면을 만들 수 없음\n"
    assert capsys.readouterr().err.startswith("오류: 화면을 만들 수 없음: FileNotFoundError:")


def test_handle_error_is_silent(running, capsys):
    app = running()
    try:
        raise BrokenPipeError("gone")
    except BrokenPipeError:
        app.server.handle_error(None, ("203.0.113.5", 4242))
    assert capsys.readouterr().err == ""


def test_client_disconnect_leaves_no_trace(running, capsys):
    app = running(lambda: "x" * 5_000_000)
    with socket.create_connection(("127.0.0.1", app.port), timeout=5) as sock:
        sock.sendall(b"GET / HTTP/1.1\r\nHost: x\r\n\r\n")
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, b"\x01\x00\x00\x00\x00\x00\x00\x00")
    assert app.request("GET", "/nope")[0] == 404
    err = capsys.readouterr().err
    assert "Traceback" not in err and "127.0.0.1" not in err


def test_build_error_is_500_and_server_survives(running):
    state = {"fail": True}

    def build():
        if state["fail"]:
            raise ValueError("radar.yaml: 최상위는 목록이어야 함\n둘째 줄")
        return PAGE

    app = running(build)
    status, response, body = app.request("GET", "/")
    assert status == 500
    assert body.decode("utf-8") == "오류: radar.yaml: 최상위는 목록이어야 함\n"
    assert response.getheader("Content-Type") == "text/plain; charset=utf-8"
    check_headers(response)
    state["fail"] = False
    assert app.request("GET", "/")[0] == 200


def test_os_error_is_500(running):
    def build():
        raise OSError("읽을 수 없음\n자세히")

    status, _, body = running(build).request("GET", "/")
    assert status == 500
    assert body.decode("utf-8") == "오류: 화면을 만들 수 없음\n"


def test_build_runs_per_request(running):
    calls = []

    def build():
        calls.append(1)
        return PAGE

    app = running(build)
    app.request("GET", "/")
    app.request("GET", "/")
    assert len(calls) == 2


def test_no_access_log(running, capsys):
    app = running()
    app.request("GET", "/")
    app.request("GET", "/nope")
    assert capsys.readouterr().err == ""


def test_server_header(running):
    _, response, _ = running().request("GET", "/")
    assert response.getheader("Server") == "ax-radar"
    assert "Python" not in response.getheader("Server")


def test_date_follows_clock_per_request(running, tmp_path):
    shutil.copy(ROOT / "radar.yaml", tmp_path / "radar.yaml")
    shutil.copytree(ROOT / "data", tmp_path / "data")
    shutil.copytree(ROOT / "issues", tmp_path / "issues")
    days = iter([NOW, NOW + timedelta(days=1)])
    ctx = Context(root=tmp_path, now=NOW, fetch=None, clock=lambda: next(days))
    app = running(lambda: build_site(replace(ctx, now=ctx.clock()))[0])
    first = app.request("GET", "/")[2].decode("utf-8")
    second = app.request("GET", "/")[2].decode("utf-8")
    assert "화면 갱신 2026-12-11" in first
    assert "화면 갱신 2026-12-12" in second


def stop_immediately(self, *args, **kwargs):
    raise KeyboardInterrupt


def test_command_runs_and_stops(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("AX_RADAR_ALLOW_NETWORK", raising=False)
    monkeypatch.setattr(ThreadingHTTPServer, "serve_forever", stop_immediately)
    assert main(["--root", str(tmp_path), "serve", "--port", "0"], now=NOW) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[0].startswith("화면 제공: http://127.0.0.1:")
    assert len(lines) == 1


class FakeServer:
    server_address = ("0.0.0.0", 8000)

    def serve_forever(self):
        raise KeyboardInterrupt

    def server_close(self):
        pass


def test_command_warns_on_open_host(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("AX_RADAR_ALLOW_NETWORK", raising=False)
    monkeypatch.setattr("ax_radar.cli.make_server", lambda host, port, build: FakeServer())
    assert main(["--root", str(tmp_path), "serve", "--host", "0.0.0.0", "--port", "0"], now=NOW) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[1] == "이 컴퓨터에 닿을 수 있는 누구나 화면을 볼 수 있다"


def test_command_bind_failure(tmp_path, capsys):
    with socket.socket() as taken:
        taken.bind(("127.0.0.1", 0))
        taken.listen()
        port = taken.getsockname()[1]
        assert main(["--root", str(tmp_path), "serve", "--port", str(port)], now=NOW) == 1
    assert capsys.readouterr().err.startswith("오류: 서버를 열 수 없음: 127.0.0.1:")
