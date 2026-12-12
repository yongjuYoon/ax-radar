"""Clone setup script: runs in throwaway git repos, never touches the real one."""
import importlib.util
import json
import os
import shutil
import subprocess
import sys

import pytest

from ax_radar import egress
from helpers import ROOT, imports_of

_spec = importlib.util.spec_from_file_location("clone_setup", ROOT / "tools" / "clone_setup.py")
clone_setup = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(clone_setup)


@pytest.fixture
def empty_config(tmp_path_factory):
    path = tmp_path_factory.mktemp("gitcfg") / "empty"
    path.write_text("", encoding="utf-8")
    return str(path)


@pytest.fixture(autouse=True)
def isolated_git(monkeypatch, empty_config):
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", empty_config)
    monkeypatch.setenv("GIT_CONFIG_SYSTEM", empty_config)


def git(where, *args):
    done = subprocess.run(["git", "-C", str(where), *args], capture_output=True, text=True, encoding="utf-8")
    return done.stdout.strip()


def install_script(where):
    (where / "tools").mkdir(parents=True, exist_ok=True)
    shutil.copy(ROOT / "tools" / "clone_setup.py", where / "tools" / "clone_setup.py")


def run(where, *args):
    done = subprocess.run([sys.executable, "tools/clone_setup.py", *args], cwd=where,
                          capture_output=True, text=True, encoding="utf-8", env=os.environ.copy())
    assert done.returncode == 0, done.stderr
    return done.stdout


@pytest.fixture
def repo(tmp_path):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    install_script(tmp_path)
    return tmp_path


def pushes(where, name="origin"):
    return git(where, "remote", "get-url", "--push", "--all", name).splitlines()


def test_host_rules_match_package():
    assert clone_setup.PUBLIC_GIT_HOSTS == egress.PUBLIC_GIT_HOSTS
    for url in ["https://github.com/a/b.git", "git@github.com:a/b.git", "ssh://git@gitlab.com/a/b", "https://git.corp.example/a/b",
                "C:/repos/x", "DISABLED", "https://api.github.com./x", "git@bitbucket.org:a/b.git", "a@b@github.com:o/r", ""]:
        assert clone_setup.remote_host(url) == egress.remote_host(url)
        assert clone_setup.is_public(clone_setup.remote_host(url)) == egress.is_public(egress.remote_host(url))


def test_remote_host_takes_the_text_after_the_last_at_sign():
    assert clone_setup.remote_host("a@b@github.com:o/r") == "github.com"
    assert clone_setup.is_public(clone_setup.remote_host("a@b@github.com:o/r"))


def test_default_zone_seals_public_remote_and_sets_hooks(repo):
    git(repo, "remote", "add", "origin", "https://github.com/a/b.git")
    out = run(repo)
    assert git(repo, "config", "core.hooksPath") == ".githooks"
    assert git(repo, "remote", "get-url", "--push", "--all", "origin") == "DISABLED"
    assert git(repo, "remote", "get-url", "origin") == "https://github.com/a/b.git"
    assert "푸시 막음: origin → github.com (공개 구역이면 python3 tools/clone_setup.py --zone public, Windows는 python tools/clone_setup.py --zone public)" in out
    assert "개발 절차: docs/process/DEVELOPMENT.md" in out and "도구 기록: docs/tool-log/README.md" in out


def test_internal_remote_is_left_alone(repo):
    git(repo, "remote", "add", "origin", "https://git.corp.example/a/b")
    out = run(repo)
    assert pushes(repo) == ["https://git.corp.example/a/b"]
    assert "푸시 막음" not in out


def test_multiple_push_urls_become_one_disabled(repo):
    git(repo, "remote", "add", "origin", "https://git.corp.example/a/b")
    git(repo, "config", "--add", "remote.origin.pushurl", "https://git.corp.example/a/b")
    git(repo, "config", "--add", "remote.origin.pushurl", "https://github.com/a/b.git")
    run(repo)
    assert pushes(repo) == ["DISABLED"]


def test_instead_of_rule_is_seen(repo):
    git(repo, "remote", "add", "origin", "corp:a/b")
    git(repo, "config", "url.https://github.com/.insteadOf", "corp:")
    out = run(repo)
    assert pushes(repo) == ["DISABLED"]
    assert "푸시 막음: origin → github.com" in out


def test_zone_public_unseals_and_is_remembered(repo):
    git(repo, "remote", "add", "origin", "https://github.com/a/b.git")
    run(repo)
    run(repo, "--zone", "public")
    assert git(repo, "config", "axradar.zone") == "public"
    assert pushes(repo) == ["https://github.com/a/b.git"]
    out = run(repo)
    assert pushes(repo) == ["https://github.com/a/b.git"]
    assert "구역 public" in out


