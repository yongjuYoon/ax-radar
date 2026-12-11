import shutil

import pytest
import yaml

from ax_radar.issue import read_cards
from helpers import ROOT

SKILLS = ["radar-triage", "radar-card"]
COMMANDS = ["ax-radar collect", "ax-radar inbox", "ax-radar triage-apply", "ax-radar issue", "ax-radar render"]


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
                     "도구", "스킬", "사례", "기능", "연구", "기구", "공정", "설비", "로봇", "SW", "공통"]:
        assert expected in text


def test_card_skill_names_template_scan_and_status():
    text = (ROOT / "skills" / "radar-card" / "SKILL.md").read_text(encoding="utf-8")
    for expected in ["card-template.md", "skillspector scan", "--no-llm", "미검사", "잠정", "ax-radar issue", "radar.yaml"]:
        assert expected in text


def test_card_template_is_a_readable_card(tmp_path):
    template = ROOT / "skills" / "radar-card" / "card-template.md"
    shutil.copy(template, tmp_path / "example.md")
    assert read_cards(tmp_path)[0]["status"] == "잠정"
    text = template.read_text(encoding="utf-8")
    positions = [text.index(heading) for heading in
                 ["## 무엇인가", "## 우리 일의 어디에", "## 써 보려면", "## 판정과 근거", "## 주의", "## 출처"]]
    assert positions == sorted(positions)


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
