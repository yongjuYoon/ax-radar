import html
import http.client
import json
import re
import os
import shutil
import subprocess
import sys
import threading
import time
from datetime import date
from pathlib import Path
from urllib.parse import urlencode

import pytest

from ax_radar import admin
from ax_radar.cli import main
from ax_radar.issue import read_cards
from ax_radar.rubric import CHECK_TODO
from ax_radar.rules import load_rules, read_evidence, write_evidence, write_operator_evidence
from helpers import NOW, ROOT

FAKE = str(ROOT / "tests" / "fake_agent.py")
KEY = "test-key-123"

CARD = """\
---
title: {title}
url: https://example.com/{slug}
one_liner: 작은 도구
tags: [공통]
install: 필요
criteria:
  usable: 예
  fit: 예
  data: 예
  source: 예
  clean: {clean}
  proof: 모름
reason: "확인할 것이 남았다."
scan: 미검사
checked: 2026-12-11
---

## 무엇인가

작은 도구다.

## 업무 적용 분야

문서 정리 업무에 쓴다.

## 판정과 근거

- 지금 쓸 수 있는 물건인가: 예.
"""


@pytest.fixture
def repo(tmp_path):
    cards = tmp_path / "issues" / "2026-W50" / "cards"
    cards.mkdir(parents=True)
    (cards / "tiny.md").write_text(CARD.format(title="Tiny Tool", slug="tiny", clean="모름"), encoding="utf-8")
    (cards / "second.md").write_text(CARD.format(title="Second Tool", slug="second", clean="모름"), encoding="utf-8")
    (tmp_path / "radar.yaml").write_text("[]\n", encoding="utf-8")
    assert main(["--root", str(tmp_path), "judge", "--week", "2026-W50"], now=NOW) == 0
    (tmp_path / "notes.txt").write_text("original\n", encoding="utf-8")
    (tmp_path / "rules").mkdir()
    (tmp_path / "rules" / "promote.yaml").write_bytes((ROOT / "rules" / "promote.yaml").read_bytes())
    for command in (["init", "-q"], ["config", "user.email", "t@example.com"], ["config", "user.name", "t"],
                    ["config", "commit.gpgsign", "false"], ["add", "-A"], ["commit", "-q", "-m", "start"]):
        subprocess.run(["git", *command], cwd=tmp_path, check=True)
    return tmp_path


def snapshot(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*")
            if p.is_file() and ".git" not in p.relative_to(root).parts}


def agent(mode):
    return [sys.executable, FAKE, mode]


def promote(root, mode, tmp_path):
    card = root / "issues" / "2026-W50" / "cards" / "tiny.md"
    return admin.run_promote(root, card, agent(mode), "internal", tmp_path.with_name(tmp_path.name + "-run1"), now=NOW)


def verdict_of(root, title):
    return next(c["verdict"] for c in read_cards(root / "issues" / "2026-W50" / "cards") if c["title"] == title)


class Running:
    def __init__(self, root, argv):
        self.server = admin.make_admin_server(root, KEY, argv, "internal", NOW)
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True).start()

    def request(self, method, path, form=None, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        try:
            body = urlencode(form) if form is not None else None
            sent = {**({"Content-Type": "application/x-www-form-urlencoded"} if form is not None else {}), **(headers or {})}
            conn.request(method, path, body=body, headers=sent)
            response = conn.getresponse()
            return response.status, response, response.read().decode("utf-8")
        finally:
            conn.close()

    def stop(self):
        self.server.shutdown()
        self.server.server_close()


@pytest.fixture
def running(repo):
    started = []

    def start(mode="ok"):
        started.append(Running(repo, agent(mode)))
        return started[-1]

    yield start
    for item in started:
        item.stop()


def test_binds_loopback_only(running):
    assert running().server.server_address[0] == "127.0.0.1"


@pytest.mark.parametrize("query", ["", "?k=wrong", "?k="])
def test_get_without_right_key_is_403(running, query):
    status, _, body = running().request("GET", "/" + query)
    assert status == 403
    assert "Tiny Tool" not in body


def test_get_with_key_shows_entries_and_steps(running):
    status, response, body = running().request("GET", f"/?k={KEY}")
    assert status == 200
    assert "Tiny Tool" in body and "연구" in body and "시범" in body
    assert "보관 처리되지 않음" in body  # the conditions of question 5, as a list
    assert "자동 확인" in body
    csp = response.getheader("Content-Security-Policy")
    assert "form-action 'self'" in csp and "script-src 'unsafe-inline'" in csp and "default-src 'none'" in csp
    assert response.getheader("Referrer-Policy") == "same-origin"
    assert response.getheader("X-Content-Type-Options") == "nosniff"
    assert response.getheader("Cache-Control") == "no-store"
    assert "<script src" not in body and "http-equiv" not in body


def test_post_with_other_origin_changes_nothing(running, repo):
    before = snapshot(repo)
    app = running()
    form = {"k": KEY, "week": "2026-W50", "file": "tiny.md"}
    status, _, _ = app.request("POST", "/promote", form, {"Origin": "http://evil.example"})
    assert status == 403
    status, _, _ = app.request("POST", "/promote", {**form, "k": "wrong"})
    assert status == 403
    status, _, _ = app.request("POST", "/proof", {**form, "result": "효과 있음", "note": "x", "k": "wrong"})
    assert status == 403
    assert snapshot(repo) == before
    assert not (repo / "admin-runs").exists()


def test_promote_through_the_page(running, repo):
    app = running("ok")
    origin = {"Origin": f"http://127.0.0.1:{app.port}"}
    status, response, _ = app.request("POST", "/promote", {"k": KEY, "week": "2026-W50", "file": "tiny.md"}, origin)
    assert status == 303
    location = response.getheader("Location")
    assert location.startswith("/job/") and f"k={KEY}" in location
    for _ in range(200):
        status, _, body = app.request("GET", location)
        assert status == 200
        if 'class="outcome' in body:
            break
        assert 'http-equiv="refresh" content="2"' in body
        time.sleep(0.05)
    assert 'class="outcome' in body and "실행함" in body and "연구" in body and "시범" in body
    assert "5/5" in body and "결과 복사" in body
    assert 'http-equiv="refresh"' not in body
    assert verdict_of(repo, "Tiny Tool") == "시범"


def test_bad_card_names_are_refused(running):
    app = running()
    for week, file in [("..", "tiny.md"), ("2026-W50", "../../radar.yaml"), ("2026-W50", "nope.md")]:
        status, _, _ = app.request("POST", "/promote", {"k": KEY, "week": week, "file": file})
        assert status in (400, 404)


def test_run_promote_ok(repo, tmp_path):
    result = promote(repo, "ok", tmp_path)
    assert result["ok"] is True, result
    assert (result["before"], result["after"]) == ("연구", "시범")
    assert result["steps"][0]["result"] == "통과"  # the agent flow stores what the agent wrote
    assert verdict_of(repo, "Tiny Tool") == "시범"
    radar = (repo / "radar.yaml").read_text(encoding="utf-8")
    assert "verdict: 시범" in radar and "verdict: 연구" in radar  # Tiny Tool raised, Second Tool untouched
    assert "시범" in (repo / "RADAR.md").read_text(encoding="utf-8")
    assert (repo / "issues" / "2026-W50" / "README.md").exists()
    assert (tmp_path.with_name(tmp_path.name + "-run1") / "agent.log").exists()


def test_run_promote_restores_after_stray_changes(repo, tmp_path):
    before = snapshot(repo)
    result = promote(repo, "stray", tmp_path)
    assert result["ok"] is False and result["after"] is None
    assert snapshot(repo) == before


@pytest.mark.parametrize("mode", ["proof", "decided"])
def test_run_promote_refuses_a_change_to_a_decided_answer(repo, tmp_path, mode):
    before = snapshot(repo)
    result = promote(repo, mode, tmp_path)
    assert result["ok"] is False and "바꿀 수 없는 것이 바뀜" in result["message"]
    assert snapshot(repo) == before
    assert verdict_of(repo, "Tiny Tool") == "연구"


def test_run_promote_restores_a_broken_card(repo, tmp_path):
    before = snapshot(repo)
    result = promote(repo, "broken", tmp_path)
    assert result["ok"] is False
    assert snapshot(repo) == before


def test_run_promote_with_untouched_card_fails(repo, tmp_path):
    before = snapshot(repo)
    assert promote(repo, "idle", tmp_path)["ok"] is False
    assert snapshot(repo) == before


def test_missing_agent_command(repo, tmp_path):
    card = repo / "issues" / "2026-W50" / "cards" / "tiny.md"
    before = snapshot(repo)
    result = admin.run_promote(repo, card, ["no-such-agent-xyz", "-p"], "internal", tmp_path.with_name(tmp_path.name + "-run2"), now=NOW)
    assert result["ok"] is False and "에이전트 명령을 찾지 못함" in result["message"]
    assert snapshot(repo) == before


def test_record_proof_effective(repo):
    assert promote(repo, "ok", repo.parent / "r").get("ok") is True  # Tiny Tool is 시범 now
    card = repo / "issues" / "2026-W50" / "cards" / "tiny.md"
    admin.record_proof(repo, card, True, "한 주 써 보니 시간이 줄었다", date(2026, 12, 12))
    text = card.read_text(encoding="utf-8")
    assert "  proof: 예" in text
    assert "## 써 본 결과" in text and "2026-12-12" in text and "시간이 줄었다" in text
    assert verdict_of(repo, "Tiny Tool") == "채택"


def test_record_proof_not_effective_and_second_note(repo):
    promote(repo, "ok", repo.parent / "r")
    card = repo / "issues" / "2026-W50" / "cards" / "tiny.md"
    admin.record_proof(repo, card, False, "효과가 없었다", date(2026, 12, 12))
    assert verdict_of(repo, "Tiny Tool") == "보류"
    assert "  proof: 아니오" in card.read_text(encoding="utf-8")


def test_record_proof_refuses_non_trial_entries(repo):
    card = repo / "issues" / "2026-W50" / "cards" / "tiny.md"  # still 연구
    before = snapshot(repo)
    with pytest.raises(ValueError):
        admin.record_proof(repo, card, True, "x", date(2026, 12, 12))
    assert snapshot(repo) == before


def test_proof_through_the_page(repo, running):
    promote(repo, "ok", repo.parent / "r")
    app = running()
    origin = {"Origin": f"http://127.0.0.1:{app.port}"}
    form = [("k", KEY), ("week", "2026-W50"), ("file", "tiny.md"), ("c", "1"), ("c", "3"), ("c", "4"), ("note", "잘 됐다")]
    status, response, _ = app.request("POST", "/proof", form, origin)
    assert status == 303
    assert verdict_of(repo, "Tiny Tool") == "채택"
    assert "채택" in (repo / "RADAR.md").read_text(encoding="utf-8")


def test_job_page_refreshes_while_running():
    job = {"id": "20261212-000000-abcd", "title": "Tiny Tool", "status": "running", "result": None}
    page = admin.render_job(job, KEY)
    assert 'http-equiv="refresh" content="2"' in page


def alive(pid):
    if sys.platform == "win32":
        out = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True).stdout
        return str(pid).encode() in out
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True


def test_timeout_ends_the_whole_process_tree(repo, tmp_path):
    before = snapshot(repo)
    card = repo / "issues" / "2026-W50" / "cards" / "tiny.md"
    started = time.monotonic()
    result = admin.run_promote(repo, card, agent("linger"), "internal", tmp_path.with_name(tmp_path.name + "-run3"),
                               timeout=2, now=NOW)
    assert time.monotonic() - started < 30
    assert result["ok"] is False and "시간 제한" in result["message"]
    assert snapshot(repo) == before
    pid = int((tmp_path.with_name(tmp_path.name + "-run3") / "grandchild.pid").read_text(encoding="utf-8"))
    for _ in range(50):
        if not alive(pid):
            break
        time.sleep(0.1)
    assert not alive(pid)


def test_change_outside_the_card_fails_and_is_listed(repo, tmp_path):
    before = snapshot(repo)
    result = promote(repo, "outside", tmp_path)
    assert result["ok"] is False and result["outside"] == ["notes.txt"]
    assert "notes.txt" in result["message"]
    after = snapshot(repo)
    assert after.pop("notes.txt").strip() == b"changed by the agent"
    before.pop("notes.txt")
    assert after == before  # issues/, radar.yaml, RADAR.md are restored; notes.txt is left for the operator
    page = admin.render_job({"id": "x", "title": "t", "status": "done", "result": result}, KEY)
    assert "notes.txt" in page


def test_a_commit_by_the_agent_fails_and_restores(repo, tmp_path):
    before = snapshot(repo)
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, capture_output=True, text=True).stdout
    result = promote(repo, "commit", tmp_path)
    assert result["ok"] is False and "커밋" in result["message"]
    assert snapshot(repo) == before
    assert subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, capture_output=True, text=True).stdout != head


def test_foreign_host_is_403(running):
    app = running()
    status, _, _ = app.request("GET", f"/?k={KEY}", headers={"Host": "evil.example"})
    assert status == 403
    status, _, _ = app.request("POST", "/promote", {"k": KEY, "week": "2026-W50", "file": "tiny.md"},
                               {"Host": "evil.example"})
    assert status == 403


def test_second_post_while_running_is_409_and_wrong_entries_are_400(running, repo):
    app = running("linger")
    origin = {"Origin": f"http://127.0.0.1:{app.port}"}
    form = {"k": KEY, "week": "2026-W50", "file": "tiny.md"}
    assert app.request("POST", "/promote", form, origin)[0] == 303
    assert app.request("POST", "/promote", {**form, "file": "second.md"}, origin)[0] == 409
    assert app.request("POST", "/proof", {**form, "result": "효과 있음", "note": "x", "c": "1"}, origin)[0] == 409


def test_promote_refuses_entries_that_are_not_ai_research(running, repo):
    app = running()
    promote(repo, "ok", repo.parent / "r2")  # Tiny Tool becomes 시범
    status, _, _ = app.request("POST", "/promote", {"k": KEY, "week": "2026-W50", "file": "tiny.md"})
    assert status == 400
    status, _, _ = app.request("POST", "/proof", {"k": KEY, "week": "2026-W50", "file": "second.md",
                                                   "result": "효과 있음", "note": "x"})
    assert status == 400


def test_csp_forbids_framing(running):
    _, response, _ = running().request("GET", f"/?k={KEY}")
    assert "frame-ancestors 'none'" in response.getheader("Content-Security-Policy")


def test_agent_is_not_searched_in_the_current_directory(repo, tmp_path, monkeypatch):
    monkeypatch.chdir(repo)
    (repo / "fake-agent-cmd.cmd").write_text("@echo off\n", encoding="utf-8")
    card = repo / "issues" / "2026-W50" / "cards" / "tiny.md"
    result = admin.run_promote(repo, card, ["fake-agent-cmd"], "internal", tmp_path.with_name(tmp_path.name + "-run4"), now=NOW)
    assert result["ok"] is False and "에이전트 명령을 찾지 못함" in result["message"]


def test_relative_agent_path_is_resolved_against_the_repository(repo, tmp_path, monkeypatch):
    outside = tmp_path.with_name(tmp_path.name + "-elsewhere")
    outside.mkdir()
    for folder in (outside, repo):
        (folder / "x.cmd").write_text("@echo off\n", encoding="utf-8")
        (folder / "x.cmd").chmod(0o755)
    monkeypatch.chdir(outside)
    card = repo / "issues" / "2026-W50" / "cards" / "tiny.md"
    before = snapshot(repo)
    result = admin.run_promote(repo, card, ["./x.cmd"], "internal", tmp_path.with_name(tmp_path.name + "-run5"), now=NOW)
    assert result["ok"] is False and "에이전트 명령을 찾지 못함" in result["message"]
    assert snapshot(repo) == before


def test_a_symlinked_agent_runs_by_the_path_found_not_its_target(repo, tmp_path, monkeypatch):
    outside = tmp_path.with_name(tmp_path.name + "-bin")
    outside.mkdir()
    real = outside / "real-agent"
    real.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    real.chmod(0o755)
    link = outside / "agent-link"
    try:
        link.symlink_to(real)
    except (OSError, NotImplementedError):
        pytest.skip("symlinks cannot be made here")
    ran = []

    def fake_run(exe, args, prompt, root, log, timeout):
        ran.append(exe)
        return 0

    monkeypatch.setattr(admin, "_run_agent", fake_run)
    card = repo / "issues" / "2026-W50" / "cards" / "tiny.md"
    admin.run_promote(repo, card, [str(link)], "internal", tmp_path.with_name(tmp_path.name + "-run6"), now=NOW)
    assert ran == [os.path.abspath(link)] and ran != [str(real.resolve())]


def test_proof_restores_on_any_error_and_never_500(running, repo, monkeypatch):
    promote(repo, "ok", repo.parent / "r3")
    before = snapshot(repo)
    app = running()
    origin = {"Origin": f"http://127.0.0.1:{app.port}"}
    form = {"k": KEY, "week": "2026-W50", "file": "tiny.md", "result": "효과 있음", "note": "x", "c": "1"}

    def boom(*args, **kwargs):
        raise OSError("locked")

    monkeypatch.setattr(admin, "_apply_week", boom)
    status, _, body = app.request("POST", "/proof", form, origin)
    assert status == 400 and "오류" in body
    assert snapshot(repo) == before


def test_a_vanished_card_is_a_korean_error_not_500(running, repo):
    app = running()
    origin = {"Origin": f"http://127.0.0.1:{app.port}"}
    cards = repo / "issues" / "2026-W50" / "cards"
    (cards / "tiny.md").unlink()
    form = {"k": KEY, "week": "2026-W50", "file": "tiny.md"}
    assert app.request("POST", "/promote", form, origin)[0] in (400, 409)
    assert app.request("POST", "/proof", {**form, "result": "효과 있음", "note": "x"}, origin)[0] in (400, 409)
    with pytest.raises(ValueError):
        admin._read_card(cards / "tiny.md")


def cookie_of(response):
    raw = response.getheader("Set-Cookie")
    return raw, raw.split(";")[0] if raw else ""


def test_post_with_same_origin_reaches_job(running):
    app = running("ok")
    form = {"k": KEY, "week": "2026-W50", "file": "tiny.md"}
    status, response, _ = app.request("POST", "/promote", form, {"Origin": f"http://127.0.0.1:{app.port}"})
    assert status == 303 and response.getheader("Location").startswith("/job/")


def test_post_with_null_origin_refused_with_its_own_message(running):
    status, _, body = running().request("POST", "/promote", {"k": KEY, "week": "2026-W50", "file": "tiny.md"},
                                        {"Origin": "null"})
    assert status == 403 and "다른 곳에서 온 요청이라 받지 않음" in body


def test_keyed_visit_sets_cookie_and_cookie_opens_root(running):
    app = running()
    _, response, _ = app.request("GET", f"/?k={KEY}")
    raw, pair = cookie_of(response)
    assert pair == f"axradar_admin={KEY}"
    assert "HttpOnly" in raw and "SameSite=Strict" in raw and "Path=/" in raw
    status, _, body = app.request("GET", "/", headers={"Cookie": f"other=1; {pair}"})
    assert status == 200 and "Tiny Tool" in body


def test_stale_cookie_gets_the_guide_and_is_expired(running):
    status, response, body = running().request("GET", "/", headers={"Cookie": "axradar_admin=old-key"})
    assert status == 403 and "열쇠 주소로 처음 연다" in body and "열쇠가 맞지 않음" not in body
    raw = response.getheader("Set-Cookie")
    assert raw and raw.startswith("axradar_admin=;") and "Max-Age=0" in raw
    assert "HttpOnly" in raw and "SameSite=Strict" in raw and "Path=/" in raw


def test_wrong_query_key_is_denied_even_with_a_valid_cookie(running):
    status, response, body = running().request("GET", "/?k=wrong", headers={"Cookie": f"axradar_admin={KEY}"})
    assert status == 403 and "열쇠가 맞지 않음" in body and response.getheader("Set-Cookie") is None


def test_cookie_visit_does_not_set_the_cookie_again(running):
    status, response, _ = running().request("GET", "/", headers={"Cookie": f"axradar_admin={KEY}"})
    assert status == 200 and response.getheader("Set-Cookie") is None


def test_cookie_post_needs_same_origin(running):
    app = running("ok")
    cookie = {"Cookie": f"axradar_admin={KEY}"}
    form = {"week": "2026-W50", "file": "tiny.md"}
    status, _, _ = app.request("POST", "/promote", form, cookie)
    assert status == 403
    status, _, _ = app.request("POST", "/promote", form, {**cookie, "Origin": "null"})
    assert status == 403
    status, _, _ = app.request("POST", "/promote", form, {**cookie, "Origin": f"http://127.0.0.1:{app.port}"})
    assert status == 303


def test_no_key_shows_guide(running):
    status, _, body = running().request("GET", "/")
    assert status == 403 and "열쇠 주소로 처음 연다" in body


# ---- v0.5: shell, rows, proof checklist, job progress ----

def test_proof_checklist_is_the_spec_text():
    assert admin.PROOF_CHECKLIST == (
        "실제 업무 과제에 한 번 이상 써 봤다.",
        "같은 일을 기존 방식보다 빨리 끝냈다.",
        "결과물의 품질이 기존 방식과 같거나 낫다.",
        "사내 규칙(데이터 반출, 라이선스, 보안)을 어기지 않고 썼다.",
        "다른 사람이 따라 할 수 있게 사용법을 적었다.",
    )


def test_proof_result_all_combinations():
    for mask in range(32):
        checked = {n for n in range(1, 6) if mask & (1 << (n - 1))}
        expected = 1 in checked and 4 in checked and (2 in checked or 3 in checked)
        assert admin.proof_result(checked) is expected, checked


def test_proof_post_records_checked_items(repo, running):
    promote(repo, "ok", repo.parent / "r4")
    app = running()
    origin = {"Origin": f"http://127.0.0.1:{app.port}"}
    form = [("k", KEY), ("week", "2026-W50"), ("file", "tiny.md"), ("c", "1"), ("c", "2"), ("c", "4")]
    status, _, _ = app.request("POST", "/proof", form, origin)
    assert status == 303
    text = (repo / "issues" / "2026-W50" / "cards" / "tiny.md").read_text(encoding="utf-8")
    note = text.split("## 써 본 결과", 1)[1]
    for number in (1, 2, 4):
        assert admin.PROOF_CHECKLIST[number - 1].rstrip(".") in note
    assert admin.PROOF_CHECKLIST[2].rstrip(".") not in note
    assert "효과 있음" in note and "  proof: 예" in text
    assert verdict_of(repo, "Tiny Tool") == "채택"


def test_proof_post_without_rule_is_not_effective(repo, running):
    promote(repo, "ok", repo.parent / "r5")
    app = running()
    origin = {"Origin": f"http://127.0.0.1:{app.port}"}
    form = [("k", KEY), ("week", "2026-W50"), ("file", "tiny.md"), ("c", "1"), ("c", "5"), ("result", "효과 있음")]
    assert app.request("POST", "/proof", form, origin)[0] == 303
    assert verdict_of(repo, "Tiny Tool") == "보류"  # the server recomputes; the posted result is ignored
    assert app.request("POST", "/proof", [*form[:3], ("c", "9")], origin)[0] == 400


