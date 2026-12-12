import pytest

from ax_radar.cli import main
from ax_radar.egress import check_egress, git_sections, is_public, remote_host

CONFIG = """\
[core]
\tbare = false
# comment
; other comment

[remote "origin"]
\turl = https://github.com/o/r.git
\tfetch = +refs/heads/*:refs/remotes/origin/*
\tpushurl = DISABLED
[url "git@github.com:"]
\tpushInsteadOf = https://internal.example/
"""

SEALED = "[remote \"origin\"]\n\turl = https://github.com/o/r.git\n\tpushurl = DISABLED\n"
OPEN = "[remote \"origin\"]\n\turl = https://github.com/o/r.git\n"


@pytest.mark.parametrize("url,host", [
    ("https://github.com/o/r.git", "github.com"),
    ("https://user@GitHub.com:443/o/r", "github.com"),
    ("git@github.com:o/r.git", "github.com"),
    ("ssh://git@gitlab.com:22/o/r.git", "gitlab.com"),
    ("DISABLED", ""), ("", ""), ("../other", ""), ("/srv/git/r.git", ""),
    ("C:/repos/r", ""), ("file:///srv/r.git", ""),
    ("https://github.com./o/r", "github.com"),
    ("a@b@github.com:o/r", "github.com"),
])
def test_remote_host(url, host):
    assert remote_host(url) == host


@pytest.mark.parametrize("host,expected", [
    ("github.com", True), ("api.github.com", True), ("x.gitlab.com", True),
    ("git.corp.example", False), ("notgithub.com", False), ("", False),
])
def test_is_public(host, expected):
    assert is_public(host) is expected


def test_git_sections():
    assert git_sections(CONFIG) == [
        ("core", "", {"bare": ["false"]}),
        ("remote", "origin", {"url": ["https://github.com/o/r.git"],
                              "fetch": ["+refs/heads/*:refs/remotes/origin/*"], "pushurl": ["DISABLED"]}),
        ("url", "git@github.com:", {"pushinsteadof": ["https://internal.example/"]}),
    ]


def test_sealed_lines_exact():
    assert check_egress({}, SEALED, True) == [
        (False, "[막힘] 공개 자료 읽기 허용 변수: AX_RADAR_ALLOW_NETWORK 꺼짐"),
        (False, "[막힘] 토큰 변수: 없음"),
        (False, "[막힘] 원격 저장소 푸시: 공개 호스트로 가는 푸시 주소 없음"),
    ]


def test_url_public_without_pushurl_is_open():
    lines = check_egress({}, OPEN, True)
    assert (True, "[열림] 원격 저장소 푸시: origin → github.com") in lines


def test_internal_pushurl_is_blocked():
    config = OPEN + "\tpushurl = https://git.corp.example/r.git\n"
    assert not any(opened for opened, _ in check_egress({}, config, True))


def test_only_open_remote_reported():
    config = SEALED + '[remote "backup"]\n\turl = git@bitbucket.org:o/r\n'
    lines = check_egress({}, config, True)
    assert [line for opened, line in lines if opened] == ["[열림] 원격 저장소 푸시: backup → bitbucket.org"]


def test_remote_without_urls_ignored():
    assert not any(o for o, _ in check_egress({}, '[remote "x"]\n\tfetch = a\n', True))


def test_rewrite_rule_is_open():
    config = '[url "git@github.com:"]\n\tpushInsteadOf = https://internal.example/\n'
    lines = check_egress({}, config, True)
    assert (True, "[열림] 주소 바꿔 쓰기 규칙: github.com") in lines


def test_no_git_and_unreadable_config():
    assert (False, "[막힘] 원격 저장소 푸시: git 저장소가 아님") in check_egress({}, None, False)
    assert (True, "[열림] 원격 저장소 푸시: .git/config를 읽을 수 없어 확인하지 못함") in check_egress({}, None, True)


def test_token_reported_without_value():
    lines = check_egress({"GITHUB_TOKEN": "x", "GH_TOKEN": ""}, None, False)
    assert [line for _, line in lines if "토큰" in line] == ["[열림] 토큰 변수: GITHUB_TOKEN 있음"]
    assert lines[1] == (True, "[열림] 토큰 변수: GITHUB_TOKEN 있음")


