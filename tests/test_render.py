from datetime import date, timedelta

import pytest
import yaml

from ax_radar.cli import main
from ax_radar.render import check_entries, load_radar, md_cell, md_link, render_radar
from ax_radar.rubric import CRITERIA, CRITERIA_IDS, RULES, VERDICT_INFO
from helpers import NOW, ROOT

TODAY = date(2026, 12, 11)


def answers(**changes):
    return {**dict.fromkeys(CRITERIA_IDS, "예"), "proof": "모름", **changes}


def entry(**changes):
    """A valid AI-judged entry: every criterion yes, proof unknown, so the rule gives 시범."""
    base = {"name": "이름", "url": "https://example.com/", "what": "무엇", "tags": ["SW"], "criteria": answers(),
            "verdict": "시범", "reason": "근거", "judged_by": "AI", "checked": TODAY}
    return {**base, **changes}


def write(tmp_path, text):
    path = tmp_path / "radar.yaml"
    path.write_text(text, encoding="utf-8")
    return path


def write_entries(tmp_path, entries):
    return write(tmp_path, yaml.safe_dump(entries, allow_unicode=True))


def load(tmp_path, entries):
    return load_radar(write_entries(tmp_path, entries))


def load_problems(tmp_path, entries):
    with pytest.raises(ValueError) as error:
        load_radar(write_entries(tmp_path, entries))
    return str(error.value).splitlines()


def parsed(item):
    entries, problems = check_entries([item])
    assert problems == []
    return entries[0]


BAD_RADAR = """\
- name: Alpha
  url: https://example.com/a
  what: 첫째
  verdict: 최고
  reason: 근거
  tags: [SW]
  checked: 2026-12-01
- name: alpha
  url: ftp://example.com/b
  what: 둘째
  verdict: 보류
  tags: [SW, 영업]
  checked: 12월 1일
  owner: me
"""


def test_md_cell_escapes_pipes_and_newlines():
    assert md_cell("a|b\r\nc\nd") == "a\\|b c d"
    assert md_cell("  x ") == "x"
    assert md_cell(5) == "5"


def test_md_link_escapes_brackets_and_url_characters():
    assert md_link("[RFC] plan", "https://example.com/a (b)|c") == "[\\[RFC\\] plan](https://example.com/a%20%28b%29%7Cc)"


def test_ai_entry_verdict_must_match_rule(tmp_path):
    problems = load_problems(tmp_path, [entry(verdict="채택")])
    assert problems == ["1번 (이름): verdict: 기준대로면 시범이어야 함 (사람이 바꾼 것이면 judged_by를 사람으로 적는다)"]


def test_human_entry_may_differ_and_may_omit_criteria(tmp_path):
    e = entry(verdict="보류", judged_by="사람")
    del e["criteria"]
    loaded = load(tmp_path, [e])[0]
    assert (loaded["verdict"], loaded["criteria"], loaded["rule"], loaded["rule_text"]) == ("보류", {}, None, "")


def test_human_entry_with_criteria_is_checked_for_form_only(tmp_path):
    assert load(tmp_path, [entry(verdict="보류", judged_by="사람")])[0]["rule"] == 9
    problems = load_problems(tmp_path, [entry(judged_by="사람", criteria={"usable": "예"})])
    assert any("criteria" in p for p in problems)


@pytest.mark.parametrize("changes, fragment", [
    ({"judged_by": None}, "judged_by: AI, 사람 중 하나여야 함"),
    ({"judged_by": "ai"}, "judged_by: AI, 사람 중 하나여야 함"),
    ({"criteria": None}, "criteria: criteria가 없음"),
    ({"criteria": {"usable": "예"}}, "criteria: 빠진 질문"),
    ({"install": "예"}, "install: 필요, 불필요 중 하나여야 함"),
    ({"week": "50주차"}, "week: 주차 형식이 잘못됨"),
    ({"week": "2026-W00"}, "week: 주차 형식이 잘못됨"),
    ({"week": "2026-W99"}, "week: 주차 형식이 잘못됨"),
    ({"week": "２０２６-W５０"}, "week: 주차 형식이 잘못됨"),
    ({"issue": "0호"}, "알 수 없는 키: issue"),
])
def test_entry_problems(tmp_path, changes, fragment):
    problems = load_problems(tmp_path, [entry(**changes)])
    assert any(fragment in p for p in problems), problems


def test_loaded_entry_carries_rule(tmp_path):
    loaded = load(tmp_path, [entry()])[0]
    assert (loaded["rule"], loaded["rule_text"], loaded["week"], loaded["install"]) == (9, RULES[8][2], "", "")