def test_trial_item_shows_three_prompts(repo, running):
    promote(repo, "ok", repo.parent / "r6")
    _, _, body = running().request("GET", f"/?k={KEY}")
    blocks = [b for b in re.findall(r'<div class="code"><pre><code>(.*?)</code></pre>', body, re.S) if "Tiny Tool" in b]
    assert len(blocks) == 3
    assert all("https://example.com/tiny" in b and "문서 정리 업무에 쓴다" in b for b in blocks)
    assert "한 시간 안에" in blocks[0] and "전후" in body and "다섯 줄 사용법" in blocks[2]
    for line in admin.PROOF_CHECKLIST:
        assert html.escape(line) in body
    assert 'name="c" value="1"' in body and "<script>" in body


def test_row_shows_card_summary(running):
    _, _, body = running().request("GET", f"/?k={KEY}")
    assert "Tiny Tool" in body and "2026-W50" in body and "작은 도구" in body and "확인할 것이 남았다." in body
    assert '<a href="https://example.com/tiny" target="_blank" rel="noopener noreferrer">' in body
    assert 'class="badge v-연구"' in body or 'v-연구' in body


def test_row_source_link_needs_http_scheme():
    entry = {"name": "X", "verdict": "연구", "judged_by": "AI", "url": "javascript:alert(1)", "what": "w", "week": "2026-W50",
             "criteria": {}, "tags": [], "checked": NOW.date(), "install": "불필요"}
    out = "".join(admin._row(entry, None, KEY, False))
    assert 'href="javascript' not in out
    good = "".join(admin._row({**entry, "url": "https://example.com/x"}, None, KEY, False))
    assert 'href="https://example.com/x"' in good


def test_checklist_result_is_neutral_without_script():
    form = "".join(admin._proof_form(KEY, {"week": "2026-W50", "file": "tiny.md"}))
    assert '<span class="verdict-out">고른 항목으로 정해진다</span>' in form and "효과 없음</span>" not in form


def test_nav_labels(running):
    _, _, body = running().request("GET", f"/?k={KEY}")
    nav = body.split('<nav', 1)[1].split("</nav>", 1)[0]
    for label in ("연구 → 시범", "시범 → 채택", "참고·보류", "작업 기록"):
        assert label in nav


STATE_WORDS = {"대기", "확인 중", "완료", "실패", "건너뜀"}


def rail_states(page):
    rail = re.search(r'<ol class="rail">(.*?)</ol>', page, re.S)
    assert rail, "no step rail"
    return re.findall(r'<span class="state [^"]*">[^<]*?([가-힣 ]+)</span>', rail.group(1))


def test_job_page_steps(tmp_path):
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    (run_dir / "agent.log").write_text("".join(f"log-{n:03d}\n" for n in range(1, 51)), encoding="utf-8")
    jobs = admin.Jobs()
    gate = threading.Event()

    def work(job_id, progress):
        progress(0, "run")
        progress(0, "ok")
        progress(1, "run")
        gate.wait(10)
        progress(1, "fail")
        return admin._fail("연구", [], "에이전트가 오류로 끝남(종료 코드 1)")

    fields = {"title": "Tiny Tool", "before": "연구", "target": "시범", "command": "my-agent -p",
              "run_dir": str(run_dir), "week": "2026-W50", "file": "tiny.md"}
    job, _ = jobs.start(lambda: fields, work)
    for _ in range(100):
        if job["stages"][1]["status"] == "run":
            break
        time.sleep(0.01)
    page = admin.render_job(job, KEY)
    names = re.findall(r'<span class="rail-name">(.*?)</span>', page)
    assert names == ["준비", "에이전트 실행", "바뀐 파일 점검", "다시 판정", "결과"]
    states = rail_states(page)
    assert len(states) == 5 and set(states) <= STATE_WORDS
    assert states[:3] == ["완료", "확인 중", "대기"]
    assert "1/5" in page and "<progress" in page
    assert 'http-equiv="refresh" content="2"' in page
    assert "Tiny Tool" in page and "연구" in page and "시범" in page
    code = re.findall(r'<div class="code"><pre><code>(.*?)</code></pre>', page, re.S)
    assert any("my-agent -p" in c for c in code)
    assert "log-050" in page and "log-011" in page and "log-010" not in page
    gate.set()
    for _ in range(200):
        if job["status"] == "done":
            break
        time.sleep(0.01)
    page = admin.render_job(job, KEY)
    states = rail_states(page)
    assert states == ["완료", "실패", "건너뜀", "건너뜀", "완료"]
    assert "5/5" in page and 'http-equiv="refresh"' not in page
    assert 'class="guide"' in page
    assert  'class="result-table stack"' in page
    assert "결과 복사" in page and "처음 화면으로" in page and "같은 항목 다시 확인" in page
    assert 'name="file" value="tiny.md"' in page


def finish(app, location):
    for _ in range(400):
        status, _, body = app.request("GET", location)
        assert status == 200
        if 'class="outcome' in body:
            return body
        time.sleep(0.05)
    raise AssertionError("job did not finish")


def start_job(app):
    origin = {"Origin": f"http://127.0.0.1:{app.port}"}
    status, response, _ = app.request("POST", "/promote", {"k": KEY, "week": "2026-W50", "file": "tiny.md"}, origin)
    assert status == 303
    return finish(app, response.getheader("Location"))


def recheck_forms(body):
    return re.findall(r'<form method="post" action="/promote">.*?</form>', body, re.S)


def test_recheck_is_not_offered_after_a_promotion(running):
    body = start_job(running("ok"))
    assert "작업이 끝났다" in body or "판정이" in body
    assert recheck_forms(body) == []
    assert re.search(r'<button[^>]*disabled[^>]*>같은 항목 다시 확인</button>', body)
    assert "#proof" in body


def test_recheck_is_offered_after_a_failure(running):
    body = start_job(running("idle"))
    assert "실패" in body
    forms = recheck_forms(body)
    assert len(forms) == 1 and "같은 항목 다시 확인" in forms[0] and "disabled" not in forms[0]
    assert 'name="file" value="tiny.md"' in forms[0]


def test_proof_with_nothing_checked_is_refused(repo, running):
    promote(repo, "ok", repo.parent / "r7")
    before = snapshot(repo)
    app = running()
    origin = {"Origin": f"http://127.0.0.1:{app.port}"}
    status, _, body = app.request("POST", "/proof", {"k": KEY, "week": "2026-W50", "file": "tiny.md", "note": "x"}, origin)
    assert status == 400 and "체크한 항목이 없음" in body
    assert snapshot(repo) == before
    assert verdict_of(repo, "Tiny Tool") == "시범"


def test_hostile_agent_log_is_escaped(tmp_path):
    (tmp_path / "agent.log").write_text("ok\n</script><img src=x onerror=alert(1)>\n", encoding="utf-8")
    job = {"id": "20261212-000000-abcd", "title": "<b>T</b>", "status": "running", "result": None,
           "run_dir": str(tmp_path), "command": "a </script>"}
    page = admin.render_job(job, KEY)
    assert "<img src=x" not in page and "<b>T</b>" not in page
    assert "&lt;/script&gt;&lt;img src=x onerror=alert(1)&gt;" in page
    assert page.count("</script>") == 1  # only the page's own script closes


def test_side_shows_the_agent_shortened():
    full = "/opt/a/very/long/folder/that/goes/on/and/on/bin/python.exe /srv/x/" + "y" * 60 + "/fake_agent.py slow"
    page = admin.render_admin([], [], KEY, [], full)
    foot = page.split('class="side-foot"', 1)[1].split("</nav>", 1)[0]
    assert f'title="{html.escape(full)}"' in foot
    shown = re.search(r"<code[^>]*>(.*?)</code>", foot).group(1)
    assert shown.startswith("python.exe ") and shown.endswith("…") and len(shown) <= 41
    assert "very/long" not in shown


# ---- v0.5.1: rule check with evidence collection ----

FAKE_TOOLS = ROOT / "tests" / "fake_tools.py"
RULE_STAGES = ["준비", "근거 수집", "규칙 판정", "다시 판정", "결과"]
REAL_GIT = shutil.which("git")


def scan_report(issues, coverage=99.1, status="complete", recommendation="REVIEW"):
    return {"skill": {"name": "x"}, "risk_assessment": {"score": 10, "severity": "LOW", "recommendation": recommendation},
            "components": [], "issues": issues,
            "analysis_completeness": {"coverage_percent": coverage, "status": status},
            "metadata": {"skillspector_version": "2.13.8"}}


def finding(severity, surface, category="Code Execution", line=None, pattern=None, **extra):
    location = {"file": "a.py", **({"start_line": line} if line is not None else {})}
    return {"severity": severity, "category": category, "surface": surface, "location": location,
            **({"pattern": pattern} if pattern is not None else {}), **extra}


def make_bin(folder, names):
    folder.mkdir(exist_ok=True)
    for name in names:
        if sys.platform == "win32":
            (folder / f"{name}.cmd").write_text(f'@"{sys.executable}" "{FAKE_TOOLS}" {name} %*\r\n', encoding="utf-8")
        else:
            path = folder / name
            path.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{FAKE_TOOLS}" {name} "$@"\n', encoding="utf-8")
            path.chmod(0o755)
    return folder


@pytest.fixture
def tools(tmp_path, monkeypatch):
    """Put fake git/skillspector (only those named) alone on PATH; returns a reader of the calls they got."""
    def setup(names=("git", "skillspector", "osv-scanner"), scan=None, osv=None, appinspector=None, **env):
        folder = make_bin(tmp_path.with_name(tmp_path.name + "-tools"), names)
        log = folder / "calls.log"
        report = folder / "scan.json"
        report.write_bytes(b"\xef\xbb\xbf" + json.dumps(scan or scan_report([]), ensure_ascii=False).encode("utf-8"))
        for value, file, variable in ((osv, "osv.json", "FAKE_OSV"), (appinspector, "ai.json", "FAKE_APPINSPECTOR")):
            if value is not None:
                (folder / file).write_text(value if isinstance(value, str) else json.dumps(value), encoding="utf-8")
                monkeypatch.setenv(variable, str(folder / file))
        monkeypatch.setenv("REAL_GIT", REAL_GIT)
        monkeypatch.setenv("PATH", str(folder))
        monkeypatch.setenv("FAKE_TOOLS_LOG", str(log))
        monkeypatch.setenv("FAKE_SCAN", str(report))
        for name, value in env.items():
            monkeypatch.setenv(name, value)
        return lambda: [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()] if log.exists() else []
    return setup


@pytest.fixture
def skill(repo):
    cards = repo / "issues" / "2026-W50" / "cards"
    text = (CARD.format(title="Skill Tool", slug="x", clean="모름")
            .replace("https://example.com/x", "https://github.com/example/skill-tool").replace("one_liner: 작은 도구", "one_liner: 작은 MCP 서버"))
    (cards / "skill.md").write_text(text, encoding="utf-8")
    assert main(["--root", str(repo), "judge", "--week", "2026-W50"], now=NOW) == 0
    return cards / "skill.md"


def evidence_path(repo, name):
    return repo / "issues" / "2026-W50" / "evidence" / f"{name}.yaml"


def check_rules(repo, card, tmp_path, run="rules"):
    return admin.run_rules(repo, card, load_rules(repo / "rules" / "promote.yaml"),
                           tmp_path.with_name(f"{tmp_path.name}-{run}"), now=NOW)


def step_of(result, word):
    return next(s for s in result["steps"] if word in s["step"])


def test_rule_job_collects_evidence_and_raises_a_scanned_skill(repo, skill, tools, running):
    calls = tools()
    write_operator_evidence(evidence_path(repo, "skill"), {"archived": "아니오", "advisories": "없음"})
    app = running()
    origin = {"Origin": f"http://127.0.0.1:{app.port}"}
    form = {"k": KEY, "week": "2026-W50", "file": "skill.md", "mode": "rules"}
    status, response, _ = app.request("POST", "/promote", form, origin)
    assert status == 303
    body = finish(app, response.getheader("Location"))
    assert re.findall(r'<span class="rail-name">(.*?)</span>', body) == RULE_STAGES
    assert rail_states(body) == ["완료"] * 5
    assert verdict_of(repo, "Skill Tool") == "시범"
    assert "  clean: 예" in skill.read_text(encoding="utf-8")
    evidence = read_evidence(evidence_path(repo, "skill"))
    assert evidence["repo"]["license"] == "MIT" and str(evidence["repo"]["last_commit"]) == "2026-12-01"
    assert str(evidence["repo"]["collected"]) == "2026-12-11"
    scan = evidence["scan"]
    assert scan["applies"] == "예" and scan["tool"] == "SkillSpector 2.13.8" and scan["coverage"] == 99.1
    assert scan["complete"] == "예"
    assert (scan["code_critical"], scan["code_high"], scan["dependency_critical"], scan["docs_high"]) == (0, 0, 0, 0)
    assert evidence["operator"]["archived"] == "아니오"  # collection never touches the operator's values
    assert "clean-ok-scanned" in body and "맞음" in body and "rules/promote.yaml v1" in body
    assert "질문 5 알려진 결격 사유가 없는가: 모름 → 예" in body
    made = calls()
    clone = next(c for c in made if c[0] == "git" and "clone" in c)
    assert "--depth" in clone and "https://github.com/example/skill-tool" in clone
    # the operator's stored credentials and sign-in windows are kept out of the clone
    assert clone[1:5] == ["-c", "credential.helper=", "-c", "core.longpaths=true"] and clone.index("core.longpaths=true") < clone.index("clone")
    env = next(c[1] for c in made if c[0] == "env")
    assert env == {"GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never", "GIT_ASKPASS": "", "SSH_ASKPASS": "",
                   "GIT_LFS_SKIP_SMUDGE": "1"}
    run_dir = Path(re.search(r"(admin-runs[\\/][\d-]+[0-9a-f]{4})", clone[-1]).group(1))
    assert not (repo / run_dir / "src").exists()  # the clone is removed after collection
    assert (repo / run_dir / "scan.json").is_file() and (repo / run_dir / "run.log").is_file()
    scan_call = next(c for c in made if c[0] == "skillspector")
    assert scan_call[1] == "scan" and "--no-llm" in scan_call and scan_call[scan_call.index("--format") + 1] == "json"
    assert "--output" not in scan_call  # SkillSpector refuses --output on Windows; the report comes on stdout


def test_non_github_url_skips_the_clone(repo, tools, tmp_path):
    calls = tools()
    result = check_rules(repo, repo / "issues" / "2026-W50" / "cards" / "tiny.md", tmp_path)
    assert result["ok"] is True, result
    assert not any(c[0] == "git" for c in calls())
    clone = step_of(result, "저장소")
    assert clone["result"] == "건너뜀" and "GitHub" in clone["note"]
    evidence = read_evidence(evidence_path(repo, "tiny"))
    assert evidence["scan"] == {"applies": "확인 못함"}
    assert evidence["repo"] == {"collected": date(2026, 12, 11), "license": "확인 못함", "last_commit": "확인 못함"}
    assert result["after"] == "연구" and result["rules"]["missing"]["clean"]


def test_missing_skillspector_is_skipped_with_a_hint(repo, skill, tools, tmp_path):
    tools(names=("git",))
    result = check_rules(repo, skill, tmp_path)
    assert result["ok"] is True, result
    scan = step_of(result, "SkillSpector")
    assert scan["result"] == "건너뜀" and "설치" in scan["note"]
    evidence = read_evidence(evidence_path(repo, "skill"))
    assert evidence["scan"]["applies"] == "예" and "code_critical" not in evidence["scan"]
    assert evidence["repo"]["license"] == "MIT"
    assert any("SkillSpector" in hint for hint in result["rules"]["missing"]["clean"])


def test_scan_report_with_bom_is_counted_by_surface(tmp_path):
    issues = [finding("CRITICAL", "code", line=1), finding("CRITICAL", "instructions", line=2), finding("HIGH", "code", line=3),
              finding("HIGH", "instructions", line=4), finding("HIGH", "instructions", line=5), finding("MEDIUM", "code", line=6),
              finding("CRITICAL", "config", "Supply Chain", line=7), finding("CRITICAL", "config", "Supply Chain", line=8),
              finding("HIGH", "config", "Supply Chain", line=9), finding("CRITICAL", "config", "Secrets", line=10),
              finding("HIGH", "docs", line=11), finding("CRITICAL", "comments", line=12), finding("MEDIUM", "docs", line=13)]
    path = tmp_path / "scan.json"
    path.write_bytes(b"\xef\xbb\xbf" + json.dumps(scan_report(issues)).encode("utf-8"))
    counted = admin.read_scan(path)
    assert (counted["code_critical"], counted["code_high"], counted["dependency_critical"], counted["docs_high"]) == (2, 3, 2, 2)
    assert counted["tool"] == "SkillSpector 2.13.8" and counted["recommendation"] == "REVIEW" and counted["coverage"] == 99.1


def test_code_high_rejects_and_dependency_and_docs_findings_are_warnings(repo, skill, tools, tmp_path):
    tools(scan=scan_report([finding("HIGH", "code", line=1), finding("CRITICAL", "config", "Supply Chain", line=2),
                          finding("HIGH", "docs", line=3)]))
    result = check_rules(repo, skill, tmp_path)
    assert result["ok"] is True, result
    assert result["answers"] == []  # a scan finding never disqualifies on its own
    assert len(result["warnings"]) == 2
    job = {"id": "20261212-000000-abcd", "title": "Skill Tool", "status": "done", "result": result, "mode": "rules",
           "week": "2026-W50", "file": "skill.md",
           "stages": [{"name": n, "status": "ok", "since": None, "seconds": 0.1} for n in RULE_STAGES]}
    page = admin.render_job(job, KEY, True)
    assert "clean-code-high" not in page and "의존성" in page and "문서" in page
    assert 'name="mode" value="rules"' in page  # the recheck repeats the rule check


def test_relative_root_and_run_folder_still_clone_into_the_run_folder(repo, skill, tools, monkeypatch):
    calls = tools()
    monkeypatch.chdir(repo.parent)
    run_dir = Path(repo.name) / "admin-runs" / "20261212-000000-abcd"
    result = admin.run_rules(Path(repo.name), Path(repo.name) / "issues" / "2026-W50" / "cards" / "skill.md",
                             load_rules(repo / "rules" / "promote.yaml"), run_dir, now=NOW)
    assert step_of(result, "저장소")["result"] == "실행함", result
    clone = next(c for c in calls() if c[0] == "git" and "clone" in c)
    assert Path(clone[-1]) == (repo / "admin-runs" / "20261212-000000-abcd" / "src").resolve()


def test_failed_clone_is_noted_and_the_job_still_ends(repo, skill, tools, tmp_path):
    tools(FAKE_GIT="fail")
    result = check_rules(repo, skill, tmp_path)
    assert result["ok"] is True, result
    assert step_of(result, "저장소")["result"] == "실패"
    assert read_evidence(evidence_path(repo, "skill"))["repo"]["license"] == "확인 못함"


def test_rule_job_restores_everything_on_failure(repo, skill, tools, tmp_path, monkeypatch):
    tools()
    # the source answer is open too, so a rule answers and the week is judged (where the failure is)
    skill.write_text(skill.read_text(encoding="utf-8").replace("  source: 예", "  source: 모름"), encoding="utf-8")
    before = snapshot(repo)

    def boom(*args, **kwargs):
        raise OSError("locked")

    monkeypatch.setattr(admin, "_apply_week", boom)
    result = check_rules(repo, skill, tmp_path)
    assert result["ok"] is False
    assert snapshot(repo) == before
    assert not evidence_path(repo, "skill").exists()


def test_operator_evidence_form(repo, skill, tools, running):
    app = running()
    origin = {"Origin": f"http://127.0.0.1:{app.port}"}
    form = {"k": KEY, "week": "2026-W50", "file": "skill.md", "archived": "아니오", "advisories": "없음",
            "data_out": "없음", "source_link": "https://github.com/example/skill-tool/security"}
    path = evidence_path(repo, "skill")
    assert app.request("POST", "/evidence", form, {"Origin": "http://evil.example"})[0] == 403
    assert app.request("POST", "/evidence", {**form, "k": "wrong"}, origin)[0] == 403
    assert app.request("POST", "/evidence", {k: v for k, v in form.items() if k != "k"},
                       {"Cookie": f"axradar_admin={KEY}"})[0] == 403
    assert not path.exists()
    assert app.request("POST", "/evidence", {**form, "archived": "글쎄"}, origin)[0] == 400
    assert app.request("POST", "/evidence", {**form, "source_link": "javascript:alert(1)"}, origin)[0] == 400
    status, response, _ = app.request("POST", "/evidence", form, origin)
    assert status == 303 and response.getheader("Location").startswith("/?k=")
    operator = read_evidence(path)["operator"]
    assert operator == {"archived": "아니오", "advisories": "없음", "data_out": "없음",
                        "source_link": "https://github.com/example/skill-tool/security", "date": date(2026, 12, 11)}
    _, _, body = app.request("GET", f"/?k={KEY}")
    assert "https://github.com/example/skill-tool/security" in body
    tools()
    result = check_rules(repo, skill, repo.parent / "later")
    assert result["ok"] is True
    evidence = read_evidence(path)
    assert evidence["operator"]["archived"] == "아니오" and evidence["repo"]["license"] == "MIT"
    assert verdict_of(repo, "Skill Tool") == "시범"


def test_invalid_rules_file_disables_the_rule_check(repo, running):
    (repo / "rules" / "promote.yaml").write_text(
        "version: 1\nrules:\n  - id: x\n    question: proof\n    answer: 예\n    reason: r\n"
        "    when:\n      - {field: a, op: exists}\n", encoding="utf-8")
    app = running()
    _, _, body = app.request("GET", f"/?k={KEY}")
    assert "규칙 파일 오류" in body and "proof는 규칙으로 정할 수 없습니다" in body
    assert 'name="mode" value="rules"' not in body
    status, _, text = app.request("POST", "/promote", {"k": KEY, "week": "2026-W50", "file": "tiny.md", "mode": "rules"},
                                  {"Origin": f"http://127.0.0.1:{app.port}"})
    assert status == 400 and "규칙" in text
    assert not (repo / "admin-runs").exists()


def test_without_an_agent_only_the_rule_check_is_offered(repo):
    app = Running(repo, [])
    try:
        _, _, body = app.request("GET", f"/?k={KEY}")
        assert "자동 확인" in body and 'name="mode" value="rules"' in body
        assert "에이전트로 확인" not in body and 'value="agent"' not in body
        form = {"k": KEY, "week": "2026-W50", "file": "tiny.md", "mode": "agent"}
        origin = {"Origin": f"http://127.0.0.1:{app.port}"}
        status, _, text = app.request("POST", "/promote", form, origin)
        assert status == 400 and "에이전트" in text
        status, _, _ = app.request("POST", "/promote?mode=agent", {k: v for k, v in form.items() if k != "mode"}, origin)
        assert status == 400
        assert not (repo / "admin-runs").exists()
    finally:
        app.stop()


def test_with_an_agent_both_checks_are_offered(running):
    _, _, body = running().request("GET", f"/?k={KEY}")
    assert "자동 확인" in body and "에이전트로 확인" in body
    assert 'name="mode" value="rules"' in body and 'name="mode" value="agent"' in body


class FakeServer:
    server_address = ("127.0.0.1", 8123)

    def serve_forever(self):
        raise KeyboardInterrupt

    def server_close(self):
        pass


