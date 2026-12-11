from datetime import date

import pytest

from ax_radar.cli import main
from ax_radar.issue import iso_week, read_cards, render_issue, week_candidates, week_range
from ax_radar.store import append_jsonl
from helpers import NOW


def item(letter, title, published):
    return {"id": letter * 12, "source": "Blog", "title": title, "url": f"https://example.com/{letter}",
            "published": published, "summary": "s", "collected_at": "2026-12-10T00:00:00Z"}


def triage(letter, relevance, triaged_at):
    return {"id": letter * 12, "summary_ko": f"요약 {letter}", "kind": "도구", "tags": ["공통"],
            "relevance": relevance, "reason": "근거", "installable": False, "triaged_at": triaged_at}


ITEMS = [item("a", "Alpha", "2026-12-10"), item("b", "Beta", None), item("c", "Gamma", "2026-12-09"),
         item("d", "Delta", "2026-12-01"), item("e", "Epsilon", "2026-12-08")]
TRIAGE = [
    triage("a", 4, "2026-12-11"),
    triage("b", 5, "2026-12-07"),  # Monday of W50, undated item
    triage("c", 5, "2026-12-13"),  # Sunday of W50
    triage("d", 5, "2026-12-06"),  # previous week
    triage("e", 2, "2026-12-11"),  # below MIN_RELEVANCE
]
CARD = """\
---
title: {title}
url: https://example.com/tool
one_liner: 문서를 지식 그래프로 만든다
tags: [설비, SW]
verdict: 시범
status: 잠정
---

## 무엇인가

본문
"""
ISSUE_HEAD = ["# AX 레이더 2026-W50", "", "기간: 2026-12-07 ~ 2026-12-13", "", "## 이번 주 카드", ""]
CANDIDATE_INTRO = ["", "## 후보", "",
                   "그 주에 분류한 항목 가운데 관련도 3 이상을 높은 순으로 보여 준다. 여기서 3~5건을 골라 카드를 쓴다.", ""]


def letters(candidates):
    return [candidate["id"][0] for candidate in candidates]


def seed(root):
    append_jsonl(root / "data" / "items.jsonl", ITEMS)
    append_jsonl(root / "data" / "triage.jsonl", TRIAGE)


def test_iso_week_and_range():
    assert iso_week(date(2026, 12, 11)) == "2026-W50"
    assert iso_week(date(2027, 1, 1)) == "2026-W53"
    assert week_range("2026-W50") == (date(2026, 12, 7), date(2026, 12, 13))


@pytest.mark.parametrize("week", ["2026-50", "2026-W54", "W50"])
def test_week_range_rejects_bad_weeks(week):
    with pytest.raises(ValueError, match="주차 형식이 잘못됨"):
        week_range(week)


def test_week_candidates_filters_sorts_and_limits():
    assert letters(week_candidates(ITEMS, TRIAGE, "2026-W50", 10)) == ["c", "b", "a"]
    assert letters(week_candidates(ITEMS, TRIAGE, "2026-W50", 2)) == ["c", "b"]
    first = week_candidates(ITEMS, TRIAGE, "2026-W50", 1)[0]
    assert (first["title"], first["url"], first["summary_ko"], first["relevance"]) == (
        "Gamma", "https://example.com/c", "요약 c", 5)


def test_week_candidates_ignores_triage_without_item():
    assert week_candidates([], TRIAGE, "2026-W50", 10) == []


def test_read_cards_sorted_with_defaults(tmp_path):
    (tmp_path / "b-tool.md").write_text(CARD.format(title="B tool"), encoding="utf-8")
    (tmp_path / "a-tool.md").write_text("---\ntitle: A tool\n---\n", encoding="utf-8")
    (tmp_path / "notes.txt").write_text("not a card", encoding="utf-8")
    assert read_cards(tmp_path) == [
        {"file": "a-tool.md", "title": "A tool", "one_liner": "", "tags": [], "verdict": "", "status": "잠정"},
        {"file": "b-tool.md", "title": "B tool", "one_liner": "문서를 지식 그래프로 만든다",
         "tags": ["설비", "SW"], "verdict": "시범", "status": "잠정"},
    ]


