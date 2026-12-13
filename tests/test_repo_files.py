import shutil

import pytest
import yaml

from ax_radar.vocab import VERDICTS
from ax_radar.site import CARD_SECTIONS
from ax_radar.issue import read_cards
from ax_radar.rubric import CHECK_TODO, CRITERIA, RULE_CONDITIONS, RULES
from helpers import ROOT

SKILLS = ["radar-triage", "radar-card", "radar-promote"]
COMMANDS = ["ax-radar collect", "ax-radar inbox", "ax-radar triage-apply", "ax-radar issue", "ax-radar render",
            "ax-radar egress-check", "ax-radar site", "ax-radar serve", "ax-radar judge", "ax-radar digest"]


def front_matter(path):
    text = path.read_text(encoding="utf-8")
    assert text.startswith("---\n")
    return yaml.safe_load(text.split("---\n")[1]), text


@pytest.mark.parametrize("name", SKILLS)
def test_skill_front_matter(name):
    meta, text = front_matter(ROOT / "skills" / name / "SKILL.md")
    assert set(meta) == {"name", "description"}
    assert meta["name"] == name
    assert meta["description"].startswith("Use when") and len(meta["description"]) <= 1024
    assert "CONTEXT.md" in text


def test_triage_skill_names_its_commands_and_values():
    text = (ROOT / "skills" / "radar-triage" / "SKILL.md").read_text(encoding="utf-8")
    for expected in ["ax-radar inbox", "ax-radar triage-apply", "ax-radar issue", "summary_ko", "installable",
                     "도구", "스킬", "사례", "기능", "연구", "기구", "공정", "설비", "로봇", "SW", "공통", "스태프", "마케팅"]:
        assert expected in text


def test_card_skill_names_template_and_scan():
    text = (ROOT / "skills" / "radar-card" / "SKILL.md").read_text(encoding="utf-8")
    for expected in ["card-template.md", "skillspector scan", "--no-llm", "미검사", "ax-radar issue", "radar.yaml"]:
        assert expected in text


def test_card_skill_carries_the_rubric_verbatim():
    text = (ROOT / "skills" / "radar-card" / "SKILL.md").read_text(encoding="utf-8")
    for c in CRITERIA:
        for key in ("id", "question", "yes", "no", "unknown"):
            assert c[key] in text
    for number, verdict, sentence in RULES:
        assert sentence in text
        assert RULE_CONDITIONS[number] in text
        assert f"| {number} | {RULE_CONDITIONS[number]} | {verdict} | {sentence} |" in text
    for phrase in ["ax-radar judge", "ax-radar render", "ax-radar issue", "card-template.md", "skillspector scan",
                   "--no-llm", "판정 낱말을 쓰지 않는다", "모름", "위에서부터", "3건", "judged_by: 사람", "써 본 결과",
                   "install", "time", "주석은 남지 않는다"]:
        assert phrase in text
    assert "잠정" not in text and "확정" not in text


def test_promote_skill_names_its_steps_and_todos():
    text = (ROOT / "skills" / "radar-promote" / "SKILL.md").read_text(encoding="utf-8")
    for expected in ["steps.json", "통과", "실패", "확인 못함", "카드 한 장만", "사내 데이터",
                     *CHECK_TODO.values()]:
        assert expected in text


def test_card_skill_describes_trial_and_week_rule():
    text = (ROOT / "skills" / "radar-card" / "SKILL.md").read_text(encoding="utf-8")
    for expected in ["trial", "verified", "공개 구역에서만", "그 주차 안에"]:
        assert expected in text
    assert "trial" in (ROOT / "skills" / "radar-card" / "card-template.md").read_text(encoding="utf-8")


