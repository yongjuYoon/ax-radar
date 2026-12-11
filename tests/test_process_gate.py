"""Process gate: pure checks, git integration in a temp repo, static rules."""
import ast
import importlib.util
import json
import subprocess

import pytest

from helpers import ROOT, imports_of, python_files

_spec = importlib.util.spec_from_file_location("process_gate", ROOT / "tools" / "process_gate.py")
gate = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gate)

REC = "docs/superpowers/records/x.md"
GOOD_FIX = "---\nlane: fix\nreview: ok\ntests: ok\n---\nbody\n"


def test_is_protected():
    for path in ["ax_radar/cli.py", "tools/x.py", "tests/test_a.py", "skills/radar-card/SKILL.md",
                 ".github/workflows/ci.yml", ".githooks/pre-push", ".claude/settings.json",
                 "pyproject.toml", "AGENTS.md", "CLAUDE.md", ".gitignore", "scripts/new.py",
                 "newdir/file.txt", "site/index.html", "README.ko.md", "docs/egress.md",
                 "docs/process/DEVELOPMENT.md", "docs/new.md"]:
        assert gate.is_protected(path), path
    for path in ["data/items.jsonl", "issues/2026-W50/README.md", "docs/superpowers/specs/x.md",
                 "docs/superpowers/records/x.md", "docs/tool-log/README.md", "docs/tool-log/tools/x.md", "RADAR.md", "radar.yaml", "sources.yaml", "CONTEXT.md", "README.md"]:
        assert not gate.is_protected(path), path


def test_parse_front():
    assert gate.parse_front("---\nlane: fix\nnote: a: b\n---\nbody") == {"lane": "fix", "note": "a: b"}
    assert gate.parse_front("lane: fix\n---\n") is None
    assert gate.parse_front("---\nlane: fix\n") is None
    assert gate.parse_front('---\nreview: "sonnet 리뷰 통과"\n---\n')["review"] == "sonnet 리뷰 통과"


def reader(files):
    return lambda path: files.get(path)


def run_check(changed, files=None):
    return gate.check(changed, reader(files or {}))


def test_operational_only_passes():
    assert run_check([("M", "data/items.jsonl"), ("A", "issues/2026-W51/README.md")]) == []


def test_code_only_reports_record_and_tests():
    assert run_check([("M", "ax_radar/cli.py")]) == [
        "개발 기록이 없음: 보호 경로가 바뀌었다 (ax_radar/cli.py 등 1개)",
        "테스트 변경이 없음: 코드가 바뀌었다 (ax_radar/cli.py 등 1개)",
    ]


def test_message_counts_and_sorts_paths():
    lines = run_check([("M", "tools/b.py"), ("M", "ax_radar/cli.py")])
    assert lines[0] == "개발 기록이 없음: 보호 경로가 바뀌었다 (ax_radar/cli.py 등 2개)"
    assert lines[1] == "테스트 변경이 없음: 코드가 바뀌었다 (ax_radar/cli.py 등 2개)"


def test_code_tests_and_record_pass():
    changed = [("M", "ax_radar/cli.py"), ("A", "tests/test_a.py"), ("A", REC)]
    assert run_check(changed, {REC: GOOD_FIX}) == []


def test_deleted_tests_do_not_count():
    changed = [("M", "ax_radar/cli.py"), ("D", "tests/test_a.py"), ("A", REC)]
    assert run_check(changed, {REC: GOOD_FIX}) == [
        "테스트 변경이 없음: 코드가 바뀌었다 (ax_radar/cli.py 등 1개)"]


def test_deleted_record_does_not_count():
    changed = [("D", REC), ("M", "ax_radar/cli.py"), ("M", "tests/test_a.py")]
    assert run_check(changed) == ["개발 기록이 없음: 보호 경로가 바뀌었다 (ax_radar/cli.py 등 2개)"]


def test_modified_record_does_not_count():
    changed = [("M", REC), ("M", "ax_radar/cli.py"), ("M", "tests/test_a.py")]
    lines = run_check(changed, {REC: GOOD_FIX})
    assert lines == ["개발 기록이 없음: 보호 경로가 바뀌었다 (ax_radar/cli.py 등 2개)"]


def test_added_record_counts():
    changed = [("A", REC), ("M", "ax_radar/cli.py"), ("M", "tests/test_a.py")]
    assert run_check(changed, {REC: GOOD_FIX}) == []


def test_modified_record_with_broken_front_matter_is_reported():
    changed = [("M", REC), ("M", "ax_radar/cli.py"), ("M", "tests/test_a.py")]
    lines = run_check(changed, {REC: "nope"})
    assert f"{REC}: 머리말을 읽을 수 없음" in lines