def test_zone_internal_can_be_set_back(repo):
    git(repo, "remote", "add", "origin", "https://github.com/a/b.git")
    run(repo, "--zone", "public")
    assert pushes(repo) == ["https://github.com/a/b.git"]
    run(repo, "--zone", "internal")
    assert git(repo, "config", "axradar.zone") == "internal"
    assert pushes(repo) == ["DISABLED"]


def test_second_run_changes_nothing(repo):
    git(repo, "remote", "add", "origin", "https://git.corp.example/a/b")
    run(repo)
    out = run(repo)
    assert "설정 확인: 바꿀 것 없음 (구역 internal)" in out


def test_not_a_repo_or_parent_repo_is_untouched(tmp_path):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    git(tmp_path, "remote", "add", "origin", "https://github.com/a/b.git")
    inner = tmp_path / "inner"
    inner.mkdir()
    install_script(inner)
    out = run(inner)
    assert "git 저장소가 아님: 설정을 바꾸지 않음" in out
    assert git(tmp_path, "remote", "get-url", "--push", "--all", "origin") == "https://github.com/a/b.git"
    assert git(tmp_path, "config", "core.hooksPath") == ""


def test_always_exits_zero(repo):
    run(repo)
    run(repo, "--zone", "public")


def test_script_imports_only_stdlib():
    assert imports_of(ROOT / "tools" / "clone_setup.py") <= {"argparse", "os", "pathlib", "re", "subprocess", "sys", "urllib.parse"}


def test_settings_json_has_session_hook_and_nothing_else_new():
    data = json.loads((ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))
    assert set(data) == {"extraKnownMarketplaces", "enabledPlugins", "hooks"}
    assert data["hooks"] == {"SessionStart": [{"matcher": "startup", "hooks": [{"type": "command", "command": 'sh "$(git rev-parse --show-toplevel)/tools/session_start.sh"', "timeout": 30}]}]}


def test_session_script_is_executable_and_probes_python():
    text = (ROOT / "tools" / "session_start.sh").read_text(encoding="utf-8")
    assert text.startswith("#!/bin/sh\n") and "tools/clone_setup.py" in text and "\r" not in text
    for name in ["python", "python3", "py"]:
        assert name in text
    done = subprocess.run(["git", "-C", str(ROOT), "ls-files", "-s", "tools/session_start.sh"],
                          capture_output=True, text=True, encoding="utf-8")
    if done.returncode != 0 or not done.stdout.strip():
        pytest.skip("not a git checkout or file not tracked")
    assert done.stdout.split()[0] == "100755"


def test_license_and_tool_log_exist():
    assert (ROOT / "LICENSE").read_text(encoding="utf-8").startswith("MIT License\n")
    for name in ["README.md", "TEMPLATE.md", "tools/superpowers.md"]:
        assert (ROOT / "docs" / "tool-log" / name).is_file()


# --- review fixes ---

def test_unseal_prints_its_line(repo):
    git(repo, "remote", "add", "origin", "https://github.com/a/b.git")
    run(repo)
    assert "푸시 풂: origin" in run(repo, "--zone", "public")


@pytest.mark.parametrize("url", ["https://ssh.github.com/a/b.git", "git@github.com:a/b.git"])
def test_subdomain_and_scp_like_addresses_are_sealed(repo, url):
    git(repo, "remote", "add", "origin", url)
    out = run(repo)
    assert pushes(repo) == ["DISABLED"]
    assert "푸시 막음: origin → " in out


def test_already_disabled_remote_stays_and_reports_nothing(repo):
    git(repo, "remote", "add", "origin", "https://github.com/a/b.git")
    run(repo)
    out = run(repo)
    assert pushes(repo) == ["DISABLED"]
    assert "푸시 막음" not in out and "설정 확인: 바꿀 것 없음 (구역 internal)" in out


FALLBACK = '점검을 돌리지 못함: pip install -e ".[dev]" 뒤에 ax-radar egress-check'


def fake_run(returncode, stdout):
    def runner(*args, **kwargs):
        return subprocess.CompletedProcess(args, returncode, stdout, "")
    return runner


def test_egress_exit_one_with_empty_output_falls_back(tmp_path, monkeypatch):
    monkeypatch.setattr(clone_setup.subprocess, "run", fake_run(1, ""))
    assert clone_setup._run_egress_check(tmp_path) == FALLBACK
    monkeypatch.setattr(clone_setup.subprocess, "run", fake_run(0, "  \n"))
    assert clone_setup._run_egress_check(tmp_path) == FALLBACK
    monkeypatch.setattr(clone_setup.subprocess, "run", fake_run(2, "text"))
    assert clone_setup._run_egress_check(tmp_path) == FALLBACK