def test_card_template_is_a_readable_card(tmp_path):
    template = ROOT / "skills" / "radar-card" / "card-template.md"
    shutil.copy(template, tmp_path / "example.md")
    assert read_cards(tmp_path)[0]["verdict"] == "연구"
    text = template.read_text(encoding="utf-8")
    positions = [text.index(f"## {heading}") for heading, _ in CARD_SECTIONS]
    assert positions == sorted(positions)
    for _, olds in CARD_SECTIONS:
        assert not any(f"## {old}\n" in text for old in olds)


def test_card_skill_uses_the_new_sections_and_writing_rules():
    text = (ROOT / "skills" / "radar-card" / "SKILL.md").read_text(encoding="utf-8")
    for heading, _ in CARD_SECTIONS:
        assert f"## {heading}" in text, heading
    for rule in ["세 문장", "목록", "예:", "입력:", "결과:", "근거 파일", "세 단계"]:
        assert rule in text, rule


def test_repo_cards_are_all_readable():
    weeks = sorted(path for path in (ROOT / "issues").iterdir() if (path / "cards").is_dir())
    assert weeks
    for week in weeks:
        cards = read_cards(week / "cards")
        assert cards and {card["verdict"] for card in cards} <= set(VERDICTS), week.name


def test_docs_cover_every_command_and_both_skills():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    agents = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
    for command in COMMANDS:
        assert command in readme
    for name in SKILLS:
        assert f"skills/{name}/SKILL.md" in agents
    assert (ROOT / "CLAUDE.md").read_text(encoding="utf-8").strip() == "@AGENTS.md"


def test_workflows_parse_with_expected_triggers():
    def load(name):
        workflow = yaml.safe_load((ROOT / ".github" / "workflows" / name).read_text(encoding="utf-8"))
        return workflow, workflow[True]  # PyYAML reads the key `on` as boolean True

    ci, ci_on = load("ci.yml")
    assert set(ci_on) == {"push", "pull_request"} and ci["permissions"] == {"contents": "read"}
    collect, collect_on = load("collect.yml")
    assert collect_on["schedule"] == [{"cron": "17 21 * * *"}] and "workflow_dispatch" in collect_on
    assert collect["permissions"] == {"contents": "write"}
    with_switch = [step for step in collect["jobs"]["collect"]["steps"]
                   if "AX_RADAR_ALLOW_NETWORK" in step.get("env", {})]
    assert len(with_switch) == 1 and with_switch[0]["run"] == "ax-radar collect"
    assert with_switch[0]["env"]["AX_RADAR_ALLOW_NETWORK"] == "1"
    assert "AX_RADAR_ALLOW_NETWORK" not in (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")

    steps = ci["jobs"]["test"]["steps"]
    checkout = next(s for s in steps if str(s.get("uses", "")).startswith("actions/checkout"))
    assert checkout["with"]["fetch-depth"] == 0
    pytest_at = next(i for i, s in enumerate(steps) if "pytest" in s.get("run", ""))
    assert any("tools/process_gate.py" in s.get("run", "") for s in steps[pytest_at + 1:])


# --- the repository must work from an Ubuntu clone -------------------------------------------------

import re
import subprocess

MACHINE_PATH = re.compile(
    r"(?<![A-Za-z])[A-Za-z]:[\\/]|/c/Users|\\Users\\|AppData|Desktop\\|juing|plugins/cache|OneDrive[\\/]", re.I)

# path -> reason. Files that may name a Windows path on purpose.
MACHINE_PATH_ALLOWED = {
    "tests/test_repo_files.py": "holds the patterns themselves",
    "tests/test_clone_setup.py": "fixture: a Windows-style remote URL (C:/repos/x) must be refused",
    "tests/test_egress_check.py": "fixture: a Windows-style remote URL (C:/repos/r) is not a host",
    "tests/test_serve.py": "fixture: a Windows path inside an error message must not reach the page",
    "docs/superpowers/plans/2026-12-11-ax-radar-v02.md": "history: plan text quoting the C:/repos/r fixture",
    "docs/superpowers/plans/2026-12-11-ax-radar-v03.md": "history: plan text quoting the same fixtures",
    "docs/superpowers/plans/2026-12-12-ax-radar-v04.md": "history: this plan quotes the patterns it audits",
}


def tracked_text_files():
    out = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, check=True).stdout
    for name in out.decode("utf-8").split("\0"):
        if not name:
            continue
        data = (ROOT / name).read_bytes()
        if b"\0" in data:
            continue
        yield name, data.decode("utf-8", errors="replace")