def test_template_does_not_count():
    changed = [("M", "docs/superpowers/records/TEMPLATE.md"), ("M", "ax_radar/cli.py"), ("M", "tests/test_a.py")]
    lines = run_check(changed)
    assert len(lines) == 1 and lines[0].startswith("개발 기록이 없음")


def test_skill_only_needs_record_not_tests():
    lines = run_check([("M", "skills/radar-card/SKILL.md")])
    assert lines == ["개발 기록이 없음: 보호 경로가 바뀌었다 (skills/radar-card/SKILL.md 등 1개)"]


def test_feature_record_needs_spec_and_plan():
    text = "---\nlane: feature\nreview: ok\ntests: ok\nplan: docs/superpowers/plans/none.md\n---\n"
    lines = run_check([("A", REC)], {REC: text})
    assert lines == [f"{REC}: spec: 비어 있음",
                     f"{REC}: plan: 파일이 없음: docs/superpowers/plans/none.md"]


def test_feature_record_with_existing_files_passes():
    text = "---\nlane: feature\nreview: ok\ntests: ok\nspec: s.md\nplan: p.md\n---\n"
    assert run_check([("A", REC)], {REC: text, "s.md": "x", "p.md": "x"}) == []


def test_bad_lane_and_empty_review():
    text = "---\nlane: chore\nreview:\ntests: ok\n---\n"
    assert run_check([("A", REC)], {REC: text}) == [f"{REC}: lane: feature 또는 fix여야 함",
                                                    f"{REC}: review: 비어 있음"]


def test_missing_tests_value():
    text = "---\nlane: fix\nreview: ok\n---\n"
    assert run_check([("A", REC)], {REC: text}) == [f"{REC}: tests: 비어 있음"]


def test_record_without_front_matter_gives_one_line():
    assert run_check([("A", REC)], {REC: "no front"}) == [f"{REC}: 머리말을 읽을 수 없음"]


def test_broken_record_checked_even_when_only_operational_changed():
    lines = run_check([("M", "data/items.jsonl"), ("A", REC)], {REC: "nope"})
    assert lines == [f"{REC}: 머리말을 읽을 수 없음"]


# --- integration with a real git repository ---

def _git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True,
                          encoding="utf-8", check=True).stdout.strip()


def _commit(repo, files, message):
    for name, content in files.items():
        path = repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8", newline="\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", message)
    return _git(repo, "rev-parse", "HEAD")


@pytest.fixture
def repo(tmp_path, monkeypatch):
    _git(tmp_path, "init", "-q", "-b", "main")
    _git(tmp_path, "config", "user.name", "gate")
    _git(tmp_path, "config", "user.email", "gate@example.invalid")
    _git(tmp_path, "config", "commit.gpgsign", "false")
    monkeypatch.chdir(tmp_path)
    first = _commit(tmp_path, {"README.md": "hi\n"}, "first")
    return tmp_path, first


def test_main_fails_on_code_without_record_or_tests(repo, capsys):
    path, first = repo
    head = _commit(path, {"ax_radar/x.py": "x = 1\n"}, "code")
    assert gate.main([first, head]) == 1
    err = capsys.readouterr().err
    assert "절차 위반: 개발 기록이 없음" in err and "절차 위반: 테스트 변경이 없음" in err


def test_main_passes_with_tests_and_record(repo, capsys):
    path, first = repo
    head = _commit(path, {"ax_radar/x.py": "x = 1\n", "tests/test_x.py": "def test_x(): pass\n",
                          REC: GOOD_FIX}, "code")
    assert gate.main([first, head]) == 0
    assert "절차 검사 통과" in capsys.readouterr().out


def test_main_passes_with_korean_file_name(repo, capsys):
    path, first = repo
    head = _commit(path, {"issues/2026-W50/cards/한글.md": "카드\n"}, "card")
    assert gate.main([first, head]) == 0
    assert "절차 검사 통과" in capsys.readouterr().out


def test_main_skips_without_base(repo, capsys):
    path, first = repo
    assert gate.main(["0" * 40, first]) == 0
    assert "절차 검사 건너뜀: 기준 커밋이 없음" in capsys.readouterr().out


def test_main_fails_when_base_is_not_a_commit(repo, capsys):
    path, first = repo
    missing = "a" * 40
    assert gate.main([missing, first]) == 1
    assert f"절차 위반: 기준 커밋을 찾을 수 없음: {missing}" in capsys.readouterr().err