def test_radar_md_hides_the_computed_rule_for_a_persons_entry():
    text = render_radar([parsed(entry(name="가", verdict="보류", judged_by="사람"))], TODAY)
    assert "### [가]" in text and "- 판정 이유:" in text
    assert "- 규칙 이유:" not in text and "- 여섯 답:" not in text


def test_radar_md_explains_and_groups():
    second = entry(name="나", verdict="연구", criteria=answers(clean="모름"), week="2026-W50", install="필요")
    text = render_radar([parsed(entry(name="가")), parsed(second)], TODAY)
    assert text.startswith("# AX 레이더 판정 목록\n")
    assert "전체 2건" in text and "판정은 여섯 질문의 답에서 정해진 규칙으로 나온다" in text
    for c in CRITERIA:
        assert c["question"] in text
    assert "## 시범 (1)" in text and VERDICT_INFO["시범"][0] in text and VERDICT_INFO["시범"][1] in text
    assert "### [가](https://example.com/)" in text
    assert "알려진 결격 사유가 없는가: 모름" in text
    assert "AI 판정" in text and "초기 목록" in text and "2026-W50" in text and "설치 필요" in text
    assert "| --- |" not in text and "호" not in text.replace("호환", "")
    assert "- 규칙 이유: 쓰기 전에 확인할 것이 남았다 (규칙 7: 질문 1~5 가운데 모름이 있다)" in text


def test_radar_md_marks_stale_and_human():
    stale = entry(judged_by="사람", verdict="보류", checked=TODAY - timedelta(days=181))
    text = render_radar([parsed(stale)], TODAY)
    assert "사람 판정" in text and "확인한 지 오래됨" in text


def test_render_radar_without_entries():
    text = render_radar([], TODAY)
    assert "전체 0건" in text and "## " not in text


def test_repo_radar_loads_with_expected_counts():
    entries = load_radar(ROOT / "radar.yaml")
    assert len(entries) >= 12 and all(e["judged_by"] in ("AI", "사람") for e in entries)


def test_load_radar_reports_every_problem(tmp_path):
    with pytest.raises(ValueError) as error:
        load_radar(write(tmp_path, BAD_RADAR))
    message = str(error.value)
    for expected in ["1번 (Alpha): verdict:", "2번 (alpha): name: 이름이 중복됨", "2번 (alpha): url:",
                     "2번 (alpha): reason:", "2번 (alpha): tags:", "2번 (alpha): checked:",
                     "2번 (alpha): 알 수 없는 키: owner"]:
        assert expected in message


def test_load_radar_rejects_a_mapping(tmp_path):
    with pytest.raises(ValueError):
        load_radar(write(tmp_path, "entries: []\n"))


def test_seed_radar_file_loads():
    assert len(load_radar(ROOT / "radar.yaml")) >= 1


def test_committed_radar_md_lists_every_entry():
    text = (ROOT / "RADAR.md").read_text(encoding="utf-8")
    assert all(f"[{md_cell(entry['name'])}]" in text for entry in load_radar(ROOT / "radar.yaml"))


def test_render_command_writes_radar_md(tmp_path, capsys):
    write_entries(tmp_path, [entry(name="가"), entry(name="나")])
    assert main(["--root", str(tmp_path), "render"], now=NOW) == 0
    assert capsys.readouterr().out == "판정 목록 생성: RADAR.md (2건)\n"
    expected = render_radar(load_radar(tmp_path / "radar.yaml"), NOW.date())
    assert (tmp_path / "RADAR.md").read_text(encoding="utf-8") == expected


def test_render_command_rejects_bad_file_and_writes_nothing(tmp_path, capsys):
    write(tmp_path, BAD_RADAR)
    assert main(["--root", str(tmp_path), "render"], now=NOW) == 1
    assert capsys.readouterr().err.startswith("오류: 1번 (Alpha): verdict:")
    assert not (tmp_path / "RADAR.md").exists()


def test_md_cell_defuses_tags_and_images():
    assert md_cell("<img src=https://x.example/a.png>") == "&lt;img src=https://x.example/a.png>"
    assert md_cell("![a](https://x.example/a.png)") == "!&#91;a](https://x.example/a.png)"


def test_md_link_escapes_image_syntax_and_drops_unsafe_schemes():
    assert md_link("![a]", "https://x.example") == "[!&#91;a\\]](https://x.example)"
    assert md_link("이름", "javascript:alert(1)") == "이름"
    assert md_link("a|b", "data:text/html,x") == "a\\|b"
    assert md_link("카드", "cards/a.md") == "[카드](cards/a.md)"
    assert md_link("이름", "//x.example/a") == "이름"