def test_no_machine_paths_in_tracked_files():
    found = []
    for name, text in tracked_text_files():
        if name in MACHINE_PATH_ALLOWED:
            continue
        for number, line in enumerate(text.splitlines(), 1):
            if MACHINE_PATH.search(line):
                found.append(f"{name}:{number}: {line.strip()[:100]}")
    assert not found, "\n".join(found)


def test_allowed_machine_paths_still_needed():
    for name in MACHINE_PATH_ALLOWED:
        assert (ROOT / name).is_file(), name


def test_windows_venv_paths_have_a_linux_counterpart():
    for name, text in tracked_text_files():
        if not name.endswith(".py") and not name.endswith(".sh") and not name.startswith(".githooks/"):
            continue
        if name == "tests/test_repo_files.py":
            continue
        lines = text.splitlines()
        for number, line in enumerate(lines):
            if ".venv/Scripts" in line or ".venv\\Scripts" in line:
                near = "\n".join(lines[max(0, number - 3):number + 4])
                assert ".venv/bin" in near, f"{name}:{number + 1}"


def test_shell_scripts_are_lf_and_executable():
    listing = subprocess.run(["git", "ls-files", "-s"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    scripts = []
    for row in listing.splitlines():
        meta, name = row.split("\t", 1)
        if name.endswith(".sh") or name.startswith(".githooks/"):
            scripts.append(name)
            assert meta.split()[0] == "100755", f"{name} is not executable in git"
            assert b"\r" not in (ROOT / name).read_bytes(), f"{name} has CR"
    assert "tools/session_start.sh" in scripts and ".githooks/pre-push" in scripts


def test_hook_command_and_scripts_work_on_ubuntu():
    import json
    settings = json.loads((ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))
    command = settings["hooks"]["SessionStart"][0]["hooks"][0]["command"]
    assert command.startswith("sh ") and "python" not in command
    for name in ("tools/session_start.sh", ".githooks/pre-push"):
        text = (ROOT / name).read_text(encoding="utf-8")
        assert text.startswith("#!/bin/sh")
        assert "python3" in text


def test_docs_name_the_ubuntu_command_first():
    for name in ("README.md", "AGENTS.md", "docs/process/DEVELOPMENT.md", "docs/egress.md"):
        text = (ROOT / name).read_text(encoding="utf-8")
        assert "python3 tools/clone_setup.py" in text or "python3 -m pytest" in text, name
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "python3 -m venv .venv" in readme and ".venv/bin/pip" in readme and "source .venv/bin/activate" in readme
    assert ".venv\\Scripts" in readme


def test_no_first_person_plural():
    word = "\uc6b0\ub9ac"
    files = [*ROOT.joinpath("ax_radar").rglob("*.py"), *ROOT.joinpath("skills").rglob("*"),
             *ROOT.joinpath("issues").rglob("*"), *ROOT.joinpath("docs", "process").glob("*.md")]
    files += [ROOT / n for n in ["README.md", "AGENTS.md", "CONTEXT.md", "RADAR.md", "radar.yaml"]]
    files.append(ROOT / "docs" / "egress.md")
    # Weekly READMEs quote past triage reasons from data/*.jsonl, a record that only commands change;
    # their own wording comes from ax_radar/ and the cards, which are checked here.
    files = [f for f in files if not (f.name == "README.md" and f.parent.parent.name == "issues")]
    found = [str(f.relative_to(ROOT)) for f in files
             if f.is_file() and f.suffix in {".py", ".md", ".yaml"} and word in f.read_text(encoding="utf-8")]
    assert not found, found