def test_main_uses_merge_base_with_origin_main(repo, capsys):
    path, first = repo
    head = _commit(path, {"ax_radar/x.py": "x = 1\n"}, "code")
    _git(path, "update-ref", "refs/remotes/origin/main", first)
    assert gate.main(["0" * 40, head]) == 1
    assert "절차 위반: 개발 기록이 없음" in capsys.readouterr().err


def test_main_usage_error(capsys):
    assert gate.main(["only-one"]) == 2
    assert "사용법: process_gate.py <base> <head>" in capsys.readouterr().err


def test_parse_name_status_nul_separated():
    out = "M\0ax_radar/a b.py\0A\0x\ty.py\0D\0q\"r\\s.py\0M\0issues/한글.md\0"
    assert gate.parse_name_status(out) == [
        ("M", "ax_radar/a b.py"), ("A", "x\ty.py"), ("D", 'q"r\\s.py'), ("M", "issues/한글.md")]
    assert gate.parse_name_status("") == []


def test_main_code_rule_fires_for_unusual_file_name(repo, capsys):
    path, first = repo
    head = _commit(path, {"ax_radar/a b'c.py": "x = 1\n"}, "code")
    assert gate.main([first, head]) == 1
    assert "절차 위반: 테스트 변경이 없음" in capsys.readouterr().err


def test_main_rejects_directory_as_spec(repo, capsys):
    path, first = repo
    text = ("---\nlane: feature\nreview: ok\ntests: ok\nspec: docs\nplan: README.md\n---\n")
    head = _commit(path, {"docs/keep.md": "k\n", REC: text}, "rec")
    assert gate.main([first, head]) == 1
    assert f"절차 위반: {REC}: spec: 파일이 없음: docs" in capsys.readouterr().err


def test_main_judges_only_branch_changes_when_base_moved(repo, capsys):
    path, a = repo
    _git(path, "checkout", "-q", "-b", "topic")
    topic = _commit(path, {"data/x.jsonl": "{}\n"}, "data")
    _git(path, "checkout", "-q", "main")
    b = _commit(path, {"ax_radar/y.py": "y = 1\n"}, "main code")
    assert gate.main([b, topic]) == 0
    assert "절차 검사 통과" in capsys.readouterr().out


# --- static rules ---

def test_gate_imports_only_standard_modules():
    for path in python_files(ROOT / "tools"):
        if path.name == "clone_setup.py":  # has its own import test in test_clone_setup.py
            continue
        assert imports_of(path) <= {"collections.abc", "re", "subprocess", "sys"}, path


def test_only_git_function_touches_subprocess():
    tree = ast.parse((ROOT / "tools" / "process_gate.py").read_text(encoding="utf-8"))
    touching = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            if any(isinstance(n, ast.Name) and n.id == "subprocess" for n in ast.walk(node)):
                touching.append(node.name)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            continue
        elif any(isinstance(n, ast.Name) and n.id == "subprocess" for n in ast.walk(node)):
            touching.append("<module>")
    assert touching == ["git"]


def test_git_calls_use_allowed_constant_subcommands():
    tree = ast.parse((ROOT / "tools" / "process_gate.py").read_text(encoding="utf-8"))
    calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call)
             and isinstance(n.func, ast.Name) and n.func.id == "git"]
    assert calls
    for call in calls:
        first = call.args[0]
        assert isinstance(first, ast.Constant) and isinstance(first.value, str)
        assert first.value in {"diff", "show", "merge-base", "rev-parse", "cat-file"}


def test_pre_push_hook():
    raw = (ROOT / ".githooks" / "pre-push").read_bytes()
    assert raw.startswith(b"#!/bin/sh\n") and b"\r" not in raw
    code = "\n".join(line for line in raw.decode("utf-8").splitlines() if not line.lstrip().startswith("#"))
    for word in ["curl", "wget", "git push", "git fetch", "git pull", "http", "ssh"]:
        assert word not in code, word
    assert "tools/process_gate.py" in code
    assert 'for candidate in python python3 py; do' in code and '"$candidate" -c ""' in code
    assert "command -v" not in code


def test_existing_records_pass_the_gate():
    records = ROOT / "docs" / "superpowers" / "records"
    paths = [p for p in records.glob("*.md") if p.name != "TEMPLATE.md"]
    assert paths

    def read(rel):
        file = ROOT / rel
        return file.read_text(encoding="utf-8") if file.is_file() else None

    for path in paths:
        rel = path.relative_to(ROOT).as_posix()
        assert gate.check([("M", rel)], read) == [], rel


def test_claude_settings_keys():
    data = json.loads((ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))
    assert set(data) == {"extraKnownMarketplaces", "enabledPlugins", "hooks"}
