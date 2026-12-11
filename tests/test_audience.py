import yaml

from ax_radar.render import load_radar
from ax_radar.store import read_jsonl
from ax_radar.triage import validate_triage
from ax_radar.vocab import TAGS
from helpers import ROOT

ALL_TAGS = ("기구", "공정", "설비", "로봇", "SW", "스태프", "마케팅", "공통")


def record(tags):
    return {"id": "a" * 12, "summary_ko": "문서 요약 도구", "kind": "도구", "tags": tags, "relevance": 3,
            "reason": "설치나 코딩 없이 쓸 수 있음", "installable": False}


def test_tags_include_staff_and_marketing():
    assert TAGS == ALL_TAGS


def test_validate_triage_accepts_new_tags():
    for tags in (["스태프"], ["마케팅", "공통"]):
        assert validate_triage([record(tags)], {"a" * 12}, set()) == []


def test_validate_triage_rejects_unknown_tag_with_full_list():
    errors = validate_triage([record(["영업"])], {"a" * 12}, set())
    assert errors == ["1번 (aaaaaaaaaaaa): tags: 기구, 공정, 설비, 로봇, SW, 스태프, 마케팅, 공통 중에서 하나 이상 골라야 함"]


def test_load_radar_accepts_staff_tag(tmp_path):
    path = tmp_path / "radar.yaml"
    criteria = {"usable": "아니오", "fit": "예", "data": "예", "source": "예", "clean": "예", "proof": "모름"}
    path.write_text(yaml.safe_dump([{"name": "x", "url": "https://example.com/x", "what": "w", "verdict": "참고",
                                     "reason": "r", "tags": ["스태프"], "checked": "2026-12-01",
                                     "criteria": criteria, "judged_by": "AI"}],
                                   allow_unicode=True), encoding="utf-8")
    assert load_radar(path)[0]["tags"] == ["스태프"]


def test_existing_triage_data_stays_inside_tags():
    for rec in read_jsonl(ROOT / "data" / "triage.jsonl"):
        assert set(rec["tags"]) <= set(TAGS)


def test_context_and_sources_carry_the_new_readers():
    context = (ROOT / "CONTEXT.md").read_text(encoding="utf-8")
    assert "스태프" in context and "마케팅" in context
    names = {s["name"] for s in yaml.safe_load((ROOT / "sources.yaml").read_text(encoding="utf-8"))["sources"]}
    assert {"Google Workspace Updates", "Microsoft 365 Blog", "Zapier Blog", "HubSpot Marketing Blog"} <= names


def skill(name):
    return (ROOT / "skills" / name / "SKILL.md").read_text(encoding="utf-8")


def test_triage_skill_covers_new_readers_and_zones():
    text = skill("radar-triage")
    for expected in ["스태프", "마케팅", "설치나 코딩 없이", "승인한 모델", "ax-radar site"]:
        assert expected in text


def test_card_skill_covers_zones_and_card_rules():
    text = skill("radar-card")
    for expected in ["공개 구역", "사내 구역", "승인한 모델", "미검사", "!["]:
        assert expected in text
    template = (ROOT / "skills" / "radar-card" / "card-template.md").read_text(encoding="utf-8")
    assert "설치나 코딩 없이" in template