def test_start_up_lines_name_the_rules_file_and_the_agent(repo, monkeypatch, capsys):
    seen = []
    monkeypatch.setattr(admin, "make_admin_server", lambda root, key, argv, *rest, **kw: seen.append(argv) or FakeServer())
    monkeypatch.setattr(admin, "_zone", lambda root: "internal")
    assert main(["--root", str(repo), "admin", "--port", "0"], now=NOW) == 0
    out = capsys.readouterr().out
    assert "자동 확인: 규칙(rules/promote.yaml v1.3)" in out and "에이전트로 확인: 쓰지 않음" in out
    assert seen[-1] == []
    assert main(["--root", str(repo), "admin", "--port", "0", "--agent", "my-agent -p"], now=NOW) == 0
    out = capsys.readouterr().out
    assert "에이전트로 확인: my-agent -p" in out and seen[-1] == ["my-agent", "-p"]


def test_version_is_0_6_0():
    import tomllib
    assert tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"] == "0.6.0"


# ---- v0.5.1 fix round 1 ----

def clean_answer(result):
    return next((a for a in result["answers"] if a.startswith("질문 5 ")), None)


@pytest.mark.parametrize("kind", ["skill", "skills", "plugin"])
def test_skillspector_runs_for_skill_repositories(repo, skill, tools, tmp_path, kind):
    calls = tools(FAKE_REPO=kind)
    result = check_rules(repo, skill, tmp_path)
    assert any(c[0] == "skillspector" for c in calls())
    assert read_evidence(evidence_path(repo, "skill"))["scan"]["applies"] == "예"
    assert step_of(result, "SkillSpector")["result"] == "실행함"


def test_skillspector_is_not_run_for_other_repositories(repo, tools, tmp_path):
    card = add_card(repo, "other", "Other Tool")  # not an MCP server, skill or plugin, and nothing to install
    calls = tools(FAKE_REPO="plain")
    result = check_rules(repo, card, tmp_path)
    assert result["ok"] is True, result
    assert not any(c[0] == "skillspector" for c in calls())
    assert read_evidence(evidence_path(repo, "other"))["scan"] == {"applies": "아니오"}
    scan = step_of(result, "SkillSpector")
    assert scan["result"] == "건너뜀" and "폼" in scan["note"]


def test_scan_timeout_is_thirty_minutes():
    assert admin.SCAN_TIMEOUT == 1800 and admin.CLONE_TIMEOUT == 180


def test_partial_scan_decides_nothing_and_says_how_much_was_covered(repo, skill, tools, tmp_path):
    write_operator_evidence(evidence_path(repo, "skill"), {"archived": "아니오", "advisories": "없음"})
    tools(scan=scan_report([finding("HIGH", "code")], coverage=40.5, status="partial"))
    result = check_rules(repo, skill, tmp_path)
    scan = read_evidence(evidence_path(repo, "skill"))["scan"]
    assert scan["complete"] == "아니오" and scan["coverage"] == 40.5 and scan["code_high"] == 1
    assert clean_answer(result) is None and result["after"] == "연구"  # neither cleared nor disqualified
    assert any("40.5" in hint for hint in result["rules"]["missing"]["clean"])


def test_high_coverage_counts_as_complete(repo, skill, tools, tmp_path):
    write_operator_evidence(evidence_path(repo, "skill"), {"archived": "아니오", "advisories": "없음"})
    tools(scan=scan_report([], coverage=85, status="partial"))
    result = check_rules(repo, skill, tmp_path)
    assert read_evidence(evidence_path(repo, "skill"))["scan"]["complete"] == "예"
    assert clean_answer(result).endswith("모름 → 예")


def test_nonzero_scan_exit_with_a_report_is_still_counted(repo, skill, tools, tmp_path):
    tools(scan=scan_report([finding("HIGH", "code")]), FAKE_SCAN_EXIT="1")
    result = check_rules(repo, skill, tmp_path)
    assert step_of(result, "SkillSpector")["result"] == "실행함"
    assert read_evidence(evidence_path(repo, "skill"))["scan"]["code_high"] == 1
    assert clean_answer(result) is None


def test_clone_timeout_is_a_failed_step(repo, skill, tools, tmp_path, monkeypatch):
    tools(FAKE_GIT="slow")
    monkeypatch.setattr(admin, "CLONE_TIMEOUT", 2)
    started = time.monotonic()
    result = check_rules(repo, skill, tmp_path)
    assert time.monotonic() - started < 30
    assert result["ok"] is True
    clone = step_of(result, "저장소")
    assert clone["result"] == "실패" and "시간 제한(2초)" in clone["note"]


def test_scan_timeout_is_a_failed_step(repo, skill, tools, tmp_path, monkeypatch):
    tools(FAKE_SCAN_MODE="slow")
    monkeypatch.setattr(admin, "SCAN_TIMEOUT", 2)
    result = check_rules(repo, skill, tmp_path)
    assert result["ok"] is True
    scan = step_of(result, "SkillSpector")
    assert scan["result"] == "실패" and "시간 제한(2초)" in scan["note"]
    assert "code_critical" not in read_evidence(evidence_path(repo, "skill"))["scan"]


def test_evidence_post_is_refused_while_a_job_runs(repo, skill, tools, running, monkeypatch):
    tools(FAKE_GIT="slow")
    monkeypatch.setattr(admin, "CLONE_TIMEOUT", 4)
    app = running()
    origin = {"Origin": f"http://127.0.0.1:{app.port}"}
    status, response, _ = app.request("POST", "/promote", {"k": KEY, "week": "2026-W50", "file": "skill.md",
                                                           "mode": "rules"}, origin)
    assert status == 303
    form = {"k": KEY, "week": "2026-W50", "file": "skill.md", "archived": "아니오"}
    assert app.request("POST", "/evidence", form, origin)[0] == 409
    finish(app, response.getheader("Location"))
    assert app.request("POST", "/evidence", form, origin)[0] == 303


def test_a_file_changed_outside_by_a_tool_fails_the_rule_job(repo, skill, tools, tmp_path):
    tools(FAKE_STRAY=str(repo / "notes.txt"))
    skill.write_text(skill.read_text(encoding="utf-8").replace("  source: 예", "  source: 모름"), encoding="utf-8")
    before = snapshot(repo)
    result = check_rules(repo, skill, tmp_path)
    assert result["ok"] is False and result["outside"] == ["notes.txt"]
    assert "notes.txt" in result["message"]
    after = snapshot(repo)
    assert after.pop("notes.txt").strip() == b"changed by a tool"
    before.pop("notes.txt")
    assert after == before  # issues/, radar.yaml, RADAR.md (and the evidence file) are restored


def test_operator_scan_result_is_stored_under_operator_and_validated(repo, skill, tools, running):
    app = running()
    origin = {"Origin": f"http://127.0.0.1:{app.port}"}
    form = {"k": KEY, "week": "2026-W50", "file": "skill.md", "scan_tool": "<b>SkillSpector 2.13.8</b> (다른 PC)",
            "scan_date": "2026-12-10", "scan_recommendation": "SAFE", "scan_code_critical": "0", "scan_code_high": "0"}
    for field, bad in (("scan_recommendation", "GOOD"), ("scan_code_high", "-1"), ("scan_code_critical", "x"),
                       ("scan_date", "2026-13-01"), ("scan_tool", "a" * 81), ("scan_tool", "a\nb")):
        assert app.request("POST", "/evidence", {**form, field: bad}, origin)[0] == 400, (field, bad)
    assert not evidence_path(repo, "skill").exists()
    assert app.request("POST", "/evidence", form, origin)[0] == 303
    operator = read_evidence(evidence_path(repo, "skill"))["operator"]
    assert operator["scan_tool"] == "<b>SkillSpector 2.13.8</b> (다른 PC)" and operator["scan_date"] == date(2026, 12, 10)
    assert (operator["scan_recommendation"], operator["scan_code_critical"], operator["scan_code_high"]) == ("SAFE", 0, 0)
    _, _, body = app.request("GET", f"/?k={KEY}")
    assert "<b>SkillSpector" not in body and "&lt;b&gt;SkillSpector 2.13.8&lt;/b&gt;" in body
    assert 'name="scan_recommendation"' in body and 'name="scan_code_high"' in body


def test_scan_review_is_stored_validated_and_shown(repo, skill, tools, running):
    app = running()
    origin = {"Origin": f"http://127.0.0.1:{app.port}"}
    form = {"k": KEY, "week": "2026-W50", "file": "skill.md", "scan_reviewed": "예",
            "scan_review_note": "<i>환경변수 읽기는 오탐</i>"}
    for field, bad in (("scan_reviewed", "maybe"), ("scan_review_note", "a" * 301), ("scan_review_note", "a\nb")):
        assert app.request("POST", "/evidence", {**form, field: bad}, origin)[0] == 400, (field, bad)
    assert not evidence_path(repo, "skill").exists()
    assert app.request("POST", "/evidence", form, origin)[0] == 303
    operator = read_evidence(evidence_path(repo, "skill"))["operator"]
    assert operator["scan_reviewed"] == "예" and operator["scan_review_note"] == "<i>환경변수 읽기는 오탐</i>"
    _, _, body = app.request("GET", f"/?k={KEY}")
    assert 'name="scan_reviewed"' in body and 'name="scan_review_note"' in body
    assert "<i>환경변수" not in body and "&lt;i&gt;환경변수 읽기는 오탐&lt;/i&gt;" in body


def test_reviewed_findings_clear_clean_through_the_rules(repo, skill, tools, tmp_path):
    report = scan_report([finding("HIGH", "code", "Credential Access", 7, "os.environ['API_KEY']", confidence=0.9)])
    write_operator_evidence(evidence_path(repo, "skill"), {"archived": "아니오", "advisories": "없음", "scan_reviewed": "예"})
    tools(scan=report)
    result = check_rules(repo, skill, tmp_path)
    assert result["ok"] is True, result
    assert any(f["id"] == "clean-ok-reviewed" for f in result["rules"]["fired"])


def test_operator_scan_result_clears_or_disqualifies(repo, skill, tools, tmp_path):
    path = evidence_path(repo, "skill")
    write_operator_evidence(path, {"archived": "아니오", "advisories": "없음", "scan_recommendation": "SAFE",
                                   "scan_code_critical": 0, "scan_code_high": 0, **OPERATOR_SCAN})
    tools(scan=scan_report([], coverage=10, status="partial"))  # the automatic scan alone decides nothing
    result = check_rules(repo, skill, tmp_path)
    assert clean_answer(result).endswith("모름 → 예")
    assert any(f["id"] == "clean-ok-operator-scan" for f in result["rules"]["fired"])


def test_operator_scan_findings_disqualify(repo, skill, tools, tmp_path):
    write_operator_evidence(evidence_path(repo, "skill"), {"scan_recommendation": "CAUTION", "scan_code_critical": 0,
                                                           "scan_code_high": 2})
    tools(FAKE_REPO="plain")
    result = check_rules(repo, skill, tmp_path)
    assert clean_answer(result).endswith("모름 → 아니오")
    assert any(f["id"] == "clean-operator-scan-high" for f in result["rules"]["fired"])


MIT_TEXT = ("Copyright (c) 2026 Someone Limited\n\nPermission is hereby granted, free of charge, to any person obtaining "
            "a copy of this software\n")
BSD = ("Redistribution and use in source and binary forms, with or without\nmodification, are permitted provided that "
       "the following conditions are met:\n")


@pytest.mark.parametrize("text, expected", [
    ("MIT License\n\n" + MIT_TEXT, "MIT"),
    (MIT_TEXT, "MIT"),
    ("\n                                 Apache License\n                           Version 2.0, January 2004\n", "Apache-2.0"),
    ("BSD 3-Clause License\n\n" + BSD + "3. Neither the name of the copyright holder nor the names", "BSD-3-Clause"),
    ("Copyright 2026\n\n" + BSD + "1. Redistributions of source code must retain\n2. Redistributions in binary form\n",
     "BSD-2-Clause"),
    ("ISC License\n\nPermission to use, copy, modify, and/or distribute this software for any purpose", "ISC"),
    ("Mozilla Public License Version 2.0\n==================================\n", "MPL-2.0"),
    ("                    GNU AFFERO GENERAL PUBLIC LICENSE\n                       Version 3, 19 November 2007\n", "AGPL-3.0"),
    ("                    GNU GENERAL PUBLIC LICENSE\n                       Version 3, 29 June 2007\n", "GPL-3.0"),
    ("                    GNU GENERAL PUBLIC LICENSE\n                       Version 2, June 1991\n", "GPL-2.0"),
    ("All rights reserved. Do not copy.\n", "확인 못함"),
])
def test_license_is_detected_from_the_whole_text(text, expected):
    assert admin.detect_license(text) == expected


def test_unknown_license_is_recorded_as_unconfirmed(repo, skill, tools, tmp_path):
    tools(FAKE_LICENSE="Proprietary. All rights reserved.\n")
    check_rules(repo, skill, tmp_path)
    assert read_evidence(evidence_path(repo, "skill"))["repo"]["license"] == "확인 못함"


@pytest.mark.parametrize("url, expected", [
    ("https://github.com/o/r", "https://github.com/o/r"),
    ("https://github.com/o/r/", "https://github.com/o/r"),
    ("https://github.com/o/r.git", "https://github.com/o/r"),
    ("https://github.com/o/r/tree/main/skills/x", "https://github.com/o/r"),
    ("https://github.com/o/r/blob/main/README.md", "https://github.com/o/r"),
    ("http://github.com/o/r", None),
    ("https://github.com/o", None),
    ("https://github.com/../r", None),
    ("https://github.com/o/r/issues/1", None),
    ("https://gitlab.com/o/r", None),
])
def test_github_url_forms(url, expected):
    assert admin.github_repo(url) == expected


def test_hints_name_the_fields_that_failed(repo, skill, tools, tmp_path):
    write_operator_evidence(evidence_path(repo, "skill"), {"archived": "예"})  # present but not 아니오
    tools(FAKE_REPO="plain")
    result = check_rules(repo, skill, tmp_path)
    assert clean_answer(result).endswith("모름 → 아니오")  # clean-archived fires
    skill.write_text(skill.read_text(encoding="utf-8").replace("  clean: 아니오", "  clean: 모름"), encoding="utf-8")
    write_operator_evidence(evidence_path(repo, "skill"), {"archived": "아니오"})
    result = check_rules(repo, skill, tmp_path, run="second")
    hints = " ".join(result["rules"]["missing"]["clean"])
    assert "check.advisories" in hints  # the field still missing is named
    assert "clean-ok-not-skill" in hints


