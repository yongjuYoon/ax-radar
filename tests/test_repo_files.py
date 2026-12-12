import shutil

import pytest
import yaml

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
    for expected in ["steps.json", "통과", "실패", "확인 못함", "카드 한 장만", "사내 구역에서는 웹을 열지 않는다",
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
    positions = [text.index(heading) for heading in
                 ["## 무엇인가", "## 우리 일의 어디에", "## 써 보려면", "## 판정과 근거", "## 주의", "## 출처"]]
    assert positions == sorted(positions)


def test_repo_cards_are_all_readable():
    cards = read_cards(ROOT / "issues" / "2026-W50" / "cards")
    assert cards and {card["verdict"] for card in cards} <= {"보류", "연구"}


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