def test_network_switch_allows_public_reads_and_is_not_a_leak():
    lines = check_egress({"AX_RADAR_ALLOW_NETWORK": "1"}, None, False)
    assert lines[0] == (False, "[허용] 공개 자료 읽기 허용 변수: AX_RADAR_ALLOW_NETWORK=1 (공개 자료만 읽는다)")


def test_command_network_switch_does_not_open_a_path(tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("AX_RADAR_ALLOW_NETWORK", "1")
    for name in ("GITHUB_TOKEN", "GH_TOKEN"):
        monkeypatch.delenv(name, raising=False)
    write_config(tmp_path, SEALED)
    code, lines = run(tmp_path, capsys)
    assert code == 0
    assert lines[-1] == "외부 전송 경로: 모두 막힘"


@pytest.fixture
def clean_env(monkeypatch):
    for name in ("AX_RADAR_ALLOW_NETWORK", "GITHUB_TOKEN", "GH_TOKEN"):
        monkeypatch.delenv(name, raising=False)


def run(tmp_path, capsys):
    code = main(["--root", str(tmp_path), "egress-check"])
    captured = capsys.readouterr()
    assert captured.err == ""
    return code, captured.out.splitlines()


def write_config(tmp_path, text):
    (tmp_path / ".git").mkdir()
    (tmp_path / ".git" / "config").write_text(text, encoding="utf-8")


def test_command_sealed(tmp_path, capsys, clean_env):
    write_config(tmp_path, SEALED)
    code, lines = run(tmp_path, capsys)
    assert code == 0
    assert lines[-2].startswith("확인하지 않은 것: 전역 git 설정")
    assert lines[-1] == "외부 전송 경로: 모두 막힘"


def test_command_open_remote(tmp_path, capsys, clean_env):
    write_config(tmp_path, OPEN)
    code, lines = run(tmp_path, capsys)
    assert code == 1
    assert lines[-1] == "외부 전송 경로: 열림 1개"


def test_command_git_is_file(tmp_path, capsys, clean_env):
    (tmp_path / ".git").write_text("gitdir: elsewhere\n", encoding="utf-8")
    code, lines = run(tmp_path, capsys)
    assert code == 1
    assert any("확인하지 못함" in line for line in lines)


def test_command_no_git(tmp_path, capsys, clean_env):
    if any((parent / ".git").exists() for parent in [tmp_path, *tmp_path.resolve().parents]):
        pytest.skip("temp folder is inside a git repository, so this is not a no-repository case")
    code, lines = run(tmp_path, capsys)
    assert code == 0
    assert lines[-1] == "외부 전송 경로: 모두 막힘"


def make_sub(tmp_path):
    sub = tmp_path / "sub" / "deeper"
    sub.mkdir(parents=True)
    return sub


def test_command_from_subfolder_open(tmp_path, capsys, clean_env):
    write_config(tmp_path, OPEN)
    code, lines = run(make_sub(tmp_path), capsys)
    assert code == 1
    assert "[열림] 원격 저장소 푸시: origin → github.com" in lines
    assert lines[-1] == "외부 전송 경로: 열림 1개"


def test_command_from_subfolder_sealed(tmp_path, capsys, clean_env):
    write_config(tmp_path, SEALED)
    code, lines = run(make_sub(tmp_path), capsys)
    assert code == 0
    assert "[막힘] 원격 저장소 푸시: 공개 호스트로 가는 푸시 주소 없음" in lines


def test_command_from_subfolder_git_is_file(tmp_path, capsys, clean_env):
    (tmp_path / ".git").write_text("gitdir: elsewhere\n", encoding="utf-8")
    code, lines = run(make_sub(tmp_path), capsys)
    assert code == 1
    assert any("확인하지 못함" in line for line in lines)


PUBLIC = "https://github.com/o/r.git"
INTERNAL = "https://git.corp.example/r.git"


def opened_lines(config):
    return [line for opened, line in check_egress({}, config, True) if opened]


def test_multi_valued_keys_kept_in_order():
    sections = git_sections('[remote "o"]\n\tpushurl = a\n\tpushurl = b\n')
    assert sections == [("remote", "o", {"pushurl": ["a", "b"]})]


@pytest.mark.parametrize("first,last", [(PUBLIC, INTERNAL), (INTERNAL, PUBLIC)])
def test_any_pushurl_public_is_open(first, last):
    config = f'[remote "origin"]\n\turl = {INTERNAL}\n\tpushurl = {first}\n\tpushurl = {last}\n'
    assert opened_lines(config) == ["[열림] 원격 저장소 푸시: origin → github.com"]


@pytest.mark.parametrize("first,last", [(PUBLIC, INTERNAL), (INTERNAL, PUBLIC)])
def test_any_url_public_is_open_without_pushurl(first, last):
    config = f'[remote "origin"]\n\turl = {first}\n\turl = {last}\n'
    assert opened_lines(config) == ["[열림] 원격 저장소 푸시: origin → github.com"]


def test_one_line_per_distinct_host_in_file_order():
    config = ('[remote "b"]\n\turl = git@gitlab.com:o/r\n\turl = https://github.com/o/r\n\turl = https://github.com/x/y\n'
              '[remote "a"]\n\turl = git@bitbucket.org:o/r\n')
    assert opened_lines(config) == [
        "[열림] 원격 저장소 푸시: a → bitbucket.org",
        "[열림] 원격 저장소 푸시: b → gitlab.com",
        "[열림] 원격 저장소 푸시: b → github.com",
    ]


def test_dotted_section_form():
    assert git_sections("[remote.origin]\n\turl = x\n[url.git@github.com:]\n\tinsteadOf = y\n") == [
        ("remote", "origin", {"url": ["x"]}), ("url", "git@github.com:", {"insteadof": ["y"]})]
    assert opened_lines("[remote.origin]\n\turl = " + PUBLIC + "\n") == ["[열림] 원격 저장소 푸시: origin → github.com"]
    assert opened_lines("[url.git@github.com:]\n\tpushInsteadOf = z\n") == ["[열림] 주소 바꿔 쓰기 규칙: github.com"]


def test_quoted_value_is_unquoted():
    assert opened_lines(f'[remote "origin"]\n\turl = "{PUBLIC}"\n') == ["[열림] 원격 저장소 푸시: origin → github.com"]


def test_crlf_config_parses_like_lf():
    lf = f'[remote "origin"]\n\turl = {PUBLIC}\n'
    assert git_sections(lf.replace("\n", "\r\n")) == git_sections(lf)


def test_command_bom_config(tmp_path, capsys, clean_env):
    (tmp_path / ".git").mkdir()
    (tmp_path / ".git" / "config").write_bytes(b"\xef\xbb\xbf" + OPEN.encode())
    code, lines = run(tmp_path, capsys)
    assert code == 1
    assert "[열림] 원격 저장소 푸시: origin → github.com" in lines


def test_command_non_utf8_config(tmp_path, capsys, clean_env):
    (tmp_path / ".git").mkdir()
    (tmp_path / ".git" / "config").write_bytes(b"[core]\n\tname = \xff\xfe\n")
    code, lines = run(tmp_path, capsys)
    assert code == 1
    assert any("확인하지 못함" in line for line in lines)


INCLUDE_LINE = "[열림] 설정 포함 규칙: 포함된 파일을 확인하지 못함"


@pytest.mark.parametrize("header", ["[include]", '[includeIf "gitdir:~/work/"]', '[INCLUDEIF "gitdir:x"]'])
def test_command_include_rule_is_open(tmp_path, capsys, clean_env, header):
    write_config(tmp_path, SEALED + header + "\n\tpath = ../other.cfg\n")
    code, lines = run(tmp_path, capsys)
    assert code == 1
    assert INCLUDE_LINE in lines
    assert "[막힘] 원격 저장소 푸시: 공개 호스트로 가는 푸시 주소 없음" not in lines
    assert lines[-1] == "외부 전송 경로: 열림 1개"


def test_include_rule_reported_once():
    config = SEALED + "[include]\n\tpath = a\n[includeIf \"gitdir:x\"]\n\tpath = b\n"
    assert opened_lines(config).count(INCLUDE_LINE) == 1


def test_include_section_without_path_is_ignored():
    config = SEALED + "[include]\n\tother = a\n"
    assert opened_lines(config) == []