def test_egress_exit_one_with_output_is_passed_through(tmp_path, monkeypatch):
    monkeypatch.setattr(clone_setup.subprocess, "run", fake_run(1, "[열림] x\n"))
    assert clone_setup._run_egress_check(tmp_path) == "[열림] x"


def test_failed_seal_is_reported_not_claimed(repo, monkeypatch, capsys):
    git(repo, "remote", "add", "origin", "https://github.com/a/b.git")
    monkeypatch.setattr(clone_setup, "_seal", lambda root, name: None)
    assert clone_setup.main([], root=repo) == 0
    out = capsys.readouterr().out
    assert "푸시 막기 실패: origin (git 설정을 쓰지 못함)" in out
    assert "푸시 막음" not in out


def test_unreadable_push_address_is_reported(repo, monkeypatch, capsys):
    git(repo, "remote", "add", "origin", "https://github.com/a/b.git")
    monkeypatch.setattr(clone_setup, "_push_urls", lambda root, name: None)
    assert clone_setup.main([], root=repo) == 0
    assert "푸시 주소 확인 실패: origin" in capsys.readouterr().out


def test_global_zone_value_does_not_unseal(repo, empty_config):
    with open(empty_config, "w", encoding="utf-8") as handle:
        handle.write("[axradar]\n\tzone = public\n")
    git(repo, "remote", "add", "origin", "https://github.com/a/b.git")
    out = run(repo)
    assert pushes(repo) == ["DISABLED"]
    assert "푸시 막음: origin" in out


def test_rev_parse_failure_shows_git_line(tmp_path, monkeypatch, capsys):
    def failing(root, *args):
        return subprocess.CompletedProcess(args, 128, "", "fatal: detected dubious ownership\nhint: more")
    monkeypatch.setattr(clone_setup, "_git", failing)
    assert clone_setup.main([], root=tmp_path) == 0
    assert "git 저장소가 아님: 설정을 바꾸지 않음 (fatal: detected dubious ownership)" in capsys.readouterr().out


def test_git_that_cannot_run(tmp_path, monkeypatch, capsys):
    def missing(*args, **kwargs):
        raise FileNotFoundError("git")
    monkeypatch.setattr(clone_setup.subprocess, "run", missing)
    assert clone_setup.main([], root=tmp_path) == 0
    assert "git을 찾지 못함: 설정을 바꾸지 않음" in capsys.readouterr().out


def test_unexpected_error_still_exits_zero(tmp_path, monkeypatch, capsys):
    def boom(root):
        raise RuntimeError("boom\nsecond line")
    monkeypatch.setattr(clone_setup, "_own_repo", boom)
    assert clone_setup.main([], root=tmp_path) == 0
    assert "설정 스크립트 오류: RuntimeError: boom" in capsys.readouterr().out


@pytest.mark.skipif(shutil.which("sh") is None, reason="sh not on PATH")
def test_session_script_works_from_a_subfolder(repo):
    shutil.copy(ROOT / "tools" / "session_start.sh", repo / "tools" / "session_start.sh")
    sub = repo / "a" / "b"
    sub.mkdir(parents=True)
    done = subprocess.run(["sh", (repo / "tools" / "session_start.sh").as_posix()], cwd=sub,
                          capture_output=True, text=True, encoding="utf-8", env=os.environ.copy())
    assert done.returncode == 0, done.stderr
    assert "개발 절차: docs/process/DEVELOPMENT.md" in done.stdout


# --- amendment 1: interpreter for the egress check ---

@pytest.mark.parametrize("relative", [".venv/Scripts/python.exe", ".venv/bin/python"])
def test_check_interpreter_prefers_repository_venv(tmp_path, relative):
    fake = tmp_path / relative
    fake.parent.mkdir(parents=True)
    fake.write_text("", encoding="utf-8")
    assert clone_setup._check_interpreter(tmp_path) == str(fake)


def test_check_interpreter_falls_back_to_current(tmp_path):
    assert clone_setup._check_interpreter(tmp_path) == sys.executable


def test_egress_check_starts_with_chosen_interpreter(tmp_path, monkeypatch):
    fake = tmp_path / ".venv" / "bin" / "python"
    fake.parent.mkdir(parents=True)
    fake.write_text("", encoding="utf-8")
    seen = []

    def recorder(command, **kwargs):
        seen.append(command[0])
        return subprocess.CompletedProcess(command, 0, "ok\n", "")
    monkeypatch.setattr(clone_setup.subprocess, "run", recorder)
    assert clone_setup._run_egress_check(tmp_path) == "ok"
    assert seen == [str(fake)]