def test_answers_are_written_into_a_crlf_card_keeping_its_line_endings(repo, skill, tools, tmp_path):
    write_operator_evidence(evidence_path(repo, "skill"), {"archived": "아니오", "advisories": "없음"})
    skill.write_bytes(skill.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
    tools()
    result = check_rules(repo, skill, tmp_path)
    assert result["ok"] is True, result
    data = skill.read_bytes()
    assert "  clean: 예\r\n".encode() in data and data.count(b"\n") == data.count(b"\r\n")


def test_answers_change_only_the_criteria_block(tmp_path):
    card = tmp_path / "issues" / "2026-W50" / "cards" / "x.md"
    card.parent.mkdir(parents=True)
    text = CARD.format(title="X", slug="x", clean="모름").replace(
        "scan: 미검사", "scan: 미검사\ntrial:\n  needs: [a]\n  setup: [b]\n  check: c\n  prompt: |\n    clean: 모름\n")
    card.write_text(text, encoding="utf-8")
    admin._set_answers(card, {"clean": "예"})
    out = card.read_text(encoding="utf-8")
    assert "  clean: 예\n" in out and "    clean: 모름\n" in out


# ---- v0.5.1 fix round 2 ----

STALE = {"repo": {"license": "MIT", "last_commit": date(2026, 12, 1), "collected": date(2026, 12, 1)},
         "scan": {"applies": "예", "complete": "예", "code_critical": 0, "code_high": 0, "coverage": 99.0}}


@pytest.mark.parametrize("how", ["clone fails", "not github"])
def test_a_run_without_a_clone_replaces_old_evidence(repo, skill, tools, tmp_path, how):
    path = evidence_path(repo, "skill")
    write_evidence(path, STALE)
    write_operator_evidence(path, {"archived": "아니오", "advisories": "없음"})
    skill.write_text(skill.read_text(encoding="utf-8").replace("  source: 예", "  source: 모름"), encoding="utf-8")
    if how == "not github":
        skill.write_text(skill.read_text(encoding="utf-8").replace("https://github.com/example/skill-tool",
                                                                    "https://example.com/skill-tool"), encoding="utf-8")
        tools()
    else:
        tools(FAKE_GIT="fail")
    result = check_rules(repo, skill, tmp_path)
    assert result["ok"] is True, result
    evidence = read_evidence(path)
    assert evidence["scan"] == {"applies": "확인 못함"}
    assert evidence["repo"]["license"] == "확인 못함" and evidence["repo"]["last_commit"] == "확인 못함"
    assert evidence["operator"] == {"archived": "아니오", "advisories": "없음"}
    assert result["answers"] == []  # clean and source stay 모름 instead of using the old scan
    assert result["rules"]["missing"]["clean"] and result["rules"]["missing"]["source"]


def test_evidence_then_rules_saves_and_starts_the_rule_check(repo, skill, tools, running):
    tools()
    app = running()
    origin = {"Origin": f"http://127.0.0.1:{app.port}"}
    form = {"k": KEY, "week": "2026-W50", "file": "skill.md", "archived": "아니오", "advisories": "없음", "then": "rules"}
    status, response, _ = app.request("POST", "/evidence", form, origin)
    assert status == 303 and response.getheader("Location").startswith("/job/")
    body = finish(app, response.getheader("Location"))
    assert "자동 확인" in body and verdict_of(repo, "Skill Tool") == "시범"


def test_a_comment_line_inside_criteria_does_not_end_the_block(tmp_path):
    card = tmp_path / "issues" / "2026-W50" / "cards" / "x.md"
    card.parent.mkdir(parents=True)
    card.write_text(CARD.format(title="X", slug="x", clean="모름").replace("  source: 예", "# note\n  source: 예"),
                    encoding="utf-8")
    admin._set_answers(card, {"clean": "예"})
    assert "  clean: 예\n" in card.read_text(encoding="utf-8")


def test_operator_counts_take_ascii_digits_only():
    with pytest.raises(ValueError):
        admin.operator_values({"scan_code_high": ["\u0663"]})  # Arabic-Indic three
    assert admin.operator_values({"scan_code_high": ["3"]}) == {"scan_code_high": 3}


# ---- v0.5.1 final fix wave ----

MPL_EXCERPT = """\
Mozilla Public License Version 2.0
==================================

1. Definitions
--------------

1.12. "Secondary License"
    means either the GNU General Public License, Version 2.0, the GNU Lesser
    General Public License, Version 2.1, the GNU Affero General Public
    License, Version 3.0, or any later versions of those licenses.
"""
GPL3_EXCERPT = """\
                    GNU GENERAL PUBLIC LICENSE
                       Version 3, 29 June 2007

 Copyright (C) 2007 Free Software Foundation, Inc. <https://fsf.org/>

  13. Use with the GNU Affero General Public License.

  Notwithstanding any other provision of this License, you have
permission to link or combine any covered work with a work licensed
under version 3 of the GNU Affero General Public License into a single
combined work, and to convey the resulting work.

library.  If this is what you want to do, use the GNU Lesser General
Public License instead of this License.  But first, please read
<https://www.gnu.org/licenses/why-not-lgpl.html>.
"""
AGPL_HEADER = ("                    GNU AFFERO GENERAL PUBLIC LICENSE\n                       Version 3, 19 November 2007\n\n"
               " Copyright (C) 2007 Free Software Foundation, Inc.\n\n  13. Remote Network Interaction; Use with the GNU "
               "General Public License.\n")
LGPL3_HEADER = ("                   GNU LESSER GENERAL PUBLIC LICENSE\n                       Version 3, 29 June 2007\n\n"
                "  This version of the GNU Lesser General Public License incorporates\nthe terms and conditions of "
                "version 3 of the GNU General Public\nLicense, supplemented by the additional permissions listed below.\n")
LGPL21_HEADER = ("                  GNU LESSER GENERAL PUBLIC LICENSE\n                       Version 2.1, February 1999\n\n"
                 " [This is the first released version of the Lesser GPL.  It also counts\n as the successor of the GNU "
                 "Library Public License, version 2, hence\n the version number 2.1.]\n")


@pytest.mark.parametrize("text, expected", [
    (MPL_EXCERPT, "MPL-2.0"),
    (GPL3_EXCERPT, "GPL-3.0"),
    (AGPL_HEADER, "AGPL-3.0"),
    (LGPL3_HEADER, "LGPL-3.0"),
    (LGPL21_HEADER, "LGPL-2.1"),
    ("MIT License\n\nCopyright (c) 2026\n\nThis notice mentions the GNU General Public License.\n" + MIT_TEXT, "MIT"),
    ("\n   Apache License\n   Version 2.0, January 2004\n   http://www.apache.org/licenses/\n\n"
     "   See also the GNU Affero General Public License.\n", "Apache-2.0"),
    ("Copyright (c) 2026 Someone\n\n" + BSD + "3. Neither the name of the copyright holder nor the names", "BSD-3-Clause"),
    ("Copyright (c) 2026 Someone\n\nPermission to use, copy, modify, and/or distribute this software for any purpose",
     "ISC"),
    ("Copyright (c) 2026 Someone\n\nLicensed under the terms of the GNU Affero General Public License.\n", "확인 못함"),
])
def test_license_is_decided_by_its_title_not_by_cross_references(text, expected):
    assert admin.detect_license(text) == expected


@pytest.mark.parametrize("url, expected", [
    ("https://github.com/o/r/releases/tag/v1.2.0", "https://github.com/o/r"),
    ("https://github.com/o/r/releases", "https://github.com/o/r"),
    ("https://github.com/o/r/releasesx", None),
])
def test_release_urls_point_to_the_repository(url, expected):
    assert admin.github_repo(url) == expected


@pytest.mark.parametrize("line", ["  clean: 모름  # 검사 전", "  clean: \"모름\"", "  clean: '모름'"])
def test_answers_replace_a_commented_or_quoted_unknown(tmp_path, line):
    card = tmp_path / "issues" / "2026-W50" / "cards" / "x.md"
    card.parent.mkdir(parents=True)
    card.write_text(CARD.format(title="X", slug="x", clean="모름").replace("  clean: 모름", line), encoding="utf-8")
    admin._set_answers(card, {"clean": "예"})
    out = card.read_text(encoding="utf-8")
    assert "  clean: 예" in out and "clean: 모름" not in out and "clean: \"모름\"" not in out
    assert ("# 검사 전" in out) == ("#" in line)


def test_refused_or_missing_git_means_no_git(repo, monkeypatch):
    seen = []
    monkeypatch.setattr(admin, "_find_exe", lambda root, name: None)
    monkeypatch.setattr(admin.subprocess, "run", lambda argv, *a, **k: seen.append(argv) or (_ for _ in ()).throw(OSError()))
    assert admin._tree_state(repo) is None
    assert admin._zone(repo) == "internal"
    assert seen == []  # no bare "git" is started from the repository folder


def add_card(repo, name, title, *, one_liner="작은 도구", tags="[공통]", install="불필요", clean="모름", body_line=""):
    cards = repo / "issues" / "2026-W50" / "cards"
    text = (CARD.format(title=title, slug=name, clean=clean)
            .replace(f"https://example.com/{name}", f"https://github.com/example/{name}")
            .replace("one_liner: 작은 도구", f"one_liner: {one_liner}").replace("tags: [공통]", f"tags: {tags}")
            .replace("install: 필요", f"install: {install}"))
    (cards / f"{name}.md").write_text(text + body_line, encoding="utf-8")
    assert main(["--root", str(repo), "judge", "--week", "2026-W50"], now=NOW) == 0
    return cards / f"{name}.md"


OPERATOR_OK = {"archived": "아니오", "advisories": "없음"}
OPERATOR_SCAN = {"scan_tool": "SkillSpector 2.13.8", "scan_date": date(2026, 12, 1)}


@pytest.mark.parametrize("kind", ["mcp summary", "plugin title", "install 필요"])
def test_mcp_plugin_or_installable_cards_need_a_scan_even_on_a_plain_repo(repo, tools, tmp_path, kind):
    card = add_card(repo, "tool", "Plugin Tool" if kind == "plugin title" else "Tool",
                    one_liner="작은 MCP 서버" if kind == "mcp summary" else "작은 도구",
                    install="필요" if kind == "install 필요" else "불필요")
    write_operator_evidence(evidence_path(repo, "tool"), OPERATOR_OK)
    calls = tools(FAKE_REPO="plain")
    result = check_rules(repo, card, tmp_path)
    assert result["ok"] is True, result
    assert not any(c[0] == "skillspector" for c in calls())  # too slow and noisy on general repositories
    assert read_evidence(evidence_path(repo, "tool"))["scan"] == {"applies": "예"}
    scan = step_of(result, "SkillSpector")
    assert scan["result"] == "건너뜀" and "폼" in scan["note"] and "다른 곳" in scan["note"]
    assert clean_answer(result) is None  # clean-ok-not-skill cannot clear it without a scan
    assert not any(f["id"] == "clean-ok-not-skill" for f in result["rules"]["fired"])
    assert any("다른 곳에서 한" in hint for hint in result["rules"]["missing"]["clean"])
    write_operator_evidence(evidence_path(repo, "tool"), {"scan_recommendation": "SAFE", "scan_code_critical": 0,
                                                          "scan_code_high": 0, **OPERATOR_SCAN})
    result = check_rules(repo, card, tmp_path, run="second")
    assert clean_answer(result).endswith("모름 → 예")
    assert any(f["id"] == "clean-ok-operator-scan" for f in result["rules"]["fired"])


def test_a_plain_card_on_a_plain_repo_is_not_scanned(repo, tools, tmp_path):
    card = add_card(repo, "plain", "Plain Tool")
    write_operator_evidence(evidence_path(repo, "plain"), OPERATOR_OK)
    tools(FAKE_REPO="plain")
    result = check_rules(repo, card, tmp_path)
    assert read_evidence(evidence_path(repo, "plain"))["scan"] == {"applies": "아니오"}
    assert any(f["id"] == "clean-ok-not-skill" for f in result["rules"]["fired"])


def in_repo_bin(repo, names):
    (repo / ".venv").mkdir(exist_ok=True)
    return make_bin(repo / ".venv" / ("Scripts" if sys.platform == "win32" else "bin"), names)


def test_skillspector_inside_the_repository_is_not_used_and_says_so(repo, skill, tools, tmp_path, monkeypatch):
    calls = tools(names=("git",))
    folder = in_repo_bin(repo, ["skillspector"])
    monkeypatch.setenv("PATH", os.environ["PATH"] + os.pathsep + str(folder))
    result = check_rules(repo, skill, tmp_path)
    assert not any(c[0] == "skillspector" for c in calls())
    scan = step_of(result, "SkillSpector")
    assert scan["result"] == "건너뜀"
    assert "저장소 안" in scan["note"] and "pipx install skillspector" in scan["note"]


def test_git_inside_the_repository_is_not_used_and_says_so(repo, skill, tools, tmp_path, monkeypatch):
    tools()
    monkeypatch.setenv("PATH", str(in_repo_bin(repo, ["git"])))
    result = check_rules(repo, skill, tmp_path)
    clone = step_of(result, "저장소")
    assert clone["result"] == "실패" and "저장소 안" in clone["note"]


def test_failed_clone_hint_says_the_clone_failed(repo, skill, tools, tmp_path):
    skill.write_text(skill.read_text(encoding="utf-8").replace("  source: 예", "  source: 모름"), encoding="utf-8")
    tools(FAKE_GIT="fail")
    result = check_rules(repo, skill, tmp_path)
    hints = " ".join(result["rules"]["missing"]["source"] + result["rules"]["missing"]["clean"])
    assert "맞지 않은 근거" not in hints
    assert "저장소를 받지 못해" in hints


GROUNDS = ("\n- 알려진 결격 사유가 없는가: 모름. 보안 검사를 하지 않았다.\n"
           "- 사내에서 써 보고 효과를 확인했는가: 모름. 아직 써 보지 않았다.\n")


def test_rule_answers_rewrite_their_grounds_lines_and_ask_for_the_reason(repo, skill, tools, tmp_path):
    skill.write_text(skill.read_text(encoding="utf-8") + GROUNDS.lstrip("\n"), encoding="utf-8")
    write_operator_evidence(evidence_path(repo, "skill"), OPERATOR_OK)
    tools()
    result = check_rules(repo, skill, tmp_path)
    assert clean_answer(result).endswith("모름 → 예")
    text = skill.read_text(encoding="utf-8")
    line = next(l for l in text.splitlines() if l.startswith("- 알려진 결격 사유가 없는가:"))
    assert line.startswith("- 알려진 결격 사유가 없는가: 예. ") and "clean-ok-scanned" in line and "2026-12-11" in line
    assert "보안 검사를 하지 않았다" not in text
    assert "- 사내에서 써 보고 효과를 확인했는가: 모름. 아직 써 보지 않았다." in text  # not decided, not touched
    assert 'reason: "확인할 것이 남았다."' in text  # the reason is left to a person
    job = {"id": "20261212-000000-abcd", "title": "Skill Tool", "status": "done", "result": result, "mode": "rules",
           "week": "2026-W50", "file": "skill.md",
           "stages": [{"name": n, "status": "ok", "since": None, "seconds": 0.1} for n in RULE_STAGES]}
    page = admin.render_job(job, KEY, False)
    assert "reason을 사람이 고쳐야 한다" in page
    assert "reason을 사람이 고쳐야 한다" in admin._result_text(job, job["stages"], result["steps"])


def test_no_reason_note_when_no_answer_changed(repo, tools, tmp_path):
    tools()
    result = check_rules(repo, repo / "issues" / "2026-W50" / "cards" / "tiny.md", tmp_path)
    assert result["answers"] == [] and not result.get("todo")


def test_a_complete_scan_sets_the_card_scan_line(repo, skill, tools, tmp_path):
    tools()
    result = check_rules(repo, skill, tmp_path)
    assert result["ok"] is True, result
    assert "\nscan: REVIEW (10점)\n" in skill.read_text(encoding="utf-8")


def test_a_partial_scan_leaves_the_card_scan_line(repo, skill, tools, tmp_path):
    tools(scan=scan_report([], coverage=40, status="partial"))
    check_rules(repo, skill, tmp_path)
    assert "\nscan: 미검사\n" in skill.read_text(encoding="utf-8")


def test_an_unsafe_scan_field_is_not_edited_and_is_noted(repo, skill, tools, tmp_path):
    skill.write_text(skill.read_text(encoding="utf-8").replace("scan: 미검사", "scan: >\n  미검사"), encoding="utf-8")
    tools()
    result = check_rules(repo, skill, tmp_path)
    assert result["ok"] is True, result
    assert "scan: >\n  미검사" in skill.read_text(encoding="utf-8")
    assert any("scan" in w and "직접" in w for w in result["warnings"])


def test_evidence_is_refused_for_items_the_rule_check_cannot_take(repo, running):
    add_card(repo, "pilot", "Pilot Tool", clean="예")  # every answer but proof is 예: an AI-judged 시범
    app = running()
    origin = {"Origin": f"http://127.0.0.1:{app.port}"}
    status, _, text = app.request("POST", "/evidence", {"k": KEY, "week": "2026-W50", "file": "pilot.md",
                                                        "archived": "아니오"}, origin)
    assert status == 400 and "연구" in text
    assert not evidence_path(repo, "pilot").exists()


# --- v0.6 evidence helpers (pure) ---

def touch(root, rel, text="x"):
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def test_find_skill_parents_root_skill(tmp_path):
    touch(tmp_path, "SKILL.md")
    touch(tmp_path, "sub/SKILL.md")
    assert admin.find_skill_parents(tmp_path) == (True, [])


def test_find_skill_parents_root_parent_is_reported_so_callers_can_avoid_a_whole_repo_scan(tmp_path):
    touch(tmp_path, "foo/SKILL.md")
    touch(tmp_path, "skills/a/SKILL.md")
    root_skill, parents = admin.find_skill_parents(tmp_path)
    assert root_skill is False and tmp_path in parents


def test_find_skill_parents_nested_parents_and_skips(tmp_path):
    for rel in ("skills/a/SKILL.md", "skills/b/SKILL.md", "plugins/p/skills/c/SKILL.md",
                "node_modules/n/SKILL.md", ".hidden/h/SKILL.md", ".git/g/SKILL.md"):
        touch(tmp_path, rel)
    root_skill, parents = admin.find_skill_parents(tmp_path)
    assert root_skill is False
    assert parents == [tmp_path / "plugins" / "p" / "skills", tmp_path / "skills"]
    assert admin.find_skill_parents(tmp_path / "empty-missing") == (False, [])


def multi_report(skills, coverage=86.36, status="partial", files=22, recommendation="DO_NOT_INSTALL", score=100):
    return {"multi_skill": True, "skill_count": len(skills), "max_risk_score": score, "risk_recommendation": recommendation,
            "analysis_completeness": {"coverage_percent": coverage, "status": status, "total_files": files},
            "skills": [{"name": f"s{i}", "issues": issues, "metadata": {"skillspector_version": "2.13.8"},
                        "risk_assessment": {"score": 1, "recommendation": "SAFE"}} for i, issues in enumerate(skills)]}


def test_read_multi_scan_sums_issues_across_skills(tmp_path):
    report = multi_report([[finding("CRITICAL", "code", line=1), finding("HIGH", "docs", line=2)],
                           [finding("HIGH", "instructions", line=3), finding("CRITICAL", "config", "Supply Chain", line=4)], []])
    path = tmp_path / "rec.json"
    path.write_text(json.dumps(report), encoding="utf-8-sig")
    got = admin.read_multi_scan(path)
    got.pop("findings", None)
    assert got == {"tool": "SkillSpector 2.13.8", "recommendation": "DO_NOT_INSTALL", "code_critical": 1, "code_high": 1,
                   "dependency_critical": 1, "docs_high": 1, "score": 100, "coverage": 86.36, "complete": "예", "files": 22}


def test_read_multi_scan_low_coverage_is_incomplete(tmp_path):
    path = tmp_path / "rec.json"
    path.write_text(json.dumps(multi_report([[]], coverage=50.0, status="partial")), encoding="utf-8")
    assert admin.read_multi_scan(path)["complete"] == "아니오"


def test_read_multi_scan_accepts_single_report_and_rejects_garbage(tmp_path):
    report = scan_report([finding("HIGH", "code")])
    report["analysis_completeness"]["total_components"] = 7
    path = tmp_path / "one.json"
    path.write_text(json.dumps(report), encoding="utf-8")
    got = admin.read_multi_scan(path)
    assert got["code_high"] == 1 and got["files"] == 7 and got["recommendation"] == "REVIEW"
    path.write_text("[]", encoding="utf-8")
    with pytest.raises(ValueError):
        admin.read_multi_scan(path)


def part(recommendation="SAFE", code_critical=0, coverage=100.0, files=10, complete="예", score=5):
    return {"tool": "SkillSpector 2.13.8", "recommendation": recommendation, "code_critical": code_critical, "code_high": 1,
            "dependency_critical": 0, "docs_high": 0, "score": score, "coverage": coverage, "complete": complete, "files": files}


def test_merge_skill_scans_worst_sum_weighted(tmp_path):
    merged = admin.merge_skill_scans([part("SAFE", 0, 100.0, 30, score=5), part("DO_NOT_INSTALL", 2, 60.0, 10, "아니오", score=90)])
    assert merged["recommendation"] == "DO_NOT_INSTALL" and merged["code_critical"] == 2 and merged["code_high"] == 2
    assert merged["files"] == 40 and merged["coverage"] == 90.0 and merged["complete"] == "아니오" and merged["score"] == 90
    assert admin.merge_skill_scans([part(files=30), part(coverage=90.0, files=10)])["complete"] == "예"
    low = admin.merge_skill_scans([part(coverage=50.0, files=10, complete="아니오"), part(coverage=100.0, files=1)])
    assert low["complete"] == "아니오"
    assert admin.merge_skill_scans([part("SAFE")]) == part("SAFE")
    with pytest.raises(ValueError):
        admin.merge_skill_scans([])


def osv_report(src, results):
    return {"results": [{"source": {"path": f"{src}/{rel}", "type": "lockfile"},
                         "packages": [{"package": {"name": name, "version": ver, "ecosystem": "npm"},
                                       **({"dependency_groups": ["dev"]} if dev else {}),
                                       "groups": [{"ids": ["G"], "max_severity": sev}], "vulnerabilities": []}
                                      for name, ver, sev, dev in packages]} for rel, packages in results]}


def test_read_osv_runtime_critical_excludes_dev_and_test_paths(tmp_path):
    report = osv_report(tmp_path, [
        ("package-lock.json", [("a", "1.0", "9.8", False), ("b", "2.0", "9.1", True), ("c", "3.0", "7.5", False),
                               ("d", "4.0", "", False)]),
        ("tests/fixtures/package-lock.json", [("e", "5.0", "9.9", False)]),
    ])
    path = tmp_path / "osv.json"
    path.write_text(json.dumps(report), encoding="utf-8")
    got = admin.read_osv(path, src=tmp_path)
    assert got["applies"] == "예" and got["lockfiles"] == 2 and got["vulns"] == 5
    assert got["critical"] == 3 and got["high"] == 4 and got["runtime_critical"] == 1
    assert got["top"] == ["e@5.0 (9.9)", "a@1.0 (9.8)", "b@2.0 (9.1)", "c@3.0 (7.5)", "d@4.0 (0)"]
    assert got["tool"].startswith("OSV-Scanner")


def test_read_osv_no_lockfiles(tmp_path):
    path = tmp_path / "osv.json"
    path.write_text(json.dumps({"results": []}), encoding="utf-8")
    got = admin.read_osv(path)
    assert got["applies"] == "아니오" and got["lockfiles"] == 0 and got["runtime_critical"] == 0 and got["top"] == []
    path.write_text("[]", encoding="utf-8")
    with pytest.raises(ValueError):
        admin.read_osv(path)


def test_repo_kind(tmp_path):
    market, plugin, skills, none = (tmp_path / n for n in ("market", "plugin", "skills", "none"))
    touch(market, ".claude-plugin/marketplace.json")
    touch(market, "x/SKILL.md")
    touch(plugin, ".claude-plugin/plugin.json")
    touch(skills, "skills/a/SKILL.md")
    touch(skills, "skills/b/SKILL.md")
    touch(skills, "node_modules/z/SKILL.md")
    touch(none, "README.md")
    assert admin.repo_kind(market) == ("marketplace", 1)
    assert admin.repo_kind(plugin) == ("plugin", 0)
    assert admin.repo_kind(skills) == ("skills", 2)
    assert admin.repo_kind(none) == ("none", 0)


# --- v0.6 collection: skill folders, dependencies, data-out, step records ---

ALL_TOOLS = ("git", "skillspector", "osv-scanner", "ApplicationInspector.CLI")


def scan_calls(calls):
    return [c for c in calls if c[0] == "skillspector"]


def scanned_dir(call):
    return Path(call[2])


def test_skillspector_scans_each_skill_parent_never_the_root(repo, skill, tools, tmp_path):
    calls = tools(FAKE_REPO="multi", scan=scan_report([finding("HIGH", "code")]))
    result = check_rules(repo, skill, tmp_path)
    assert result["ok"] is True, result
    made = scan_calls(calls())
    assert len(made) == 2
    targets = sorted(scanned_dir(c).as_posix().split("/src/", 1)[1] for c in made)
    assert targets == ["plugins/p/skills", "skills"]
    assert all("--recursive" in c and "--no-llm" in c and "--max-skills" not in c for c in made)
    scan = read_evidence(evidence_path(repo, "skill"))["scan"]
    assert scan["code_high"] == 1 and scan["applies"] == "예"  # the two parts are merged; the same finding counts once
    step = step_of(result, "SkillSpector")
    assert step["result"] == "실행함" and len(step["commands"]) == 2


def test_a_root_skill_is_scanned_once_as_one_skill(repo, skill, tools, tmp_path):
    calls = tools(FAKE_REPO="skill")
    check_rules(repo, skill, tmp_path)
    made = scan_calls(calls())
    assert len(made) == 1 and scanned_dir(made[0]).name == "src" and "--recursive" not in made[0]


def test_skill_folders_right_under_the_root_are_scanned_one_by_one(repo, skill, tools, tmp_path):
    calls = tools(FAKE_REPO="rootdirs")
    check_rules(repo, skill, tmp_path)
    made = {scanned_dir(c).as_posix().split("/src", 1)[1]: "--recursive" in c for c in scan_calls(calls())}
    assert made == {"/skills": True, "/a": False, "/b": False}


def test_more_than_32_skills_under_a_parent_raises_max_skills(repo, skill, tools, tmp_path):
    calls = tools(FAKE_REPO="many")
    check_rules(repo, skill, tmp_path)
    made = scan_calls(calls())
    assert len(made) == 1 and made[0][made[0].index("--max-skills") + 1] == "40"


def test_skill_markers_without_skill_folders_are_not_scanned(repo, skill, tools, tmp_path):
    calls = tools(FAKE_REPO="emptyskills")
    result = check_rules(repo, skill, tmp_path)
    assert not scan_calls(calls())
    assert step_of(result, "SkillSpector")["result"] == "건너뜀"
    assert read_evidence(evidence_path(repo, "skill"))["scan"]["applies"] == "예"


def osv_one(sev="9.8", rel="package-lock.json"):
    return {"results": [{"source": {"path": f"SRC/{rel}", "type": "lockfile"},
                         "packages": [{"package": {"name": "left-pad", "version": "1.0.0", "ecosystem": "npm"},
                                       "groups": [{"ids": ["GHSA-x"], "max_severity": sev}]}]}]}


def test_osv_exit_one_with_a_report_is_evidence(repo, skill, tools, tmp_path):
    calls = tools(names=ALL_TOOLS, osv=osv_one(), FAKE_OSV_EXIT="1")
    result = check_rules(repo, skill, tmp_path)
    assert result["ok"] is True, result
    call = next(c for c in calls() if c[0] == "osv-scanner")
    assert call[1:4] == ["scan", "source", "-r"] and Path(call[4]).name == "src"
    assert call[call.index("--format") + 1] == "json" and "--no-ignore" in call  # clones sit in a git-ignored folder
    deps = read_evidence(evidence_path(repo, "skill"))["deps"]
    assert deps["applies"] == "예" and deps["runtime_critical"] == 1 and deps["top"] == ["left-pad@1.0.0 (9.8)"]
    step = step_of(result, "의존성")
    assert step["result"] == "실행함" and step["commands"][0]["code"] == 1


def test_osv_without_lockfiles_says_it_does_not_apply(repo, skill, tools, tmp_path):
    tools(names=ALL_TOOLS, FAKE_OSV_MODE="nopkg")
    result = check_rules(repo, skill, tmp_path)
    deps = read_evidence(evidence_path(repo, "skill"))["deps"]
    assert deps["applies"] == "아니오" and deps["lockfiles"] == 0
    assert step_of(result, "의존성")["result"] == "실행함"


def test_missing_or_broken_osv_never_fails_the_job(repo, skill, tools, tmp_path):
    tools(names=("git", "skillspector"))
    result = check_rules(repo, skill, tmp_path)
    assert result["ok"] is True and step_of(result, "의존성")["result"] == "건너뜀"
    assert read_evidence(evidence_path(repo, "skill"))["deps"] == {"applies": "확인 못함"}
    tools(names=ALL_TOOLS, osv="not json", FAKE_OSV_EXIT="2")
    result = check_rules(repo, skill, tmp_path, run="second")
    assert result["ok"] is True and step_of(result, "의존성")["result"] == "실패"
    assert read_evidence(evidence_path(repo, "skill"))["deps"] == {"applies": "확인 못함"}


def test_safe_dependencies_and_known_advisories_decide_clean(repo, skill, tools, tmp_path):
    write_operator_evidence(evidence_path(repo, "skill"), {"archived": "아니오", "advisories": "없음"})
    tools(names=ALL_TOOLS, osv=osv_one("5.0"))
    result = check_rules(repo, skill, tmp_path)
    assert clean_answer(result).endswith("모름 → 예")
    assert any(f["id"] == "clean-ok-scanned-auto" for f in result["rules"]["fired"])


def test_runtime_critical_dependencies_leave_clean_open_and_name_them(repo, skill, tools, tmp_path):
    write_operator_evidence(evidence_path(repo, "skill"), {"archived": "아니오"})
    tools(names=ALL_TOOLS, osv=osv_one("9.8"))
    result = check_rules(repo, skill, tmp_path)
    assert clean_answer(result) is None  # never disqualified by dependencies alone
    assert any("left-pad@1.0.0 (9.8)" in hint for hint in result["rules"]["missing"]["clean"])


def data_open(card):
    card.write_text(card.read_text(encoding="utf-8").replace("  data: 예", "  data: 모름"), encoding="utf-8")


def data_answer(result):
    return next((a for a in result["answers"] if a.startswith("질문 3 ")), None)


def test_netcheck_runs_always_and_a_quiet_repo_is_local(repo, skill, tools, tmp_path):
    data_open(skill)
    tools()
    result = check_rules(repo, skill, tmp_path)
    net = read_evidence(evidence_path(repo, "skill"))["net"]
    assert net["checked"] == "예" and net["signals"] == 0 and net["tags"] == [] and net["files"] >= 2
    assert data_answer(result).endswith("모름 → 예")
    assert any(f["id"] == "data-local-auto" for f in result["rules"]["fired"])
    assert step_of(result, "외부 전송")["result"] == "실행함"
    assert step_of(result, "Application Inspector")["result"] == "건너뜀"


def test_data_out_signals_leave_data_open_and_are_shown(repo, skill, tools, tmp_path):
    data_open(skill)
    tools(FAKE_NET="posthog.init('k'); fetch('https://api.openai.com/v1/chat')\n")
    result = check_rules(repo, skill, tmp_path)
    net = read_evidence(evidence_path(repo, "skill"))["net"]
    assert net["telemetry"] == ["PostHog"] and net["model_hosts"] == ["api.openai.com"] and net["signals"] == 2
    assert data_answer(result) is None  # never an automatic 아니오
    hints = " ".join(result["rules"]["missing"]["data"])
    assert "PostHog" in hints and "api.openai.com" in hints


def test_operator_data_out_comes_before_the_automatic_rule(repo, skill, tools, tmp_path):
    data_open(skill)
    write_operator_evidence(evidence_path(repo, "skill"), {"data_out": "있음"})
    tools()
    result = check_rules(repo, skill, tmp_path)
    assert data_answer(result).endswith("모름 → 아니오")
    assert next(f for f in result["rules"]["fired"] if f["question"] == "data")["id"] == "data-out"


AI_REPORT = {"resultCode": 0, "metaData": {"uniqueTags": [
    "OS.Network.Connection.Http", "AI.Library.OpenAI", "CloudServices.Hosting.Azure", "Metadata.Application.Name",
    "Data.Sensitive.Credential", "OS.Network.Connection.Http"]}}


@pytest.mark.parametrize("name", ["ApplicationInspector.CLI", "appinspector"])
def test_application_inspector_tags_are_filtered(repo, skill, tools, tmp_path, name):
    data_open(skill)
    calls = tools(names=("git", "skillspector", name), appinspector=AI_REPORT)
    result = check_rules(repo, skill, tmp_path)
    call = next(c for c in calls() if c[0] == name)
    assert call[1] == "analyze" and Path(call[call.index("-s") + 1]).name == "src"
    assert call[call.index("-f") + 1] == "json"
    out = Path(call[call.index("-o") + 1])
    assert out.name == "appinspector.json" and out.is_file()  # the big report stays in the run folder
    assert call[call.index("-g") + 1] == "**/.git/**,**/node_modules/**"
    net = read_evidence(evidence_path(repo, "skill"))["net"]
    assert net["tags"] == ["AI.Library.OpenAI", "CloudServices.Hosting.Azure", "OS.Network.Connection.Http"]
    assert step_of(result, "Application Inspector")["result"] == "실행함"
    assert data_answer(result) is None
    assert "OS.Network.Connection.Http" in " ".join(result["rules"]["missing"]["data"])


def test_a_failed_application_inspector_never_fails_the_job(repo, skill, tools, tmp_path):
    tools(names=ALL_TOOLS, FAKE_APPINSPECTOR_EXIT="3")
    result = check_rules(repo, skill, tmp_path)
    assert result["ok"] is True and step_of(result, "Application Inspector")["result"] == "실패"
    assert "tags" not in read_evidence(evidence_path(repo, "skill"))["net"]


@pytest.mark.parametrize("kind, expected", [("marketplace", ("marketplace", 1)), ("plugin", ("plugin", 1)),
                                            ("multi", ("skills", 3)), ("plain", ("none", 0))])
def test_repo_kind_and_skill_count_are_evidence(repo, skill, tools, tmp_path, kind, expected):
    tools(FAKE_REPO=kind)
    check_rules(repo, skill, tmp_path)
    found = read_evidence(evidence_path(repo, "skill"))["repo"]
    assert (found["kind"], found["skills"]) == expected


def test_each_step_records_its_commands_with_a_bounded_tail(repo, skill, tools, tmp_path):
    tools(names=ALL_TOOLS, FAKE_NOISE="100")
    result = check_rules(repo, skill, tmp_path)
    assert all(isinstance(step.get("commands"), list) for step in result["steps"])
    clone = step_of(result, "저장소")["commands"]
    assert len(clone) == 1 and "clone" in clone[0]["cmd"] and clone[0]["code"] == 0
    assert isinstance(clone[0]["seconds"], (int, float))
    assert step_of(result, "라이선스")["commands"] == []
    assert step_of(result, "마지막 커밋")["commands"][0]["code"] == 0
    scan = step_of(result, "SkillSpector")["commands"][0]
    assert "skillspector" in scan["cmd"] and "scan" in scan["cmd"]
    assert 0 < len(scan["tail"]) <= 40 and all(len(line) <= 200 for line in scan["tail"])
    assert scan["tail"][-1] == "scanning..."
    assert not any("\x1b" in line for line in scan["tail"])
    assert all(c["tail"] is not scan["tail"] for c in clone)
    assert "scanning..." not in " ".join(clone[0]["tail"])  # each command has its own log


def test_no_clone_replaces_dependency_and_data_out_evidence(repo, skill, tools, tmp_path):
    path = evidence_path(repo, "skill")
    write_evidence(path, {"deps": {"applies": "예", "runtime_critical": 0}, "net": {"checked": "예", "signals": 0}})
    tools(FAKE_GIT="fail")
    result = check_rules(repo, skill, tmp_path)
    evidence = read_evidence(path)
    assert evidence["deps"] == {"applies": "확인 못함"} and evidence["net"] == {"checked": "확인 못함"}
    assert step_of(result, "의존성")["result"] == "건너뜀" and step_of(result, "외부 전송")["result"] == "건너뜀"


@pytest.mark.parametrize("text, expected", [
    ("BSD Zero Clause License\n\nCopyright (C) 2026 by x\n\nPermission to use, copy, modify, and/or distribute this "
     "software for any purpose with or without fee is hereby granted.\n", "0BSD"),
    ("Copyright (C) 2026\n\nPermission to use, copy, modify, and/or distribute this software for any purpose with "
     "or without fee is hereby granted.\n\nTHE SOFTWARE IS PROVIDED", "0BSD"),
    ("This is free and unencumbered software released into the public domain.\n\nAnyone is free to copy", "Unlicense"),
])
def test_0bsd_and_unlicense_are_detected(text, expected):
    assert admin.detect_license(text) == expected


# --- v0.6 screens: step details, no tags unless Application Inspector ran, skill badge ---

def test_failed_or_unreadable_inspector_leaves_net_tags_out(repo, skill, tools, tmp_path):
    tools(names=ALL_TOOLS, FAKE_APPINSPECTOR_EXIT="3")
    check_rules(repo, skill, tmp_path)
    assert "tags" not in read_evidence(evidence_path(repo, "skill"))["net"]
    tools(names=ALL_TOOLS, appinspector="not json")
    result = check_rules(repo, skill, tmp_path, run="second")
    assert step_of(result, "Application Inspector")["result"] == "실패"
    assert "tags" not in read_evidence(evidence_path(repo, "skill"))["net"]


def test_a_successful_inspector_with_no_matching_tags_writes_an_empty_list(repo, skill, tools, tmp_path):
    tools(names=ALL_TOOLS, appinspector={"metaData": {"uniqueTags": ["Metadata.Application.Name"]}})
    check_rules(repo, skill, tmp_path)
    assert read_evidence(evidence_path(repo, "skill"))["net"]["tags"] == []


def test_an_inspector_that_cannot_start_says_so(repo, skill, tools, tmp_path, monkeypatch):
    tools(names=ALL_TOOLS)
    real = admin._find_exe
    monkeypatch.setattr(admin, "_find_exe", lambda root, name: str(tmp_path / "missing.exe")
                        if name == "ApplicationInspector.CLI" else real(root, name))
    result = check_rules(repo, skill, tmp_path)
    step = step_of(result, "Application Inspector")
    assert step["result"] == "실패" and "실행하지 못했다" in step["note"] and "읽지 못했다" not in step["note"]
    assert "tags" not in read_evidence(evidence_path(repo, "skill"))["net"]


def job_with(steps, **extra):
    result = {"ok": True, "message": "끝", "before": "연구", "after": "시범", "steps": steps, "answers": [],
              "restored": [], "outside": []}
    return {"id": "20261212-000000-abcd", "title": "T", "status": "done", "result": result, "mode": "rules", **extra}


def command(cmd="git clone <u>", code=0, seconds=1.5, tail=("line one", "line two")):
    return {"cmd": cmd, "code": code, "seconds": seconds, "tail": list(tail)}


def test_job_page_has_one_closed_details_per_step_with_command_code_seconds_and_tail():
    steps = [{"step": "저장소 받기", "result": "통과", "note": "n", "commands": [command()]},
             {"step": "라이선스", "result": "통과", "note": "n", "commands": []},
             {"step": "보안 검사", "result": "통과", "note": "n",
              "commands": [command("skillspector scan a", 1, 12.25, ["<b>x</b>", "</pre><script>y"]),
                           command("skillspector scan b", 0, 2.0, ["ok"])]}]
    page = admin.render_job(job_with(steps), KEY)
    blocks = re.findall(r'<details class="step-detail">(.*?)</details>', page, re.S)
    assert len(blocks) == 2  # a step with no command has nothing to open
    assert "<summary>" in blocks[0] and "저장소 받기" in blocks[0] and "<details class=\"step-detail\" open" not in page
    assert re.search(r'<div class="code"><pre><code>git clone &lt;u&gt;</code></pre>', blocks[0])
    assert "종료 코드 0" in blocks[0] and "1.5초" in blocks[0]
    assert '<pre class="tail">line one\nline two</pre>' in blocks[0]
    assert blocks[1].count('<div class="code">') == 2 and "종료 코드 1" in blocks[1] and "12.2초" in blocks[1]
    assert "&lt;b&gt;x&lt;/b&gt;" in blocks[1] and "&lt;/pre&gt;&lt;script&gt;y" in blocks[1]
    assert "<script>y" not in page and page.count("</script>") == 1


def test_job_page_shows_a_timed_out_command_and_an_empty_tail():
    page = admin.render_job(job_with([{"step": "s", "result": "실패", "note": "n",
                                       "commands": [command("x", None, 3.0, [])]}]), KEY)
    block = re.search(r'<details class="step-detail">(.*?)</details>', page, re.S).group(1)
    assert "시간 제한" in block and "출력 없음" in block


def test_the_agent_flow_shows_its_command_and_log_tail_the_same_way(tmp_path):
    (tmp_path / "agent.log").write_text("first\n<i>last</i>\n", encoding="utf-8")
    job = {"id": "20261212-000000-abcd", "title": "T", "status": "running", "result": None, "run_dir": str(tmp_path),
           "command": "my-agent -p"}
    page = admin.render_job(job, KEY)
    block = re.search(r'<details class="step-detail">(.*?)</details>', page, re.S).group(1)
    assert "my-agent -p" in block and '<pre class="tail">first\n&lt;i&gt;last&lt;/i&gt;</pre>' in block
    assert "<i>last" not in page


def test_job_page_and_copy_text_are_unchanged_without_commands():
    page = admin.render_job(job_with([{"step": "s", "result": "통과", "note": "n"}]), KEY)
    assert 'class="step-detail"' not in page and "<table" in page


def badge_page(evidence):
    entry = {"name": "Skill Tool", "verdict": "연구", "judged_by": "AI", "week": "2026-W50", "what": "w", "reason": "r",
             "criteria": {"usable": "예", "fit": "예", "data": "예", "source": "예", "clean": "모름", "proof": "모름"},
             "url": "https://github.com/o/r"}
    cards = [{"week": "2026-W50", "file": "skill.md", "title": "Skill Tool", "one_liner": "o", "url": "https://github.com/o/r",
              "body": ""}]
    return admin.render_admin([entry], cards, KEY, [], "", None, {("2026-W50", "skill.md"): evidence})


@pytest.mark.parametrize("kind", ["marketplace", "plugin", "skills"])
def test_admin_row_has_the_skill_badge_for_skill_repos(kind):
    assert "스킬로 바로 사용" in badge_page({"repo": {"kind": kind, "skills": 3}})


@pytest.mark.parametrize("evidence", [{}, {"repo": {"kind": "none", "skills": 0}}, {"repo": "x"}, {"repo": {"kind": ["a"]}}])
def test_admin_row_has_no_skill_badge_without_evidence_or_for_other_repos(evidence):
    assert "스킬로 바로 사용" not in badge_page(evidence)


def test_evidence_table_shows_repo_kind_and_empty_lists_as_none():
    page = badge_page({"repo": {"kind": "skills", "skills": 3}, "net": {"checked": "예", "signals": 0, "tags": []},
                       "deps": {"applies": "예", "top": []}})
    assert "저장소 형태" in page and "SKILL.md 폴더" in page
    assert re.search(r"분석기가 찾은 표시[^<]*<span class=\"from\">자동</span></td><td>없음</td>", page)


# --- fix round 1 ---

def test_truncated_net_scan_is_shown_in_the_table_and_the_step_note():
    page = badge_page({"net": {"checked": "예", "signals": 0, "truncated": "예"}})
    assert re.search(r"외부 전송 점검이 중간에 멈췄나[^<]*<span class=\"from\">자동</span></td><td>예</td>", page)


def test_step_note_says_a_stopped_check_is_no_proof(repo, skill, tools, tmp_path, monkeypatch):
    tools()
    real = admin.netcheck.scan_tree
    monkeypatch.setattr(admin.netcheck, "scan_tree", lambda src, *a, **k: {**real(src, *a, **k), "truncated": "예"})
    result = check_rules(repo, skill, tmp_path)
    note = step_of(result, "외부 전송")["note"]
    assert "한도" in note and "없다는 증거가 아니" in note


def test_agent_log_tail_is_bounded_and_clean(tmp_path):
    lines = [f"l{n}" for n in range(100)] + ["\x1b[31m" + "x" * 500 + "\x1b[0m"]
    (tmp_path / "agent.log").write_text("\n".join(lines) + "\n", encoding="utf-8")
    job = {"id": "20261212-000000-abcd", "title": "T", "status": "running", "result": None, "run_dir": str(tmp_path),
           "command": "a"}
    block = re.search(r'<pre class="tail">(.*?)</pre>', admin.render_job(job, KEY), re.S).group(1).split("\n")
    assert len(block) == 40 and block[-1].endswith("…") and len(block[-1]) <= 200 and "\x1b" not in "".join(block)
    assert block[-2] == "l99"


def test_a_fence_in_a_command_does_not_break_the_code_block():
    page = admin.render_job({"id": "20261212-000000-abcd", "title": "T", "status": "running", "result": None,
                             "command": "a\n```\n<b>x</b>"}, KEY)
    block = re.search(r'<div class="code"><pre><code>(.*?)</code></pre>', page, re.S).group(1)
    assert block == "a\n```\n&lt;b&gt;x&lt;/b&gt;"


# --- v0.6 Task 4: model SDKs in the evidence table, check-all ---

def test_model_sdks_are_a_row_in_the_evidence_table():
    page = badge_page({"net": {"checked": "예", "signals": 1, "model_sdks": ["openai"]}})
    assert re.search(r"모델 SDK[^<]*<span class=\"from\">자동</span></td><td><ul><li>openai</li></ul></td>", page)


def test_step_note_and_data_hint_name_model_sdks(repo, skill, tools, tmp_path):
    tools(FAKE_NET="const o = require('openai')\n")
    skill.write_text(skill.read_text(encoding="utf-8").replace("  data: 예", "  data: 모름"), encoding="utf-8")
    result = check_rules(repo, skill, tmp_path)
    assert result["ok"] is True, result
    assert "모델 SDK openai" in step_of(result, "외부 전송")["note"]
    assert "모델 SDK openai" in result["rules"]["missing"]["data"][0]


GITHUB_CARD = CARD.replace("url: https://example.com/{slug}", "url: https://github.com/example/{slug}")


@pytest.fixture
def fleet(repo):
    """GitHub cards: two AI-judged research cards (W50 and W49) and a trial card; the example.com cards stay out."""
    w50 = repo / "issues" / "2026-W50" / "cards"
    w49 = repo / "issues" / "2026-W49" / "cards"
    w49.mkdir(parents=True)
    (w50 / "skill.md").write_text(GITHUB_CARD.format(title="Skill Tool", slug="skill-tool", clean="모름"), encoding="utf-8")
    (w50 / "trial.md").write_text(GITHUB_CARD.format(title="Trial Tool", slug="trial-tool", clean="예"), encoding="utf-8")
    (w49 / "older.md").write_text(GITHUB_CARD.format(title="Older Tool", slug="older-tool", clean="모름"), encoding="utf-8")
    for week in ("2026-W50", "2026-W49"):
        assert main(["--root", str(repo), "judge", "--week", week], now=NOW) == 0
    write_operator_evidence(evidence_path(repo, "skill"), {"archived": "아니오", "advisories": "없음"})
    for command in (["add", "-A"], ["commit", "-q", "-m", "fleet"]):
        subprocess.run(["git", *command], cwd=repo, check=True)
    return repo


def check_all(repo, jobs=2, only=None):
    lines = []
    summary = admin.run_check_all(repo, jobs, NOW, lines.append, only=only)
    return summary, lines


def card_of(summary, slug):
    return next(item for item in summary["cards"] if item["slug"] == slug)


def test_default_jobs_is_cpus_minus_one_at_most_eight(monkeypatch):
    for cpus, expected in ((None, 1), (1, 1), (2, 1), (4, 3), (16, 8)):
        monkeypatch.setattr(admin.os, "cpu_count", lambda cpus=cpus: cpus)
        assert admin.default_jobs() == expected


def test_check_all_picks_github_cards_rules_for_ai_research_evidence_for_the_rest(fleet, tools):
    tools()
    trial_before = (fleet / "issues" / "2026-W50" / "cards" / "trial.md").read_bytes()
    summary, lines = check_all(fleet)
    modes = {item["slug"]: item["mode"] for item in summary["cards"]}
    assert modes == {"older": "rules", "skill": "rules", "trial": "evidence"}  # tiny and second are not on GitHub
    assert all(item["ok"] for item in summary["cards"]), summary
    # the research card went through the rules: answered and judged again
    assert "  clean: 예" in (fleet / "issues" / "2026-W50" / "cards" / "skill.md").read_text(encoding="utf-8")
    assert card_of(summary, "skill")["after"] == "시범" and card_of(summary, "skill")["before"] == "연구"
    # the trial card only got its evidence file
    # the trial card's answers and body are unchanged; only its scan line took the skill scan result
    assert (fleet / "issues" / "2026-W50" / "cards" / "trial.md").read_bytes() == trial_before.replace(
        "scan: 미검사".encode("utf-8"), "scan: REVIEW (10점)".encode("utf-8"))
    trial = read_evidence(evidence_path(fleet, "trial"))
    assert trial["repo"]["license"] == "MIT" and "kind" in trial["repo"] and "net" in trial
    assert card_of(summary, "trial")["answers"] == [] and card_of(summary, "trial")["after"] == "시범"
    assert read_evidence(fleet / "issues" / "2026-W49" / "evidence" / "older.yaml")["repo"]["license"] == "MIT"
    assert summary["total"] == {"cards": 3, "rules": 2, "evidence": 1, "ok": 3, "failed": 0, "changed": 1}


def test_check_all_prints_one_korean_line_per_card_and_a_total(fleet, tools):
    tools()
    summary, lines = check_all(fleet)
    results = [line for line in lines if re.match(r"2026-W\d\d/\w+: ", line)]
    assert [line.split(":")[0] for line in results] == ["2026-W49/older", "2026-W50/skill", "2026-W50/trial"]
    assert "규칙" in results[1] and "연구" in results[1] and "시범" in results[1]
    assert "근거만" in results[2]
    assert "합계" in lines[-1] and "3장" in lines[-1] and "성공 3" in lines[-1] and "실패 0" in lines[-1]


def test_check_all_writes_a_summary_under_admin_runs(fleet, tools):
    tools()
    summary, lines = check_all(fleet)
    found = list((fleet / "admin-runs").glob("check-all-*/summary.json"))
    assert len(found) == 1 and found[0].parent.name == "check-all-20261211-090000"
    saved = json.loads(found[0].read_text(encoding="utf-8"))
    assert saved["total"] == summary["total"] and len(saved["cards"]) == 3
    assert {item["slug"] for item in saved["cards"]} == {"older", "skill", "trial"}
    skill_dir = found[0].parent / "2026-W50-skill"
    assert (skill_dir / "run.log").is_file() and not (skill_dir / "src").exists()
    steps = json.loads((skill_dir / "result.json").read_text(encoding="utf-8"))["steps"]
    assert any(step["step"] == "저장소 받기" and step["commands"] for step in steps)
    assert found[0].parent.name in lines[-1]
    # a second run in the same second gets its own folder
    check_all(fleet)
    assert len(list((fleet / "admin-runs").glob("check-all-*/summary.json"))) == 2


def test_check_all_only_takes_slugs_or_week_slugs(fleet, tools):
    tools()
    summary, _ = check_all(fleet, only=["trial", "2026-W49/older"])
    assert sorted(item["slug"] for item in summary["cards"]) == ["older", "trial"]
    assert not evidence_path(fleet, "skill").read_text(encoding="utf-8").count("repo:")
    with pytest.raises(ValueError, match="없음"):
        check_all(fleet, only=["tiny"])  # not a GitHub card


def test_check_all_collects_in_parallel_and_applies_in_the_main_thread(fleet, monkeypatch):
    barrier = threading.Barrier(3, timeout=10)
    collected, applied = [], []

    def fake_collect(root, card, run_dir, today, steps):
        barrier.wait()  # only passes when three collections run at the same time
        collected.append(threading.current_thread().name)
        steps.append({"step": "저장소 받기", "result": "통과", "note": "fake"})
        return {"repo": {"collected": today, "license": "MIT"}}

    real_write = admin.write_evidence

    def recording_write(path, auto):
        applied.append((threading.current_thread() is threading.main_thread(), Path(path).stem))
        return real_write(path, auto)

    monkeypatch.setattr(admin, "_collect", fake_collect)
    monkeypatch.setattr(admin, "write_evidence", recording_write)
    summary, _ = check_all(fleet, jobs=3)
    assert all(item["ok"] for item in summary["cards"]), summary
    assert len(set(collected)) == 3
    assert applied == [(True, "older"), (True, "skill"), (True, "trial")]


def test_a_failing_card_is_restored_alone_and_reported(fleet, tools, monkeypatch):
    tools()
    real_apply = admin._apply_week

    failed = []

    def apply_but_not_w50(root, week, now):
        if week == "2026-W50" and not failed:  # the research card (skill) is applied first; the trial card then works
            failed.append(week)
            raise OSError("locked")
        return real_apply(root, week, now)

    monkeypatch.setattr(admin, "_apply_week", apply_but_not_w50)
    skill_before = (fleet / "issues" / "2026-W50" / "cards" / "skill.md").read_bytes()
    operator_before = evidence_path(fleet, "skill").read_bytes()
    summary, lines = check_all(fleet)
    skill = card_of(summary, "skill")
    assert skill["ok"] is False and "예상하지 못한 오류" in skill["message"]
    assert (fleet / "issues" / "2026-W50" / "cards" / "skill.md").read_bytes() == skill_before
    assert evidence_path(fleet, "skill").read_bytes() == operator_before  # its evidence file is put back too
    assert card_of(summary, "older")["ok"] and card_of(summary, "trial")["ok"]
    assert "repo:" in evidence_path(fleet, "trial").read_text(encoding="utf-8")
    assert "repo:" in (fleet / "issues" / "2026-W49" / "evidence" / "older.yaml").read_text(encoding="utf-8")
    assert summary["total"]["failed"] == 1 and "실패 1" in lines[-1]
    assert any(line.startswith("2026-W50/skill: 실패") for line in lines)


def test_an_outside_change_while_applying_fails_only_that_card(fleet, tools, monkeypatch):
    tools()
    real_write = admin.write_evidence

    def write_and_stray(path, auto):
        if Path(path).stem == "trial":
            (fleet / "notes.txt").write_text("changed while applying\n", encoding="utf-8")
        return real_write(path, auto)

    monkeypatch.setattr(admin, "write_evidence", write_and_stray)
    summary, _ = check_all(fleet)
    trial = card_of(summary, "trial")
    assert trial["ok"] is False and trial["outside"] == ["notes.txt"] and "notes.txt" in trial["message"]
    assert not evidence_path(fleet, "trial").exists()
    assert card_of(summary, "skill")["ok"] and card_of(summary, "older")["ok"]
    assert "repo:" in evidence_path(fleet, "skill").read_text(encoding="utf-8")


def test_an_outside_change_during_collection_fails_every_collected_card(fleet, tools):
    tools(FAKE_STRAY=str(fleet / "notes.txt"))
    before = snapshot(fleet)
    summary, lines = check_all(fleet)
    assert [item["ok"] for item in summary["cards"]] == [False, False, False]
    assert all(item["outside"] == ["notes.txt"] for item in summary["cards"])
    after = snapshot(fleet)
    after.pop("notes.txt")
    before.pop("notes.txt")
    assert {k: v for k, v in after.items() if not k.startswith("admin-runs/")} == \
        {k: v for k, v in before.items() if not k.startswith("admin-runs/")}
    assert summary["total"]["failed"] == 3


def test_check_all_command(fleet, tools, capsys):
    tools()
    assert main(["--root", str(fleet), "check-all", "--jobs", "2", "--only", "trial"], now=NOW) == 0
    out = capsys.readouterr().out.splitlines()
    assert any(line.startswith("2026-W50/trial: 근거만") for line in out)
    assert "합계" in out[-1]
    assert main(["--root", str(fleet), "check-all", "--jobs", "0"], now=NOW) == 1
    assert "--jobs" in capsys.readouterr().err


# --- final fix wave ---
def test_merged_scan_is_incomplete_when_a_part_has_no_coverage_or_files():
    bare = {"tool": "SkillSpector", "recommendation": "SAFE", "code_critical": 0, "code_high": 0, "complete": "아니오"}
    merged = admin.merge_skill_scans([part("SAFE", 0, 100.0, 10), bare])
    assert merged["complete"] == "아니오" and merged["coverage"] == 100.0
    no_files = admin.merge_skill_scans([part("SAFE", 0, 100.0, 10), part("SAFE", 0, 5.0, 0, "아니오")])
    assert no_files["complete"] == "아니오"
    assert admin.merge_skill_scans([part(coverage=100.0, files=10), part(coverage=90.0, files=10, complete="아니오")])[
        "complete"] == "아니오"
    evidence = {"repo": {"last_commit": date(2026, 12, 1)}, "operator": {"archived": "아니오", "advisories": "없음"},
                "deps": {"applies": "예", "runtime_critical": 0, "unscored": 0},
                "scan": {**{k: v for k, v in merged.items()}, "applies": "예", "code_high": 0}}
    card = {"criteria": {"usable": "예", "fit": "예", "data": "예", "source": "예", "clean": "모름", "proof": "모름"}}
    rules = load_rules(ROOT / "rules" / "promote.yaml")
    assert "clean" not in admin.evaluate(rules, evidence, card, today=date(2026, 12, 12))["answers"]


def test_read_osv_counts_unscored_runtime_groups_apart(tmp_path):
    report = osv_report(tmp_path, [
        ("package-lock.json", [("a", "1.0", "", False), ("b", "2.0", "n/a", False), ("c", "3.0", "", True)]),
        ("examples/package-lock.json", [("d", "4.0", "", False)]),
    ])
    path = tmp_path / "osv.json"
    path.write_text(json.dumps(report), encoding="utf-8")
    got = admin.read_osv(path, src=tmp_path)
    assert got["unscored"] == 2 and got["runtime_critical"] == 0


def test_runtime_skip_path_matches_whole_parts_only(tmp_path):
    report = osv_report(tmp_path, [
        ("testimonials/package-lock.json", [("a", "1.0", "9.8", False)]),
        ("examples-app/package-lock.json", [("b", "1.0", "9.8", False)]),
        ("benchmarks/package-lock.json", [("c", "1.0", "9.8", False)]),
        ("fixtures/package-lock.json", [("d", "1.0", "9.8", False)]),
        ("doc/package-lock.json", [("e", "1.0", "9.8", False)]),
    ])
    path = tmp_path / "osv.json"
    path.write_text(json.dumps(report), encoding="utf-8")
    assert admin.read_osv(path, src=tmp_path)["runtime_critical"] == 2  # testimonials, examples-app (doc is skipped)


def test_check_all_refuses_more_than_sixteen_jobs(fleet, tools, capsys):
    with pytest.raises(ValueError, match="16"):
        check_all(fleet, jobs=17)
    assert main(["--root", str(fleet), "check-all", "--jobs", "17"], now=NOW) == 1
    assert "--jobs" in capsys.readouterr().err


def test_check_all_takes_the_run_lock_and_refuses_when_held(fleet, tools, capsys):
    tools()
    lock = fleet / "admin-runs" / ".lock"
    lock.parent.mkdir(parents=True, exist_ok=True)
    lock.write_text("admin\n", encoding="utf-8")
    with pytest.raises(ValueError, match="다른 작업"):
        check_all(fleet, only=["trial"])
    assert main(["--root", str(fleet), "check-all", "--only", "trial"], now=NOW) == 1
    assert "다른 작업" in capsys.readouterr().err
    assert not list((fleet / "admin-runs").glob("check-all-*"))
    lock.unlink()
    summary, _ = check_all(fleet, only=["trial"])
    assert summary["total"]["ok"] == 1 and not lock.exists()


def test_a_stale_run_lock_is_taken_over(fleet, tools):
    tools()
    lock = fleet / "admin-runs" / ".lock"
    lock.parent.mkdir(parents=True, exist_ok=True)
    lock.write_text("old\n", encoding="utf-8")
    old = time.time() - 7 * 3600
    os.utime(lock, (old, old))
    summary, _ = check_all(fleet, only=["trial"])
    assert summary["total"]["ok"] == 1 and not lock.exists()


def test_check_all_releases_the_lock_after_an_error(fleet, tools, monkeypatch):
    tools()
    monkeypatch.setattr(admin, "_check_targets", lambda root, only: (_ for _ in ()).throw(ValueError("boom")))
    with pytest.raises(ValueError, match="boom"):
        check_all(fleet)
    assert not (fleet / "admin-runs" / ".lock").exists()


def test_admin_refuses_a_job_while_check_all_holds_the_lock(repo, skill, tools, running):
    tools()
    app = running()
    origin = {"Origin": f"http://127.0.0.1:{app.port}"}
    lock = repo / "admin-runs" / ".lock"
    lock.parent.mkdir(parents=True, exist_ok=True)
    lock.write_text("check-all\n", encoding="utf-8")
    form = {"k": KEY, "week": "2026-W50", "file": "skill.md", "mode": "rules"}
    status, _, body = app.request("POST", "/promote", form, origin)
    assert status == 409 and "check-all" in body
    evidence_form = {"k": KEY, "week": "2026-W50", "file": "skill.md", "archived": "아니오"}
    assert app.request("POST", "/evidence", evidence_form, origin)[0] == 409
    lock.unlink()
    status, response, _ = app.request("POST", "/promote", form, origin)
    assert status == 303
    assert lock.exists() or 'class="outcome' in app.request("GET", response.getheader("Location"))[2]
    finish(app, response.getheader("Location"))
    assert not lock.exists()


def test_merged_completeness_follows_each_part_complete():
    bare = {"tool": "SkillSpector", "recommendation": "SAFE", "code_critical": 0, "code_high": 0, "complete": "예"}
    merged = admin.merge_skill_scans([dict(bare), dict(bare)])
    assert merged["complete"] == "예" and "coverage" not in merged
    assert admin.merge_skill_scans([part(files=10), part(coverage=79.0, files=10, complete="아니오")])["complete"] == "아니오"


# --- scan findings never disqualify; dedupe and scan.top ---
def _evidence_after(repo, skill, tools, tmp_path, report):
    tools(scan=report)
    result = check_rules(repo, skill, tmp_path)
    assert result["ok"] is True, result
    return result, read_evidence(evidence_path(repo, "skill"))


def test_code_findings_keep_clean_unknown_and_hint_with_scan_top(repo, skill, tools, tmp_path):
    report = scan_report([finding("HIGH", "code", "Credential Access", 7, "os.environ['API_KEY']", confidence=0.9)])
    result, evidence = _evidence_after(repo, skill, tools, tmp_path, report)
    assert result["answers"] == []
    assert evidence["scan"]["code_high"] == 1 and "findings" not in evidence["scan"]
    assert evidence["scan"]["top"] == ["HIGH Credential Access x/a.py:7 \u2014 os.environ['API_KEY']"]
    hint = " ".join(result["rules"]["missing"]["clean"])
    assert "보안 검사 지적 1건을 사람이 읽고 근거 폼의 '보안 검토(사람)'에 적는다(scan.top)" in hint and "os.environ['API_KEY']" in hint


def test_scan_top_is_capped_sorted_and_trimmed():
    issues = [finding("HIGH", "code", "C", n, "p", confidence=0.5) for n in range(1, 8)]
    issues += [finding("HIGH", "code", "C", 20, "x" * 300, confidence=0.99), finding("CRITICAL", "instructions", "D", 30, "crit"),
               finding("CRITICAL", "docs", "D", 31, "docs only"), finding("MEDIUM", "code", "D", 32, "medium")]
    top = admin.scan_top(admin._findings(issues, "s"))
    assert len(top) == 8 and top[0] == "CRITICAL D s/a.py:30 \u2014 crit"
    assert top[1].startswith("HIGH C s/a.py:20 \u2014 xxx") and len(top[1].split(" \u2014 ", 1)[1]) == 120
    assert not any("docs only" in t or "medium" in t for t in top)


def test_findings_are_deduplicated_within_a_report_and_by_finding_id(tmp_path):
    issues = [finding("HIGH", "code", "C", 1, "p"), finding("HIGH", "code", "C", 1, "p"),
              finding("HIGH", "code", "C", 2, "p"), finding("CRITICAL", "code", "C", 3, "q", finding_id="f1"),
              finding("CRITICAL", "code", "C", 9, "other", finding_id="f1")]
    path = tmp_path / "scan.json"
    path.write_text(json.dumps(scan_report(issues)), encoding="utf-8")
    got = admin.read_scan(path)
    assert (got["code_critical"], got["code_high"]) == (1, 2)


def test_same_skill_under_two_parents_is_counted_once_across_parts(tmp_path):
    one = tmp_path / "one.json"
    two = tmp_path / "two.json"
    for path, extra in ((one, []), (two, [finding("HIGH", "code", "C", 99, "only here")])):
        report = multi_report([[finding("HIGH", "code", "C", 1, "p")] + extra])
        report["skills"][0]["name"] = "x"
        path.write_text(json.dumps(report), encoding="utf-8")
    merged = admin.merge_skill_scans([admin.read_multi_scan(one), admin.read_multi_scan(two)])
    assert merged["code_high"] == 2 and "findings" not in merged
    assert len(merged["top"]) == 2


def test_job_page_survives_an_unreadable_radar_file(repo, skill, tools, running):
    tools()
    app = running()
    origin = {"Origin": f"http://127.0.0.1:{app.port}"}
    form = {"k": KEY, "week": "2026-W50", "file": "skill.md", "mode": "rules"}
    status, response, _ = app.request("POST", "/promote", form, origin)
    assert status == 303
    location = response.getheader("Location")
    finish(app, location)
    (repo / "radar.yaml").write_text("", encoding="utf-8")  # what a reader sees mid-write without atomic replace
    status, _, body = app.request("GET", location)
    assert status == 200 and 'class="outcome' in body


def test_guarded_snapshot_skips_write_temp_files(repo):
    (repo / "issues" / "2026-W50" / ".README.md.tmp").write_text("half", encoding="utf-8")
    (repo / ".radar.yaml.ab12cd34.tmp").write_text("half", encoding="utf-8")
    assert not any(rel.endswith(".tmp") for rel in admin._guarded(repo))


# --- v0.6.1 Task 1: GitHub meta, runtime path filter, scan line ---

@pytest.fixture(autouse=True)
def _network_off(monkeypatch):
    monkeypatch.delenv("AX_RADAR_ALLOW_NETWORK", raising=False)
    admin.GITHUB_LIMIT.clear()
    yield
    admin.GITHUB_LIMIT.clear()


class FakeGitHub:
    """A fetch callable for read_github_meta: answers by URL suffix; records every call."""

    def __init__(self, repo=None, advisories=None, error=None):
        self.repo, self.advisories, self.error, self.calls = repo or {"archived": False}, advisories or [], error, []

    def __call__(self, url, headers=None):
        self.calls.append((url, dict(headers or {})))
        if self.error is not None:
            raise self.error
        return json.dumps(self.advisories if "/security-advisories" in url else self.repo).encode("utf-8")


def http_error(code):
    import urllib.error
    return urllib.error.HTTPError("https://api.github.com/x", code, "x", {}, None)


@pytest.fixture
def network_on(monkeypatch):
    monkeypatch.setenv("AX_RADAR_ALLOW_NETWORK", "1")


def test_github_meta_archived_repository(network_on):
    fake = FakeGitHub(repo={"archived": True})
    got = admin.read_github_meta("https://github.com/o/r", fake, today=date(2026, 12, 13))
    assert got == {"archived": "예", "advisories": "없음", "advisories_open": 0, "meta_source": "GitHub API",
                   "meta_date": date(2026, 12, 13)}
    urls = [url for url, _ in fake.calls]
    assert urls[0] == "https://api.github.com/repos/o/r" and "/repos/o/r/security-advisories?state=published" in urls[1]
    assert all(headers.get("Accept") == "application/vnd.github+json" for _, headers in fake.calls)
    assert not any("Authorization" in headers for _, headers in fake.calls)


def test_github_meta_counts_advisories_without_a_patch(network_on):
    fixed = {"vulnerabilities": [{"package": {"name": "a"}, "patched_versions": "1.2.3"}]}
    open_one = {"vulnerabilities": [{"package": {"name": "a"}, "patched_versions": None},
                                    {"package": {"name": "b"}, "patched_versions": None}]}
    got = admin.read_github_meta("https://github.com/o/r", FakeGitHub(advisories=[fixed, open_one]))
    assert got["archived"] == "아니오" and got["advisories"] == "있음" and got["advisories_open"] == 1
    blank = {"vulnerabilities": [{"patched_versions": ""}]}
    assert admin.read_github_meta("https://github.com/o/r", FakeGitHub(advisories=[fixed, blank]))["advisories_open"] == 1
    assert admin.read_github_meta("https://github.com/o/r", FakeGitHub(advisories=[fixed]))["advisories"] == "없음"


def test_github_meta_an_advisory_with_a_patched_line_is_fixed(network_on):
    """The modelcontextprotocol/servers shape: the current line has a patched version, an old date-versioned line
    has none. The notice is fixed for anyone who installs the current line."""
    notice = {"ghsa_id": "GHSA-xxxx", "vulnerabilities": [
        {"package": {"ecosystem": "npm", "name": "@modelcontextprotocol/server-filesystem"},
         "vulnerable_version_range": "< 0.6.4", "patched_versions": "0.6.4"},
        {"package": {"ecosystem": "npm", "name": "@modelcontextprotocol/server-filesystem"},
         "vulnerable_version_range": "<= 2025.7.1", "patched_versions": None}]}
    got = admin.read_github_meta("https://github.com/o/r", FakeGitHub(advisories=[notice] * 9))
    assert got["advisories"] == "없음" and got["advisories_open"] == 0
    no_package = {"vulnerabilities": []}  # nothing says it was fixed: count it as open
    assert admin.read_github_meta("https://github.com/o/r", FakeGitHub(advisories=[no_package]))["advisories_open"] == 1


@pytest.mark.parametrize("error,word", [(http_error(403), "한도"), (http_error(404), "찾지"), (OSError("boom"), "접속")])
def test_github_meta_failure_is_a_plain_reason(network_on, error, word):
    got = admin.read_github_meta("https://github.com/o/r", FakeGitHub(error=error))
    assert list(got) == ["meta_error"] and word in got["meta_error"]


def test_github_meta_bad_json_is_an_error(network_on):
    got = admin.read_github_meta("https://github.com/o/r", lambda url, headers=None: b"not json")
    assert list(got) == ["meta_error"]


@pytest.mark.parametrize("url", ["https://github.com/o/r", "https://github.com/o/r.git",
                                 "https://github.com/o/r/tree/main/docs", "https://github.com/o/r/releases/tag/v1"])
def test_github_meta_takes_owner_and_name_from_card_urls(network_on, url):
    fake = FakeGitHub()
    admin.read_github_meta(url, fake)
    assert fake.calls[0][0] == "https://api.github.com/repos/o/r"


@pytest.mark.parametrize("url", ["https://example.com/o/r", "https://github.com/o", "https://gitlab.com/o/r"])
def test_github_meta_does_not_call_for_other_addresses(network_on, url):
    fake = FakeGitHub()
    got = admin.read_github_meta(url, fake)
    assert fake.calls == [] and list(got) == ["meta_error"]


def test_github_meta_does_not_call_when_the_network_is_off():
    fake = FakeGitHub()
    got = admin.read_github_meta("https://github.com/o/r", fake)
    assert fake.calls == [] and "AX_RADAR_ALLOW_NETWORK" in got["meta_error"]


def test_a_new_collection_does_not_keep_the_old_archived_value(tmp_path):
    path = tmp_path / "e.yaml"
    write_evidence(path, {"repo": {"license": "MIT", "archived": "예", "advisories": "있음", "advisories_open": 2}})
    write_evidence(path, {"repo": {"license": "MIT", "meta_error": "읽지 못함"}})
    assert read_evidence(path)["repo"] == {"license": "MIT", "meta_error": "읽지 못함"}


def test_gather_merges_the_meta_into_repo_and_a_failure_into_meta_error(fleet, tools, monkeypatch):
    tools()
    monkeypatch.setenv("AX_RADAR_ALLOW_NETWORK", "1")
    monkeypatch.setattr(admin, "fetch_url", FakeGitHub(repo={"archived": True}))
    check_all(fleet, only=["trial"])
    repo_part = read_evidence(evidence_path(fleet, "trial"))["repo"]
    assert repo_part["archived"] == "예" and repo_part["meta_source"] == "GitHub API" and "meta_error" not in repo_part
    monkeypatch.setattr(admin, "fetch_url", FakeGitHub(error=http_error(403)))
    check_all(fleet, only=["trial"])
    repo_part = read_evidence(evidence_path(fleet, "trial"))["repo"]
    assert "archived" not in repo_part and "한도" in repo_part["meta_error"]


def test_runtime_skip_path_covers_site_docs_demo_and_test_folders(tmp_path):
    names = ["site", "website", "www", "doc", "documentation", "demo", "demos", "playground", "sample", "samples",
             "__tests__", "e2e"]
    report = osv_report(tmp_path, [(f"{name}/package-lock.json", [("a", "1.0", "9.8", False)]) for name in names])
    path = tmp_path / "osv.json"
    path.write_text(json.dumps(report), encoding="utf-8")
    assert admin.read_osv(path, src=tmp_path)["runtime_critical"] == 0
    report = osv_report(tmp_path, [("site/package-lock.json", [("a", "1.0", "9.8", False)]),
                                   ("telemetry-worker/package-lock.json", [("b", "1.0", "9.8", False)])])
    path.write_text(json.dumps(report), encoding="utf-8")
    assert admin.read_osv(path, src=tmp_path)["runtime_critical"] == 1


def test_check_all_updates_the_scan_line_of_a_non_research_card(fleet, tools):
    tools()
    path = fleet / "issues" / "2026-W50" / "cards" / "trial.md"
    assert "scan: 미검사" in path.read_text(encoding="utf-8")
    before = read_cards(path.parent)
    summary, _ = check_all(fleet, only=["trial"])
    text = path.read_text(encoding="utf-8")
    assert "scan: 미검사" not in text and re.search(r"^scan: REVIEW \(10점\)$", text, re.M)
    after = next(card for card in read_cards(path.parent) if card["file"] == "trial.md")
    old = next(card for card in before if card["file"] == "trial.md")
    assert after["criteria"] == old["criteria"] and after["verdict"] == old["verdict"]
    assert card_of(summary, "trial")["mode"] == "evidence" and card_of(summary, "trial")["after"] == "시범"


def test_check_all_and_admin_tell_when_the_network_is_off(fleet, tools, capsys):
    tools()
    _, lines = check_all(fleet, only=["trial"])
    assert any("AX_RADAR_ALLOW_NETWORK" in line for line in lines)


def test_after_the_first_rate_limit_no_more_calls_are_made_in_that_run(network_on):
    first = FakeGitHub(error=http_error(403))
    got = admin.read_github_meta("https://github.com/o/r", first)
    assert "60" in got["meta_error"] and "시간" in got["meta_error"] and len(first.calls) == 1
    later = FakeGitHub()
    again = admin.read_github_meta("https://github.com/o/other", later)
    assert later.calls == [] and "60" in again["meta_error"]
    admin.GITHUB_LIMIT.clear()  # a new run starts
    assert admin.read_github_meta("https://github.com/o/other", later)["archived"] == "아니오"


def test_a_429_also_stops_further_calls(network_on):
    admin.read_github_meta("https://github.com/o/r", FakeGitHub(error=http_error(429)))
    later = FakeGitHub()
    admin.read_github_meta("https://github.com/o/s", later)
    assert later.calls == []


def test_check_all_stops_calling_github_after_a_limit_and_names_the_limit(fleet, tools, monkeypatch):
    tools()
    monkeypatch.setenv("AX_RADAR_ALLOW_NETWORK", "1")
    fake = FakeGitHub(error=http_error(403))
    monkeypatch.setattr(admin, "fetch_url", fake)
    _, lines = check_all(fleet, jobs=1)
    assert len(fake.calls) == 1  # three GitHub cards, one call: the first answer was the limit
    assert any("60" in line and "시간" in line for line in lines[:2])
    assert "한도" in read_evidence(evidence_path(fleet, "trial"))["repo"]["meta_error"]


# --- v0.6.1 Task 3: reading a result, field guidance ---

GH = "https://github.com/example/skill-tool"
OPEN_CRITERIA = {"usable": "모름", "fit": "예", "data": "예", "source": "아니오", "clean": "모름", "proof": "모름"}
SOME_EVIDENCE = {"repo": {"license": "MIT", "last_commit": date(2026, 12, 1), "kind": "none", "collected": date(2026, 12, 11),
                          "meta_error": "GitHub에 접속하지 못했다"},
                 "scan": {"applies": "예"},
                 "deps": {"applies": "예", "vulns": 3, "critical": 1, "high": 1, "runtime_critical": 1, "unscored": 0,
                          "top": ["left-pad@1.0 (9.8)"]},
                 "net": {"checked": "예", "signals": 0, "truncated": "아니오", "tags": [], "telemetry": [], "hosts": []}}


def reading_job(criteria=None, evidence=None, url=GH, fired=(), missing=None, before="연구", after="연구", ok=True,
                status="done", mode="rules"):
    result = {"ok": ok, "steps": [], "before": before, "after": after, "message": "m", "outside": [], "restored": [],
              "answers": [], "todo": [], "warnings": [], "evidence": SOME_EVIDENCE if evidence is None else evidence,
              "criteria": criteria or OPEN_CRITERIA, "url": url,
              "rules": {"label": "rules/promote.yaml v1.2", "checked": [], "missing": missing or {}, "fired": list(fired)}}
    return {"id": "20261212-000000-abcd", "title": "Skill Tool", "status": status, "result": result, "mode": mode,
            "week": "2026-W50", "file": "skill.md", "before": before,
            "stages": [{"name": n, "status": "ok", "since": None, "seconds": 0.1} for n in RULE_STAGES]}


def reading_block(page):
    found = re.search(r'<section class="read-result".*?</section>', page, re.S)
    assert found, "결과 읽기가 없다"
    return found.group(0)


def test_result_reading_sits_above_the_step_rail():
    page = admin.render_job(reading_job(), KEY, True)
    block = reading_block(page)
    assert "결과 읽기" in block
    assert page.index('class="read-result"') < page.index('class="wizard"') < page.index('class="rail-box"')
    assert page.count('class="rail-box"') == 1 and "단계별 명령과 출력" not in block  # the rail stays as it was


def test_result_reading_conclusion_counts_the_five_questions():
    block = reading_block(admin.render_job(reading_job(), KEY, True))
    line = re.search(r'<p class="read-line[^"]*">(.*?)</p>', block, re.S).group(1)
    assert "연구 유지" in line and "질문 5개 중 3개 확인, 2개 남음" in line
    moved = reading_block(admin.render_job(reading_job(criteria={**OPEN_CRITERIA, "usable": "예", "clean": "예",
                                                                  "source": "예"}, after="시범"), KEY, False))
    assert "연구 → 시범" in moved and "질문 5개 모두 확인" in moved


def test_copied_result_uses_the_result_bands_words_and_the_band_is_neutral_when_nothing_changed():
    job = reading_job(before="연구", after="시범")
    text = admin._result_text(job, job["stages"], [])
    assert "성공" not in text and "판정이 연구에서 시범으로 바뀌었다." in text
    failed = reading_job(ok=False)
    assert "작업이 실패했다." in admin._result_text(failed, failed["stages"], []) and "실패 -" not in admin._result_text(failed, failed["stages"], [])
    same = admin.render_job(reading_job(), KEY, False)
    assert '<p class="outcome same">' in same and "작업이 끝났다. 판정은 그대로 연구다." in same
    assert '<p class="outcome yes">' in admin.render_job(job, KEY, False)


def test_job_page_folds_the_analyzer_tags_and_escapes_them():
    evidence = {**SOME_EVIDENCE, "net": {"checked": "예", "signals": 2, "truncated": "아니오",
                                         "tags": ["AI.Library.GenerativeAI", "<script>x</script>"], "telemetry": [], "hosts": []}}
    page = admin.render_job(reading_job(evidence=evidence), KEY, False)
    assert "분석기가 찾은 표시 2개 보기" in page and "AI.Library.GenerativeAI" in page
    assert "<script>x" not in page and "&lt;script&gt;x" in page


def test_narrow_screen_css_drops_the_label_colon_on_a_colspan_row_and_the_home_title_breaks_after_a_slash():
    page = admin.render_job(reading_job(), KEY, False)
    assert ".stack td[colspan]::before { content: none; }" in page
    assert ".row-title" in page and "overflow-wrap: anywhere" not in re.search(r"\.row-title \{[^}]*\}", page).group(0)


def test_result_reading_has_five_question_lines_with_marks():
    block = reading_block(admin.render_job(reading_job(fired=[{"question": "fit", "answer": "예", "id": "x",
                                                               "reason": "이유 문장"}]), KEY, True))
    lines = re.findall(r'<li class="question (q-\w+)">(.*?)</li>', block, re.S)
    assert len(lines) == 5
    from ax_radar.rubric import CRITERIA
    for (state, text), criterion in zip(lines, CRITERIA[:5]):
        assert criterion["question"] in text
    assert [state for state, _ in lines] == ["q-unknown", "q-ok", "q-ok", "q-read", "q-unknown"]
    assert "?" in lines[0][1] and "✔" in lines[1][1] and "✖" in lines[3][1]
    assert "이번에 정함" in lines[1][1] and "이유 문장" in lines[1][1]
    assert "카드에 이미" in lines[2][1]
    assert "실제로 돌려 본 기록" in lines[0][1]  # why usable is still open, in plain words
    assert "clean-" not in lines[4][1] and "operator." not in lines[4][1]


def test_result_reading_lists_numbered_todos_with_links():
    block = reading_block(admin.render_job(reading_job(), KEY, True))
    groups = re.findall(r'<div class="todo-group">(.*?)</div>', block, re.S)
    assert len(groups) == 2  # usable and clean are open
    for group in groups:
        assert re.search(r'<ol class="todo-steps">\s*<li>', group)
    usable, clean = groups
    assert "바로 써 보기" in usable and "--agent" in usable and "trial.verified" in usable
    assert f'href="{GH}"' in clean and f'href="{GH}/security"' in clean and f'href="{GH}/security/advisories"' in clean
    assert "보안 검토(사람)" in clean and "근거 폼" in clean
    assert "자동으로 읽지 못함" in clean and "GitHub에 접속하지 못했다" in clean  # meta_error: check by hand


def test_fit_todo_points_to_the_card_section_and_context():
    block = reading_block(admin.render_job(reading_job(criteria={**OPEN_CRITERIA, "fit": "모름"}), KEY, True))
    fit = next(g for g in re.findall(r'<div class="todo-group">(.*?)</div>', block, re.S) if "업무에 쓸 곳" in g)
    assert "이런 분께" in fit and "CONTEXT.md" in fit


def test_result_reading_without_github_gives_text_only_guidance():
    block = reading_block(admin.render_job(reading_job(url="https://example.com/x", evidence={}), KEY, True))
    assert "https://example.com/x/security" not in block and "/security" not in block
    assert "카드 주소" in block


def test_result_reading_folds_the_evidence_detail_with_the_safety_summary():
    block = reading_block(admin.render_job(reading_job(), KEY, True))
    fold = re.search(r'<details class="fold[^"]*"><summary>근거 자세히</summary>(.*?)</details>', block, re.S)
    assert fold and "<details class=\"fold\" open" not in block
    summary = admin.safety.summarize(SOME_EVIDENCE, GH)
    for row in summary["rows"]:
        assert row["name"] in fold.group(1) and html.escape(row["text"]) in fold.group(1)
    assert 'class="status s-' in fold.group(1)


def test_no_result_reading_while_running_or_after_a_failure():
    running_page = admin.render_job({**reading_job(), "status": "running", "result": None}, KEY)
    assert 'class="read-result"' not in running_page
    failed = admin.render_job(reading_job(ok=False), KEY)
    assert 'class="read-result"' not in failed


def test_agent_job_shows_result_reading_when_the_data_exists():
    page = admin.render_job(reading_job(mode="agent"), KEY, True)
    assert 'class="read-result"' in page
    job = reading_job(mode="agent")
    del job["result"]["criteria"]
    assert 'class="read-result"' not in admin.render_job(job, KEY, True)


def test_rule_job_result_carries_the_card_answers_and_url(repo, skill, tools, tmp_path):
    tools()
    result = check_rules(repo, skill, tmp_path)
    assert result["ok"] is True, result
    assert result["url"] == GH and set(result["criteria"]) >= {"usable", "fit", "data", "source", "clean", "proof"}
    job = {"id": "20261212-000000-abcd", "title": "Skill Tool", "status": "done", "result": result, "mode": "rules",
           "week": "2026-W50", "file": "skill.md", "before": "연구",
           "stages": [{"name": n, "status": "ok", "since": None, "seconds": 0.1} for n in RULE_STAGES]}
    assert "질문 5개 중" in reading_block(admin.render_job(job, KEY, True))


def evidence_form(evidence, url=GH):
    return "".join(admin._evidence_form(KEY, {"week": "2026-W50", "file": "skill.md", "url": url}, evidence, True))


def field_of(form, name):
    """The one operator field (its <div class="field">) that holds the input `name`."""
    (found,) = [chunk.split("<!-- /field -->")[0] for chunk in form.split('<div class="field">')[1:]
                if f'name="{name}"' in chunk.split("<!-- /field -->")[0]]
    return found


def test_every_operator_field_says_where_what_and_what_to_write():
    form = evidence_form({})
    fields = re.findall(r'<div class="field">(.*?)</div>\s*<!-- /field -->', form, re.S)
    names = [re.search(r'name="(\w+)"', field).group(1) for field in fields]
    assert names == ["archived", "advisories", "data_out", "source_link", "scan_reviewed"]
    for field in fields:
        assert "어디서 보나" in field and "무엇을 보나" in field and "무엇을 적나" in field, field


def test_field_links_come_from_the_card_url():
    form = evidence_form({})
    for link in (GH, f"{GH}/security", f"{GH}/security/advisories", f"{GH}/blob/HEAD/LICENSE"):
        assert f'href="{link}"' in form, link
    assert "This repository has been archived" in form
    other = evidence_form({}, url="https://example.com/x")
    assert "/security" not in other and "카드 주소" in other


def test_automatic_values_show_with_their_source_and_date():
    evidence = {"repo": {"archived": "아니오", "advisories": "없음", "advisories_open": 0, "meta_source": "GitHub API",
                         "meta_date": date(2026, 12, 11)}}
    form = evidence_form(evidence)
    archived = field_of(form, "archived")
    assert "읽은 결과" in archived and "아니오" in archived and "GitHub API" in archived and "2026-12-11" in archived
    advisories = field_of(form, "advisories")
    assert "읽은 결과" in advisories and "0건" in advisories
    assert "읽은 결과" not in field_of(evidence_form({}), "archived")
    assert "읽은 결과" not in field_of(form, "source_link")


def test_meta_error_gives_a_manual_check_order():
    form = evidence_form({"repo": {"meta_error": "GitHub에 접속하지 못했다"}})
    assert "자동으로 읽지 못함" in form and "GitHub에 접속하지 못했다" in form
    order = re.search(r'<ol class="manual">(.*?)</ol>', form, re.S)
    assert order and order.group(1).count("<li>") >= 3 and "손으로 확인하는 순서" in form
    assert '<ol class="manual">' not in evidence_form({})


def test_scan_review_field_is_renamed_and_explained():
    form = evidence_form({})
    assert "보안 검토(사람)" in form and "보안 지적 검토" not in form
    review = field_of(form, "scan_reviewed")
    assert "실행 코드 주요 지적" in review and "의존성" in review and "외부 전송" in review and "분석기가 찾은 표시" in review
    assert "예" in review and "아니오" in review
    assert "이 PC 밖에서" in form  # the other-scan group is only for a scan done elsewhere
    assert admin.OPERATOR_LABELS["scan_reviewed"] == "보안 검토(사람)"
    assert ("operator", "scan_reviewed", "보안 검토(사람)") in admin.EVIDENCE_ROWS


def test_evidence_table_shows_the_automatic_repository_meta():
    table = admin._evidence_table({"repo": {"archived": "아니오", "advisories": "없음", "advisories_open": 0,
                                            "meta_source": "GitHub API", "meta_date": date(2026, 12, 11)}})
    for word in ("보관 여부", "보안 공지", "고쳐지지 않은 보안 공지 수", "읽은 곳", "읽은 날", "GitHub API", "2026-12-11"):
        assert word in table, word
    assert "자동으로 읽지 못한 이유" in admin._evidence_table({"repo": {"meta_error": "x"}})


def test_hint_names_the_renamed_field(repo, skill, tools, tmp_path):
    report = scan_report([finding("HIGH", "code", "Credential Access", 7, "os.environ['API_KEY']", confidence=0.9)])
    result, _ = _evidence_after(repo, skill, tools, tmp_path, report)
    hint = " ".join(result["rules"]["missing"]["clean"])
    assert "'보안 검토(사람)'" in hint and "보안 지적 검토" not in hint


@pytest.mark.parametrize("heading", ["이런 분께", "업무 적용 분야"])
def test_prompts_read_the_fit_section_under_new_and_old_names(heading):
    body = f"## 이런 일을 해 준다\n\n- 정리\n\n## {heading}\n\n- **공정:** 불량 보고서 요약\n\n## 출처\n\n- x\n"
    assert "불량 보고서 요약" in admin._fit_text(body) and "정리" not in admin._fit_text(body)


# --- v0.6.1 Task 3 fix round 1 ---

def test_question_lines_do_not_take_the_step_chip_style():
    page = admin.render_job(reading_job(), KEY, True)
    classes = re.findall(r'<li class="question ([^"]*)"', reading_block(page))
    assert len(classes) == 5 and not any("s-" in c for c in classes)
    # the old step-chip rules (.s-ok background and its ✓) must not reach a question line
    assert re.search(r"\.q-ok\s*\{[^}]*--s-bg", admin.STYLE)


def test_agent_reading_names_the_answers_the_agent_changed():
    job = reading_job(mode="agent", criteria={**OPEN_CRITERIA, "usable": "예"})
    job["result"]["answers"] = ["질문 1 지금 쓸 수 있는 물건인가: 모름 → 예"]
    lines = re.findall(r'<li class="question (q-\w+)">(.*?)</li>', reading_block(admin.render_job(job, KEY, True)), re.S)
    assert "이번에 에이전트가 정함" in lines[0][1] and "카드에 이미" not in lines[0][1]


def test_agent_reading_does_not_speak_from_old_evidence():
    block = reading_block(admin.render_job(reading_job(mode="agent"), KEY, True))
    clean = re.findall(r'<li class="question (q-\w+)">(.*?)</li>', block, re.S)[4][1]
    assert "보관 여부" not in clean and "보안 검토" not in clean
    assert "에이전트가 확인한 것은 들어 있지 않다" in block and "2026-12-11" in block
    empty = reading_block(admin.render_job(reading_job(mode="agent", evidence={}), KEY, True))
    assert "근거 자세히" not in empty


def test_data_out_automatic_value_is_for_reference_only():
    evidence = {"repo": {"archived": "아니오", "meta_source": "GitHub API", "meta_date": date(2026, 12, 11)},
                "net": {"checked": "예", "signals": 2, "telemetry": ["posthog"], "truncated": "아니오", "tags": []}}
    form = evidence_form(evidence)
    data = field_of(form, "data_out")
    assert "읽은 결과" in data and "적지 않으면 이 값을 쓴다" not in data and "참고" in data
    assert "적지 않으면 이 값을 쓴다" in field_of(form, "archived")


def test_clean_gaps_read_iso_dates_and_name_a_missing_dependency_check():
    evidence = {"repo": {"last_commit": "2026-12-01", "archived": "아니오", "advisories": "없음", "kind": "none"},
                "scan": {"applies": "아니오"}}
    kinds = [kind for kind, _ in admin._clean_gaps(evidence)]
    assert "last_commit" not in kinds and "deps" in kinds


def test_strange_card_answers_do_not_break_the_reading():
    job = reading_job(criteria={**OPEN_CRITERIA, "fit": ["예"]}, before="")
    assert "질문 5개 중" in reading_block(admin.render_job(job, KEY, True))


# --- v0.6.1 final fix wave: one sentence source for safety, the reading and the form ---

def test_clean_gaps_skip_an_operator_value_the_rules_do_not_accept():
    evidence = {"repo": {"last_commit": "2026-12-01", "archived": "아니오", "advisories": "없음", "kind": "skills"},
                "operator": {"archived": "모름", "advisories": "?"},
                "scan": {"applies": "예", "complete": "예"}, "deps": {"applies": "아니오"}}
    assert "meta" not in [kind for kind, _ in admin._clean_gaps(evidence)]


def test_clean_gaps_use_the_safety_sentences():
    deps = {"applies": "예", "vulns": 3, "runtime_critical": 0, "unscored": 3}
    evidence = {"repo": {"last_commit": "2026-12-01", "archived": "아니오", "advisories": "없음", "kind": "none"},
                "scan": {"applies": "예"}, "deps": deps}
    gaps = dict(admin._clean_gaps(evidence))
    assert admin.safety.deps_row(deps, {})["text"] in gaps["review"]
    assert admin.safety.scan_row({"applies": "예"}, evidence["repo"], {})["text"] in gaps["review"]
    assert "위험도가 아직 매겨지지 않은 취약점 3건" in gaps["review"]
    unread = {"repo": {"meta_error": "GitHub에 접속하지 못했다"}}
    assert admin.safety.meta_unknown_text(unread["repo"]) == dict(admin._clean_gaps(unread))["meta"]
    failed = {"deps": {"applies": "확인 못함"}}
    assert admin.safety.deps_row(failed["deps"], {})["text"] == dict(admin._clean_gaps(failed))["deps"]


def test_open_data_reason_and_form_value_match_the_safety_row():
    net = {"checked": "예", "signals": 1, "hosts": ["registry.example.com"], "telemetry": [], "model_hosts": [],
           "model_sdks": [], "truncated": "아니오", "tags": []}
    evidence = {"repo": {"collected": "2026-12-11"}, "net": net}
    expected = admin.safety.net_row(net, {})
    assert expected["state"] == "read"
    assert admin._open_reason("data", evidence, []) == expected["text"]
    assert expected["text"] in admin._auto_value("data_out", evidence)
    assert "문제 없음" not in admin._auto_value("data_out", evidence)


def test_open_clean_reason_reads_as_whole_sentences():
    evidence = {"repo": {"meta_error": "GitHub에 접속하지 못했다", "kind": "none"}, "scan": {"applies": "예"}}
    reason = admin._open_reason("clean", evidence, [])
    assert ".." not in reason and reason.endswith(".")


# --- v0.6.2 Task 2: the extent of a partial scan, human review of it, step words ---

def skill_part(name="s", total=9, scanned=7, percent=77.8, status="partial", exceptions=(), **extra):
    done = {"total_components": total, "coverage_percent": percent, "status": status,
            "ledger_exceptions": [{"outcome": outcome, "path": path} for outcome, path in exceptions]}
    if scanned is not None:
        done["scanned_components"] = scanned
    return {"name": name, "issues": [], "metadata": {"skillspector_version": "2.13.8"},
            "analysis_completeness": {**done, **extra}}


def real_report(skills, top_percent=0.0, top_status="partial", multi=True):
    return {"multi_skill": multi, "skill_count": len(skills), "max_risk_score": 10, "risk_recommendation": "SAFE",
            "risk_assessment": {"score": 10, "recommendation": "SAFE"}, "issues": [],
            "metadata": {"skillspector_version": "2.13.8"},
            "analysis_completeness": {"status": top_status, "coverage_percent": top_percent, "total_files": 1,
                                      "partially_inspected_files": 1},
            "skills": skills}


def read_report(tmp_path, report, multi=True):
    path = tmp_path / "r.json"
    path.write_text(json.dumps(report), encoding="utf-8")
    return admin.read_multi_scan(path) if multi else admin.read_scan(path)


@pytest.mark.parametrize("multi", [True, False])
def test_scan_coverage_is_read_per_skill_not_from_the_top_value(tmp_path, multi):
    skill_ = skill_part(exceptions=[("partial", "SKILL.md"), ("partial", "SKILL.md"), ("uninspected", "docs/a.md"),
                                    ("complete", "ok.md")])
    got = read_report(tmp_path, real_report([skill_], multi=multi), multi)
    assert got["coverage"] == 77.78 and got["complete"] == "아니오"  # 7 of 9 components, not the top 0.0
    assert got["partial_files"] == ["s/SKILL.md", "s/docs/a.md"]  # prefixed with the skill folder


def test_partial_files_name_their_skill_and_only_incomplete_scans_keep_them(tmp_path):
    one = skill_part("graphify", exceptions=[("partial", "SKILL.md")])
    two = {**skill_part("other", exceptions=[("partial", "SKILL.md")]), "path": "tools/other"}
    got = read_report(tmp_path, real_report([one, two]))
    assert got["partial_files"] == ["graphify/SKILL.md", "tools/other/SKILL.md"]  # same file name in two skills stays two
    done = skill_part("g", total=4, scanned=4, percent=100.0, status="complete", exceptions=[("partial", "SKILL.md")])
    assert "partial_files" not in read_report(tmp_path, real_report([done]))  # a complete scan has none to read


def test_scan_coverage_of_several_skills_is_weighted_by_components(tmp_path):
    first = skill_part("a", total=10, scanned=None, percent=100.0, status="complete")
    second = skill_part("b", total=30, scanned=None, percent=50.0)
    got = read_report(tmp_path, real_report([first, second]))
    assert got["coverage"] == 62.5 and got["complete"] == "아니오"


def test_scan_coverage_falls_back_to_the_top_value(tmp_path):
    bare = {"name": "s", "issues": [], "metadata": {}}  # no per-skill value
    got = read_report(tmp_path, real_report([bare], top_percent=45.0))
    assert got["coverage"] == 45.0 and got["complete"] == "아니오" and "partial_files" not in got
    empty = skill_part(total=0, scanned=0, percent=0.0)  # no components: the value says nothing
    assert read_report(tmp_path, real_report([empty], top_percent=91.0))["coverage"] == 91.0


def test_scan_status_is_read_from_the_level_the_coverage_comes_from(tmp_path):
    done = skill_part(total=4, scanned=4, percent=100.0, status="complete")
    got = read_report(tmp_path, real_report([done], top_percent=0.0, top_status="partial"))
    assert got["coverage"] == 100.0 and got["complete"] == "예" and "partial_files" not in got
    status_only = skill_part(total=4, scanned=3, percent=75.0, status="complete")  # status complete beats 75%
    assert read_report(tmp_path, real_report([status_only]))["complete"] == "예"
    partial = skill_part(total=4, scanned=1, percent=25.0, status="partial")
    assert read_report(tmp_path, real_report([done, partial], top_status="complete", top_percent=99.0))["complete"] == "아니오"


def test_partial_files_are_unique_ordered_capped_and_merged(tmp_path):
    names = [f"f{n}.md" for n in range(14)]
    many = skill_part(exceptions=[("partial", n) for n in names[:8]] + [("skipped", "s.md"), ("failed", "x.md"),
                                                                        ("partial", "f0.md"), ("partial", "f9.md"),
                                                                        ("partial", "f10.md")])
    got = read_report(tmp_path, real_report([many]))
    assert got["partial_files"] == ["s/" + n for n in names[:8]] + ["s/s.md", "s/x.md"] and len(got["partial_files"]) == 10
    one = {**part(coverage=50.0, files=10, complete="아니오"), "partial_files": names[:6]}
    two = {**part(coverage=50.0, files=10, complete="아니오"), "partial_files": names[4:12]}
    merged = admin.merge_skill_scans([one, two])
    assert merged["partial_files"] == names[:10]
    assert admin.merge_skill_scans([one])["partial_files"] == names[:6]
    assert "partial_files" not in admin.merge_skill_scans([part(), part()])


def test_partial_scan_run_says_so_in_the_step_and_a_complete_one_says_ran(repo, skill, tools, tmp_path):
    tools(scan=scan_report([], coverage=40.5, status="partial"))
    result = check_rules(repo, skill, tmp_path)
    assert step_of(result, "SkillSpector")["result"] == "일부만 검사함"
    other = tmp_path / "again"
    other.mkdir()
    tools(scan=scan_report([], coverage=99.1, status="complete"))
    result = check_rules(repo, skill, other)
    assert step_of(result, "SkillSpector")["result"] == "실행함"


def test_step_words_on_the_job_page_never_say_passed():
    steps = [{"step": "저장소 받기", "result": "통과", "note": "n"},  # an old run
             {"step": "SkillSpector", "result": "실행함", "note": "n"},
             {"step": "보안 검사", "result": "일부만 검사함", "note": "n"},
             {"step": "의존성", "result": "건너뜀", "note": "n"}]
    page = admin.render_job(job_with(steps), KEY)
    assert "통과" not in page.replace("카드가 검증을 통과", "")
    assert "저장소 받기: 실행함" in page and "보안 검사: 일부만 검사함" in page and "의존성: 건너뜀" in page
    assert "<td>일부만 검사함</td>" in page or 'step-partial">일부만 검사함' in page
    copy = re.search(r'<pre id="result-text" hidden>(.*?)</pre>', page, re.S).group(1)
    assert "통과" not in copy and "저장소 받기: 실행함" in copy


PARTIAL_EVIDENCE = {
    "repo": {"license": "MIT", "last_commit": date.today(), "kind": "skills", "archived": "아니오", "advisories": "없음"},
    "scan": {"applies": "예", "tool": "SkillSpector 2.13.8", "recommendation": "CAUTION", "code_critical": 0,
             "code_high": 1, "coverage": 77.78, "complete": "아니오", "partial_files": ["SKILL.md", "docs/guide.md"],
             "top": ["HIGH Code Execution s/a.py:1 \u2014 p"]},
    "deps": {"applies": "아니오"}, "net": {"checked": "예", "signals": 0, "truncated": "아니오", "tags": []},
}


def test_partial_scan_todo_first_says_to_read_the_files_the_checker_did_not_see():
    todos = admin._question_todos("clean", PARTIAL_EVIDENCE, GH, "/?k=x#promote")
    first = todos[0]
    assert "검사기가 다 보지 못한 파일" in first and "SKILL.md" in first and "docs/guide.md" in first
    assert "보안 검토(사람)" in first and "예" in first
    assert first.index("보안 검토(사람)") < first.index("다른 곳에서 한 보안 검사")  # the other route comes second
    assert sum("검사기가 다 보지 못한 파일" in t for t in todos) == 1


def test_evidence_table_labels_and_form_names_come_from_the_one_plain_name_table():
    from ax_radar import safety
    for part, field, label in admin.EVIDENCE_ROWS:
        assert label == safety.plain(f"{part}.{field}") != f"{part}.{field}", (part, field)
    assert not hasattr(admin, "FIELD_PLAIN")
    for key in ("card.trial.verified", "net.checked", "net.signals", "net.tags", "net.truncated"):
        assert safety.plain(key) != key
    assert safety.plain("net.tags") == "분석기가 찾은 표시"
    assert safety.plain("operator.scan_tool") == "다른 곳에서 한 보안 검사"


def test_no_leftover_old_names_in_what_the_pages_and_the_rules_say():
    rules_text = (ROOT / "rules" / "promote.yaml").read_text(encoding="utf-8")
    assert "점수 없는 취약점" not in rules_text
    from ax_radar import safety
    sample = {"repo": {"kind": "skills", "last_commit": date.today()}, "scan": {"applies": "예", "complete": "아니오",
              "tool": "SkillSpector 1"}, "deps": {"applies": "예", "unscored": 2, "runtime_critical": 0},
              "net": {"checked": "예", "signals": 1, "tags": ["t"]}}
    text = json.dumps(safety.summarize(sample, GH), ensure_ascii=False)
    for old in ("스킬 검사", "기능 태그", "위험도를 모르는"):
        assert old not in text, old


def partial_hints(evidence):
    rules = load_rules(ROOT / "rules" / "promote.yaml")
    card = {"url": GH, "criteria": {}, "trial": {}}
    outcome = admin.evaluate(rules, evidence, card)
    return admin._hints(rules, outcome, evidence, card)["clean"]


def test_partial_scan_hint_sends_the_reader_to_the_unseen_files_first_and_never_says_findings_do_not_count():
    hint = partial_hints(PARTIAL_EVIDENCE)[0]
    assert "판정에 쓰지 않는다" not in hint and "범위 77.78%" in hint
    assert "SKILL.md" in hint and "docs/guide.md" in hint
    assert hint.index("보안 검토(사람)") < hint.index("다른 곳에서 한 보안 검사")  # the human review comes first
    for line in admin._hint_lines(hint):
        assert "판정에 쓰지 않는다" not in line


def test_hint_rendering_escapes_what_the_scan_and_the_net_check_found():
    evidence = {**PARTIAL_EVIDENCE, "scan": {**PARTIAL_EVIDENCE["scan"], "partial_files": ["x/<script>1</script>.md"],
                                             "top": ["HIGH Code Execution <script>2</script>.py:1 \u2014 p"]},
                "net": {"checked": "예", "signals": 2, "truncated": "아니오", "tags": ["<script>3</script>"],
                        "hosts": ["<script>4</script>.example"]}}
    hints = partial_hints(evidence) + admin._hints(
        load_rules(ROOT / "rules" / "promote.yaml"),
        admin.evaluate(load_rules(ROOT / "rules" / "promote.yaml"), evidence, {"url": GH, "criteria": {}, "trial": {}}),
        evidence, {"url": GH, "criteria": {}, "trial": {}}).get("data", [])
    rendered = "".join(admin._hint_item(h) for h in hints)
    assert "<script" not in rendered and "&lt;script&gt;" in rendered


def test_partial_scan_gap_names_the_files():
    gaps = dict(admin._clean_gaps(PARTIAL_EVIDENCE))
    assert "SKILL.md" in gaps["scan"] and "검사기가 다 보지 못한 파일" in gaps["scan"]
    complete = {**PARTIAL_EVIDENCE, "scan": {**PARTIAL_EVIDENCE["scan"], "complete": "예", "code_high": 0}}
    assert "scan" not in dict(admin._clean_gaps(complete))


def test_review_field_guide_leads_with_the_unseen_files_when_the_scan_is_partial():
    guide = admin._field_guide("scan_reviewed", GH, PARTIAL_EVIDENCE)
    assert "검사기가 다 보지 못한 파일" in guide and "docs/guide.md" in guide
    assert guide.index("검사기가 다 보지 못한 파일") < guide.index("어디서 보나")
    complete = {**PARTIAL_EVIDENCE, "scan": {**PARTIAL_EVIDENCE["scan"], "complete": "예"}}
    assert "검사기가 다 보지 못한 파일" not in admin._field_guide("scan_reviewed", GH, complete)


# --- v0.6.2 Task 3: the text shape of the operator page ---

SCAN_HINT = ("보안 검사 지적 2건을 사람이 읽고 근거 폼의 '보안 검토(사람)'에 적는다(scan.top): HIGH analysis-evasion "
             "graphify/SKILL.md:642 \u2014 Incomplete referenced artifact analysis; HIGH Tool Misuse a/b.py:3 \u2014 Run. "
             "정적 검사의 오탐일 수 있어 자동 규칙이 아니오로 정하지 않는다. 문제없다고 보면 예로 적는다.")
RULE_HINT_A = "clean-operator-scan-critical(아니오): 없는 근거 operator.scan_code_critical - 다른 곳에서 한 보안 검사 결과가 있으면 적는다"
RULE_HINT_B = ("clean-ok-scanned(예): 없는 근거 scan.complete, deps.applies; 맞지 않은 근거 scan.code_high - "
               "끝까지 한 보안 검사 결과가 모두 필요하다")
DATA_HINT = ("코드에서 밖으로 나가는 신호를 찾아 자동 규칙이 정하지 않는다: 외부 주소 a.example.com, b.example.com; "
             "분석기가 찾은 표시 AI.Library.GenerativeAI, CloudServices.Code.CI.TravisCI. 사내 자료가 실제로 나가는지 보고 적는다.")
CHECKED = [{"id": "clean-ok-scanned", "question": "clean", "answer": "예", "matched": False,
            "failed": ["scan.complete", "deps.applies"]},
           {"id": "data-ok", "question": "data", "answer": "예", "matched": True, "failed": []}]


def report_job(missing=None, checked=None, steps=None, **kwargs):
    job = reading_job(missing=missing, **kwargs)
    job["result"]["rules"]["checked"] = CHECKED if checked is None else checked
    job["result"]["steps"] = steps or []
    return job


def folds(page):
    """summary text -> inner html, for every <details class="fold ..."> of the page (nesting is followed)."""
    found, tokens = {}, list(re.finditer(r"<details\b[^>]*>|</details>", page))
    for i, token in enumerate(tokens):
        head = re.match(r'<details class="fold[^"]*"[^>]*>', token.group(0))
        if not head:
            continue
        depth = 0
        for end in tokens[i:]:
            depth += 1 if end.group(0).startswith("<details") else -1
            if depth == 0:
                inner = page[token.end():end.start()]
                summary = re.match(r"<summary>(.*?)</summary>", inner, re.S)
                found[re.sub(r"<[^>]+>", "", summary.group(1))] = inner[summary.end():]
                break
    return found


def fold_named(page, name):
    found = [body for title, body in folds(page).items() if name in title]
    assert found, f"{name} 접기가 없다: {list(folds(page))}"
    return found[0]


def test_missing_evidence_is_one_list_item_per_rule_and_per_finding_inside_a_fold():
    page = admin.render_job(report_job({"clean": [SCAN_HINT, RULE_HINT_A, RULE_HINT_B], "data": [DATA_HINT]}), KEY, True)
    assert ".;" not in page and "; clean-" not in page and "; HIGH" not in page
    assert re.search(r'<details class="fold[^"]*"><summary>부족한 근거와 얻는 방법', page)  # closed by default
    assert not re.search(r'<details class="fold[^"]*" open><summary>부족한 근거', page)
    block = fold_named(page, "부족한 근거와 얻는 방법")
    assert re.findall(r"<h5>(.*?)</h5>", block) == ["질문 3 자료 반출", "질문 5 결격 사유"]
    items = re.findall(r"<li>(.*?)</li>", block, re.S)
    assert sum("clean-operator-scan-critical" in i for i in items) == 1
    assert sum("clean-ok-scanned" in i for i in items) == 1
    assert sum("Incomplete referenced artifact analysis" in i for i in items) == 1  # one finding, one item
    assert sum("Tool Misuse" in i for i in items) == 1
    assert "보안 검사를 끝까지 했나" in block and "scan.complete" not in block.replace("<code>", "")  # plain names first
    assert "(scan.top)" not in block and "다른 곳에서 한 보안 검사 결과가 있으면 적는다" in block
    assert "분석기가 찾은 표시 2개" in block and "AI.Library.GenerativeAI" not in block  # tags are counted, not listed


def test_no_missing_fold_when_nothing_is_missing():
    assert "부족한 근거와 얻는 방법" not in admin.render_job(report_job({}), KEY, True)


def test_rule_table_is_folded_with_a_count_and_plain_question_and_condition_names():
    page = admin.render_job(report_job({"clean": [RULE_HINT_B]}), KEY, True)
    titles = [t for t in folds(page) if "규칙 자세히" in t]
    assert titles and "맞은 규칙 1개 / 본 규칙 2개" in titles[0]
    body = fold_named(page, "규칙 자세히")
    assert "<table" in body and "결격 사유" in body and "자료 반출" in body
    assert ">clean<" not in body and "scan.complete" not in body
    assert "보안 검사를 끝까지 했나" in body and "의존성 검사 대상인가" in body
    assert 'data-label="질문"' in body and 'class="rule-id"' in body  # narrow screens: "이름: 값" rows


@pytest.mark.parametrize("name", ["단계별 결과", "근거 수집 항목", "근거", "개발자용 실행 기록"])
def test_everything_below_the_reading_is_folded(name):
    steps = [{"step": "저장소 받기", "result": "실행함", "note": "n", "commands": [command()]}]
    page = admin.render_job(report_job({"clean": [RULE_HINT_B]}, steps=steps), KEY, True)
    assert any(t == name or t.startswith(name) for t in folds(page)), list(folds(page))
    assert "단계별 명령과 출력" not in page
    assert re.search(r'<details class="fold[^"]*"><summary>' + name, page)  # closed


def test_command_output_sits_inside_the_developer_record_fold():
    steps = [{"step": "저장소 받기", "result": "실행함", "note": "n", "commands": [command()]}]
    page = admin.render_job(report_job(steps=steps), KEY, True)
    body = fold_named(page, "개발자용 실행 기록")
    assert 'class="step-detail"' in body and 'role="log"' in body


def test_a_list_of_nine_shows_eight_and_an_other_one_fold_but_eight_has_no_fold():
    nine = [f"t{n}" for n in range(9)]
    table = admin._evidence_table({"net": {"tags": nine}})
    assert all(f"<li>t{n}</li>" in table for n in range(9))
    assert table.count("<li>") == 9 and "외 1개" in table
    assert re.search(r"<details[^>]*><summary>외 1개</summary>.*<li>t8</li>", table, re.S)
    assert "<li>t7</li>" in table.split("외 1개")[0]
    eight = admin._evidence_table({"net": {"tags": nine[:8]}})
    assert "외 " not in eight and "<details" not in eight


def test_evidence_values_that_are_identifiers_get_a_plain_name_first():
    table = admin._evidence_table({"repo": {"kind": "none"}, "scan": {"recommendation": "DO_NOT_INSTALL"},
                                   "deps": {"unscored": 3}})
    assert "스킬 폴더가 없는 저장소(none)" in table and "설치하지 말 것(DO_NOT_INSTALL)" in table
    assert "위험도가 아직 매겨지지 않은" in table and "점수 없" not in table


def test_the_outcome_band_says_one_thing_in_plain_words():
    page = admin.render_job(report_job(), KEY, True)
    band = re.search(r'<p class="outcome[^"]*">(.*?)</p>', page, re.S).group(1)
    assert "작업이 끝났다. 판정은 그대로 연구다." in band and "작업 끝" not in band and "성공" not in band
    moved = admin.render_job(report_job(after="시범"), KEY, False)
    assert "판정이 연구에서 시범으로 바뀌었다." in re.search(r'<p class="outcome[^"]*">(.*?)</p>', moved, re.S).group(1)
    failed = admin.render_job(report_job(ok=False), KEY)
    assert "작업이 실패했다" in re.search(r'<p class="outcome[^"]*">(.*?)</p>', failed, re.S).group(1)


def home_page(criteria, evidence=None, verdict="연구", judged_by="AI"):
    entry = {"name": "Skill Tool", "verdict": verdict, "judged_by": judged_by, "week": "2026-W50", "what": "w", "reason": "r",
             "criteria": criteria, "url": "https://github.com/o/r"}
    cards = [{"week": "2026-W50", "file": "skill.md", "title": "Skill Tool", "one_liner": "o", "url": "https://github.com/o/r",
              "body": ""}]
    return admin.render_admin([entry], cards, KEY, [], "", None, {("2026-W50", "skill.md"): evidence or {}})


def test_home_row_title_breaks_after_a_slash_and_escapes_the_name():
    entry = {"name": "mattpocock/skills <b>", "verdict": "연구", "judged_by": "AI", "week": "2026-W50", "what": "w",
             "reason": "r", "criteria": {}, "url": "https://github.com/o/r"}
    page = admin.render_admin([entry], [], KEY, [], "", None, {})
    assert '<span class="row-title">mattpocock/<wbr>skills &lt;b&gt;</span>' in page


ALL_YES = {"usable": "예", "fit": "예", "data": "예", "source": "예", "clean": "예", "proof": "모름"}


def test_a_research_row_names_the_questions_that_are_not_yes():
    page = home_page({**ALL_YES, "clean": "모름"})
    assert re.search(r'<span class="row-left">남은 질문: 결격 사유</span>', page)
    page = home_page({**ALL_YES, "data": "모름", "source": "아니오", "clean": "모름"})
    assert "남은 질문: 자료 반출, 출처와 이용 조건, 결격 사유" in page
    assert "남은 질문:" not in home_page(ALL_YES, verdict="시범")


def test_an_expanded_research_row_opens_with_the_three_line_way_to_a_trial():
    page = home_page({**ALL_YES, "clean": "모름"})
    body = page.split('<div class="item-body">')[1]
    assert body.index("시범으로 올리는 법") < body.index("카드 요약")
    guide = re.search(r'<div class="wide howto">(.*?)</div>', body, re.S).group(1)
    assert guide.count("<li>") == 3 and "'저장하고 규칙으로 확인'" in html.unescape(guide) and "자동으로 시범" in guide
    assert "시범으로 올리는 법" not in home_page(ALL_YES, verdict="시범")


def test_the_skill_badge_does_not_shrink_and_the_title_does():
    css = admin.STYLE
    assert re.search(r"\.skill-badge \{[^}]*flex-shrink: 0[^}]*white-space: nowrap", css, re.S)
    assert re.search(r"\.row-title \{[^}]*text-overflow: ellipsis", css, re.S)
    page = badge_page({"repo": {"kind": "skills", "skills": 3}})
    assert '<span class="row-title">Skill Tool</span><span class="skill-badge">' in page


def test_menu_and_lead_say_it_in_plain_words():
    page = home_page({**ALL_YES, "clean": "모름"})
    nav = page.split("<nav", 1)[1].split("</nav>", 1)[0]
    assert "참고·보류" in nav and "그 밖" not in nav
    leads = " ".join(re.findall(r'<p class="lead">(.*?)</p>', page, re.S))
    assert "promote.yaml" not in leads and "admin-runs" not in leads.replace("(admin-runs 폴더)", "")
    assert "이 컴퓨터에서만 열린다(주소 127.0.0.1)" in nav


def test_the_jobs_list_says_what_the_job_did_in_plain_words():
    job = {**report_job(), "started": 0, "status": "done", "before": "연구"}
    entry = {"name": "Skill Tool", "verdict": "연구", "judged_by": "AI", "week": "2026-W50", "what": "w", "reason": "r",
             "criteria": ALL_YES, "url": "u"}
    page = admin.render_admin([entry], [], KEY, [job])
    jobs = page.split('<section id="jobs"')[1]
    assert "끝남(판정 변화 없음)" in jobs and "성공" not in jobs and "화면을 닫으면" in jobs
    assert "(admin-runs" in jobs


def test_next_step_reads_as_a_sentence_with_a_list_of_conditions():
    page = home_page({**ALL_YES, "clean": "모름"})
    assert "지금 모름, 예로" not in page
    block = re.search(r'<ol class="todo">(.*?)</ol>', page, re.S).group(1)
    assert "질문 5" in block and "'예'가 되려면" in block
    assert "<ul>" in block and "<li>보관 처리되지 않음</li>" in block


def test_todo_lines_split_where_to_look_from_where_to_write():
    todos = admin._question_todos("usable", {}, GH, "/?k=x#promote")
    assert "어디서 보나" in todos[0] and "어디에 적나" not in todos[0]
    assert "어디에 적나: 카드 머리말(trial 블록)" in todos[1] and "어디서 보나: 카드 머리말" not in todos[1]
    fit = admin._question_todos("fit", {}, GH, "/?k=x#promote")
    assert "직군 업무 설명(CONTEXT.md)" in fit[0] and "어디서 보나: 카드의 '이런 분께' 절" in html.unescape(fit[0])
    assert "어디에 적나: 카드 머리말(criteria)" in fit[1]
    data = admin._question_todos("data", {}, GH, "/?k=x#promote")
    assert "어디에 적나" in data[1] and "어디서 보나: <a" not in data[1].split("어디에 적나")[0].split("</span>")[-1]
    clean = admin._question_todos("clean", SOME_EVIDENCE, GH, "/?k=x#promote")
    assert not any("어디서 보나: <a href=\"/?k=x#promote\">근거 폼" in t for t in clean)
    assert not any("scan.top" in t or "deps.top" in t for t in clean)


def test_field_guide_shows_what_to_write_and_folds_where_and_what_to_look_at():
    form = evidence_form({})
    for name in ("archived", "advisories", "data_out", "source_link", "scan_reviewed"):
        field = field_of(form, name)
        assert "무엇을 적나" in field.split("<details")[0], name
        fold = re.search(r'<details class="fold[^"]*"><summary>자세한 확인 방법</summary>(.*?)</details>', field, re.S)
        assert fold and "어디서 보나" in fold.group(1) and "무엇을 보나" in fold.group(1), name
        assert "어디서 보나" not in field.split("<details")[0] and "무엇을 보나" not in field.split("<details")[0]


def test_data_out_reading_is_split_and_the_analyser_tags_are_folded():
    evidence = {"repo": {"collected": date(2026, 12, 11)},
                "net": {"checked": "예", "signals": 2, "hosts": ["a.example.com"], "truncated": "아니오",
                        "tags": ["AI.Library.GenerativeAI", "CloudServices.Code.CI.TravisCI"]}}
    data = field_of(evidence_form(evidence), "data_out")
    assert "읽은 결과" in data and "규칙에서의 쓰임" in data and "참고용이다" in data.split("규칙에서의 쓰임")[1]
    outside = re.sub(r"<details.*?</details>", "", data, flags=re.S)
    assert "AI.Library.GenerativeAI" not in outside
    fold = re.search(r"<details[^>]*><summary>분석기가 찾은 표시 2개 보기</summary>(.*?)</details>", data, re.S)
    assert fold and "AI.Library.GenerativeAI" in fold.group(1) and "CloudServices.Code.CI.TravisCI" in fold.group(1)


def test_the_stylesheet_keeps_wide_values_inside_their_cells():
    css = admin.STYLE
    assert re.search(r"\.wizard > \*[^{]*\{[^}]*min-width: 0", css) and re.search(r"\.evidence-grid > \*[^{]*\{[^}]*min-width: 0", css)
    assert re.search(r"\.evidence-table td:last-child[^{]*\{[^}]*min-width: 0[^}]*overflow-wrap: anywhere", css, re.S) or \
        re.search(r"\.evidence-table td:last-child[^{]*\{[^}]*overflow-wrap: anywhere[^}]*min-width: 0", css, re.S)
    assert "attr(data-label)" in css  # tables turn into "name: value" lines on a narrow screen
    assert re.search(r"\.rule-id \{[^}]*white-space: nowrap", css)
    for selector in (".note", ".todo", ".facts", "td"):  # one size for the helper text
        assert re.search(re.escape(selector) + r"[^{}]*\{[^}]*font-size: var\(--text-aux\)", css), selector


def test_scan_extent_survives_odd_report_values_and_falls_back_to_the_top(tmp_path):
    odd = skill_part(total=9, scanned=7)
    odd["analysis_completeness"]["ledger_exceptions"] = 5  # not a list
    got = read_report(tmp_path, real_report([odd]))
    assert got["coverage"] == 77.78 and "partial_files" not in got
    for bad in (skill_part(total=9, scanned=-5, percent=-55.0), skill_part(total=-3, scanned=1, percent=10.0)):
        got = read_report(tmp_path, real_report([bad], top_percent=33.0))
        assert got["coverage"] == 33.0  # a negative count says nothing: the top value is used
    over = skill_part(total=4, scanned=9, percent=50.0)  # scanned beyond total: the skill's own percent is used
    assert read_report(tmp_path, real_report([over]))["coverage"] == 50.0
    good, nodata = skill_part(total=4, scanned=4, percent=100.0, status="complete"), {"name": "b", "analysis_completeness": {}}
    got = read_report(tmp_path, real_report([good, nodata], top_percent=10.0, top_status="partial"))
    assert got["coverage"] == 10.0 and got["complete"] == "아니오"
