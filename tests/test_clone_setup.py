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
                "C:/repos/x", "DISABLED", "https://api.github.com./x", "git@bitbucket.org:a/b.git", ""]:
        assert clone_setup.remote_host(url) == egress.remote_host(url)
        assert clone_setup.is_public(clone_setup.remote_host(url)) == egress.is_public(egress.remote_host(url))


def test_default_zone_seals_public_remote_and_sets_hooks(repo):
    git(repo, "remote", "add", "origin", "https://github.com/a/b.git")
    out = run(repo)
    assert git(repo, "config", "core.hooksPath") == ".githooks"
    assert git(repo, "remote", "get-url", "--push", "--all", "origin") == "DISABLED"
    assert git(repo, "remote", "get-url", "origin") == "https://github.com/a/b.git"
    assert "푸시 막음: origin → github.com (공개 구역이면 python tools/clone_setup.py --zone public)" in out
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
    assert data["hooks"] == {"SessionStart": [{"matcher": "startup", "hooks": [{"type": "command", "command": "sh tools/session_start.sh", "timeout": 30}]}]}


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