def test_read_cards_missing_dir_is_empty(tmp_path):
    assert read_cards(tmp_path / "cards") == []


@pytest.mark.parametrize("text", [
    "no front matter", "---\ntitle: [unclosed\n---\n", "---\nurl: https://example.com\n---\n", "---\ntitle: X\n"])
def test_read_cards_names_the_broken_file(tmp_path, text):
    (tmp_path / "broken.md").write_text(text, encoding="utf-8")
    with pytest.raises(ValueError, match="broken.md"):
        read_cards(tmp_path)


def test_render_issue_with_cards_and_candidates():
    cards = [
        {"file": "graphify.md", "title": "Graphify", "one_liner": "문서를 지식 그래프로 만든다",
         "tags": ["설비", "SW"], "verdict": "시범", "status": "잠정"},
        {"file": "kev.md", "title": "Kev", "one_liner": "", "tags": [], "verdict": "", "status": "확정"},
    ]
    candidate = {**item("b", "Beta [new]", None), **triage("b", 5, "2026-12-07"),
                 "summary_ko": "요약 | 하나", "installable": True}
    expected = "\n".join([
        *ISSUE_HEAD,
        "| 카드 | 한 줄 | 직군 | 판정 |",
        "| --- | --- | --- | --- |",
        "| [Graphify](cards/graphify.md) | 문서를 지식 그래프로 만든다 | 설비, SW | 시범 (잠정) |",
        "| [Kev](cards/kev.md) |  |  | 미정 |",
        *CANDIDATE_INTRO,
        "| 관련도 | 제목 | 종류 | 직군 | 요약 | 근거 | 설치형 | id |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
        "| 5 | [Beta \\[new\\]](https://example.com/b) | 도구 | 공통 | 요약 \\| 하나 | 근거 | 예 | `bbbbbbbbbbbb` |",
    ]) + "\n"
    assert render_issue("2026-W50", [candidate], cards) == expected


def test_render_issue_empty():
    expected = "\n".join([*ISSUE_HEAD, "아직 카드가 없다.", *CANDIDATE_INTRO, "관련도 3 이상인 항목이 없다."]) + "\n"
    assert render_issue("2026-W50", [], []) == expected


def test_issue_command_writes_readme_and_is_repeatable(tmp_path, capsys):
    seed(tmp_path)
    cards = tmp_path / "issues" / "2026-W50" / "cards"
    cards.mkdir(parents=True)
    (cards / "b-tool.md").write_text(CARD.format(title="B tool"), encoding="utf-8")
    assert main(["--root", str(tmp_path), "issue"], now=NOW) == 0
    assert capsys.readouterr().out == "이슈 생성: issues/2026-W50/README.md (후보 3건, 카드 1건)\n"
    readme = tmp_path / "issues" / "2026-W50" / "README.md"
    first = readme.read_text(encoding="utf-8")
    assert first == render_issue("2026-W50", week_candidates(ITEMS, TRIAGE, "2026-W50", 10), read_cards(cards))
    assert main(["--root", str(tmp_path), "issue"], now=NOW) == 0
    assert readme.read_text(encoding="utf-8") == first


def test_issue_command_takes_week_and_top(tmp_path, capsys):
    seed(tmp_path)
    assert main(["--root", str(tmp_path), "issue", "--week", "2026-W49", "--top", "1"], now=NOW) == 0
    assert capsys.readouterr().out == "이슈 생성: issues/2026-W49/README.md (후보 1건, 카드 0건)\n"


def test_issue_command_rejects_bad_week(tmp_path, capsys):
    seed(tmp_path)
    assert main(["--root", str(tmp_path), "issue", "--week", "2026-50"], now=NOW) == 1
    assert capsys.readouterr().err.startswith("오류: 주차 형식이 잘못됨")
