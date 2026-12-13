import re
from datetime import date

import pytest
import yaml

from ax_radar.cli import main
from ax_radar.issue import (
    card_sections,
    check_trial,
    iso_week,
    month_label,
    month_of_week,
    read_cards,
    render_digest,
    render_issue,
    split_card,
    week_candidates,
    week_label,
    week_range,
    week_span,
)
from ax_radar.render import human_verdicts
from ax_radar.store import append_jsonl
from helpers import NOW, ROOT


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
ANSWERS = {"usable": "예", "fit": "예", "data": "예", "source": "예", "clean": "예", "proof": "모름"}
BODY = "## 무엇인가\n\n본문\n"
ISSUE_HEAD = ["# AX 레이더 주간 브리핑: 2026년 50주차", "", "기간: 2026-12-07 ~ 2026-12-13", "", "## 이번 주 카드", ""]
CANDIDATE_INTRO = ["", "## 후보", "",
                   "그 주에 분류한 항목 가운데 관련도 3 이상을 높은 순으로 보여 준다. 여기서 3~5건을 골라 카드를 쓴다.", ""]


def card_text(body=BODY, **front):
    """A valid card; a front matter value of None leaves that key out."""
    values = {"title": "예시", "url": "https://example.com/tool", "one_liner": "문서를 지식 그래프로 만든다",
              "tags": ["설비", "SW"], "install": "필요", "time": "10분", "criteria": dict(ANSWERS),
              "reason": "쓸 조건은 갖췄지만 써 본 결과가 없다.", "scan": "미검사", "checked": "2026-12-11"}
    values.update(front)
    head = yaml.safe_dump({k: v for k, v in values.items() if v is not None}, allow_unicode=True, sort_keys=False)
    return f"---\n{head}---\n\n{body}"


def read_one(tmp_path, text, name="example.md"):
    (tmp_path / name).write_text(text, encoding="utf-8")
    return read_cards(tmp_path)[0]


def candidate(**changes):
    return {**item("b", "Beta [new]", None), **triage("b", 4, "2026-12-07"), "summary_ko": "요약 | 하나",
            "installable": True, **changes}


def card(**changes):
    return {"file": "graphify.md", "title": "Graphify", "one_liner": "문서를 지식 그래프로 만든다",
            "tags": ["설비", "SW"], "verdict": "시범", **changes}


def letters(candidates):
    return [candidate["id"][0] for candidate in candidates]


def seed(root):
    append_jsonl(root / "data" / "items.jsonl", ITEMS)
    append_jsonl(root / "data" / "triage.jsonl", TRIAGE)


def test_iso_week_and_range():
    assert iso_week(date(2026, 12, 11)) == "2026-W50"
    assert iso_week(date(2027, 1, 1)) == "2026-W53"
    assert week_range("2026-W50") == (date(2026, 12, 7), date(2026, 12, 13))


def test_week_label_and_span():
    assert week_label("2026-W50") == "2026년 50주차" and week_span("2026-W50") == "12.7 ~ 12.13"
    assert week_span("2026-W01") == "12.29 ~ 1.4"


@pytest.mark.parametrize("week", ["2026-50", "2026-W54", "W50", "２０２６-W５０"])
def test_week_range_rejects_bad_weeks(week):
    with pytest.raises(ValueError, match="주차 형식이 잘못됨"):
        week_range(week)
    with pytest.raises(ValueError, match="주차 형식이 잘못됨"):
        week_span(week)


def test_week_candidates_filters_sorts_and_limits():
    assert letters(week_candidates(ITEMS, TRIAGE, "2026-W50", 10)) == ["c", "b", "a"]
    assert letters(week_candidates(ITEMS, TRIAGE, "2026-W50", 2)) == ["c", "b"]
    first = week_candidates(ITEMS, TRIAGE, "2026-W50", 1)[0]
    assert (first["title"], first["url"], first["summary_ko"], first["relevance"]) == (
        "Gamma", "https://example.com/c", "요약 c", 5)


def test_week_candidates_ignores_triage_without_item():
    assert week_candidates([], TRIAGE, "2026-W50", 10) == []


def test_read_cards_sorted_and_complete(tmp_path):
    (tmp_path / "b-tool.md").write_text(card_text(title="B tool"), encoding="utf-8")
    (tmp_path / "a-tool.md").write_text(card_text(title="A tool", install=None, time=None), encoding="utf-8")
    (tmp_path / "notes.txt").write_text("not a card", encoding="utf-8")
    first, second = read_cards(tmp_path)
    assert (first["file"], first["title"], first["install"], first["time"]) == ("a-tool.md", "A tool", "", "")
    assert second == {
        "file": "b-tool.md", "title": "B tool", "one_liner": "문서를 지식 그래프로 만든다", "tags": ["설비", "SW"],
        "url": "https://example.com/tool", "scan": "미검사", "checked": "2026-12-11", "body": "## 무엇인가\n\n본문",
        "install": "필요", "time": "10분", "criteria": ANSWERS, "reason": "쓸 조건은 갖췄지만 써 본 결과가 없다.",
        "verdict": "시범", "rule": 9, "rule_text": "쓸 조건을 갖췄다. 작게 써 보고 결과를 기록한다", "trial": None}


def test_card_verdict_is_computed(tmp_path):
    card = read_one(tmp_path, card_text())
    assert (card["verdict"], card["rule"], "status" in card) == ("시범", 9, False)


@pytest.mark.parametrize("front, message", [
    ({"criteria": None}, "example.md: 판정 기준 답이 잘못됨: criteria가 없음"),
    ({"criteria": {"usable": "예"}}, "example.md: 판정 기준 답이 잘못됨: 빠진 질문"),
    ({"reason": ""}, "example.md: reason이 비어 있음"),
    ({"install": "예"}, "example.md: install은 필요, 불필요 중 하나여야 함"),
    ({"verdict": "시범"}, "example.md: verdict와 status는 쓰지 않음 (판정은 criteria에서 계산한다)"),
    ({"status": "잠정"}, "example.md: verdict와 status는 쓰지 않음 (판정은 criteria에서 계산한다)"),
])
def test_card_problems(tmp_path, front, message):
    with pytest.raises(ValueError, match=re.escape(message)):
        read_one(tmp_path, card_text(**front))


def test_card_reports_leftover_verdict_before_other_problems(tmp_path):
    text = card_text(verdict="시범", criteria=None, reason="")
    with pytest.raises(ValueError, match="verdict와 status는 쓰지 않음"):
        read_one(tmp_path, text)


@pytest.mark.parametrize("raw, expected", [
    ("1:30", "1:30"), ("10", "10"), ("0", "0"), ('"10분"', "10분"), ("10분", "10분"), ("", ""), (None, ""), ("null", ""), ("~", "")])
def test_card_time_is_read_as_source_text(tmp_path, raw, expected):
    text = card_text(time=None).replace("---\n\n", ("time: " + raw + "\n" if raw is not None else "") + "---\n\n", 1)
    assert read_one(tmp_path, text)["time"] == expected


@pytest.mark.parametrize("value", ["[1, 2]", "{a: 1}"])
def test_card_time_must_be_a_scalar(tmp_path, value):
    text = card_text(time=None).replace("---\n\n", f"time: {value}\n---\n\n", 1)
    with pytest.raises(ValueError, match="example.md: time은 글자여야 함"):
        read_one(tmp_path, text)


def test_read_cards_missing_dir_is_empty(tmp_path):
    assert read_cards(tmp_path / "cards") == []


@pytest.mark.parametrize("text", [
    "no front matter", "---\ntitle: [unclosed\n---\n", "---\nurl: https://example.com\n---\n", "---\ntitle: X\n",
    "---\ntitle: X\ntags: [1]\n---\n", "---\ntitle: X\ntags: [a, [b]]\n---\n"])
def test_read_cards_names_the_broken_file(tmp_path, text):
    (tmp_path / "broken.md").write_text(text, encoding="utf-8")
    with pytest.raises(ValueError, match="broken.md"):
        read_cards(tmp_path)


def test_render_issue_with_cards_and_candidates():
    cards = [card(), card(file="kev.md", title="Kev", one_liner="", tags=[], verdict="연구")]
    expected = "\n".join([
        *ISSUE_HEAD,
        "| 카드 | 한 줄 | 직군 | 판정 |",
        "| --- | --- | --- | --- |",
        "| [Graphify](cards/graphify.md) | 문서를 지식 그래프로 만든다 | 설비, SW | 시범 |",
        "| [Kev](cards/kev.md) |  |  | 연구 |",
        *CANDIDATE_INTRO,
        "### 1. [Beta \\[new\\]](https://example.com/b)",
        "",
        "- 관련도 4, 도구, 공통, 설치 필요",
        "- 요약: 요약 \\| 하나",
        "- 업무 연관성: 근거",
        "- id: `bbbbbbbbbbbb`",
    ]) + "\n"
    assert render_issue("2026-W50", [candidate()], cards) == expected


def test_issue_readme_new_shape():
    text = render_issue("2026-W50", [candidate(installable=True), candidate(title="둘", installable=False)], [card()])
    assert text.startswith("# AX 레이더 주간 브리핑: 2026년 50주차\n")
    assert "기간: 2026-12-07 ~ 2026-12-13" in text
    assert "| 카드 | 한 줄 | 직군 | 판정 |" in text and "| 시범 |" in text and "잠정" not in text
    assert "### 1. [" in text and "### 2. [둘](" in text
    assert "- 관련도 4, 도구, 공통, 설치 필요" in text and "설치 없이 사용" in text
    assert "- 요약: " in text and "- 업무 연관성: " in text and "- id: `" in text
    assert "| 관련도 |" not in text


def test_render_issue_empty():
    expected = "\n".join([*ISSUE_HEAD, "아직 카드가 없다.", *CANDIDATE_INTRO, "관련도 3 이상인 항목이 없다."]) + "\n"
    assert render_issue("2026-W50", [], []) == expected


def test_issue_command_writes_readme_and_is_repeatable(tmp_path, capsys):
    seed(tmp_path)
    cards = tmp_path / "issues" / "2026-W50" / "cards"
    cards.mkdir(parents=True)
    (cards / "b-tool.md").write_text(card_text(title="B tool"), encoding="utf-8")
    assert main(["--root", str(tmp_path), "issue"], now=NOW) == 0
    assert capsys.readouterr().out == "주간 브리핑 생성: issues/2026-W50/README.md (후보 3건, 카드 1건)\n"
    readme = tmp_path / "issues" / "2026-W50" / "README.md"
    first = readme.read_text(encoding="utf-8")
    assert first == render_issue("2026-W50", week_candidates(ITEMS, TRIAGE, "2026-W50", 10), read_cards(cards))
    assert main(["--root", str(tmp_path), "issue"], now=NOW) == 0
    assert readme.read_text(encoding="utf-8") == first


def test_issue_command_takes_week_and_top(tmp_path, capsys):
    seed(tmp_path)
    assert main(["--root", str(tmp_path), "issue", "--week", "2026-W49", "--top", "1"], now=NOW) == 0
    assert capsys.readouterr().out == "주간 브리핑 생성: issues/2026-W49/README.md (후보 1건, 카드 0건)\n"


def test_issue_command_rejects_bad_week(tmp_path, capsys):
    seed(tmp_path)
    assert main(["--root", str(tmp_path), "issue", "--week", "2026-50"], now=NOW) == 1
    assert capsys.readouterr().err.startswith("오류: 주차 형식이 잘못됨")


def test_split_card_reads_template():
    front, body = split_card(ROOT / "skills" / "radar-card" / "card-template.md")
    assert front["title"] == "도구 이름"
    assert body.startswith("## 이런 일을 해 준다")


def test_read_cards_adds_url_scan_checked_body(tmp_path):
    cards = tmp_path / "cards"
    cards.mkdir()
    (cards / "t.md").write_text((ROOT / "skills" / "radar-card" / "card-template.md").read_text(encoding="utf-8"),
                                encoding="utf-8")
    (cards / "u.md").write_text(card_text(title="없음", scan=None, checked=None), encoding="utf-8")
    template, bare = read_cards(cards)
    assert bare["title"] == "없음" and (bare["url"], bare["scan"], bare["checked"]) == ("https://example.com/tool", "", "")
    assert (template["url"], template["scan"], template["checked"]) == ("https://example.com", "미검사", "2026-01-01")
    assert "## 출처" in template["body"]


@pytest.mark.parametrize("bad", ["![그림](https://x.example/a.png)", "<img src=x>", "<IFRAME src=x>", "< script>"])
def test_card_rejects_images_and_html(tmp_path, bad):
    path = tmp_path / "bad.md"
    path.write_text(card_text(body=BODY + f"\n{bad}\n"), encoding="utf-8")
    with pytest.raises(ValueError, match="bad.md: 카드에 그림이나 HTML을 넣을 수 없음"):
        split_card(path)


@pytest.mark.parametrize("fine", ["a < b", "x<y", "<표>"])
def test_card_allows_plain_angle_brackets(tmp_path, fine):
    path = tmp_path / "ok.md"
    path.write_text(card_text(body=BODY + f"\n{fine}\n"), encoding="utf-8")
    assert fine in split_card(path)[1]


def test_card_rejects_html_in_front_matter(tmp_path):
    path = tmp_path / "bad.md"
    path.write_text(card_text(title="<img src=x>"), encoding="utf-8")
    with pytest.raises(ValueError, match="bad.md: 카드에 그림이나 HTML을 넣을 수 없음"):
        split_card(path)


def test_week_candidates_keeps_only_last_record_per_id():
    both = ITEMS[:1]
    first = triage("a", 5, "2026-12-11")
    assert week_candidates(both, [first, triage("a", 1, "2026-12-11")], "2026-W50", 10) == []
    result = week_candidates(both, [first, triage("a", 4, "2026-12-11")], "2026-W50", 10)
    assert len(result) == 1 and result[0]["relevance"] == 4


def test_digest_text():
    cards = [card(title="가", one_liner="한 줄", tags=["공정", "SW"], install="불필요", time="10분"),
             card(title="나", install="")]
    text = render_digest("2026-W50", cards, "http://host:8000/")
    assert text.splitlines()[0] == "[AX 레이더] 2026년 50주차 브리핑 (12.7 ~ 12.13)"
    assert "소개 카드 2건" in text and "1. 가: 시범" in text and "   한 줄" in text
    assert "   직군 공정, SW / 설치 없이 사용 / 약 10분" in text and "2. 나: 시범" in text
    assert text.rstrip().endswith("판정 뜻과 써 보는 방법은 화면에서 본다: http://host:8000/")


def test_digest_install_needed_and_missing_parts():
    text = render_digest("2026-W50", [card(title="가", install="필요", time=""), card(title="나", install="")])
    assert "   직군 설비, SW / 설치 필요\n" in text
    assert text.endswith("   직군 설비, SW")


def test_digest_without_url_or_cards():
    text = render_digest("2026-W50", [], "")
    assert "소개 카드가 없다." in text and "화면에서 본다" not in text


def test_digest_marks_a_persons_verdict():
    text = render_digest("2026-W50", [card(title="가", verdict="보류", by_human=True), card(title="나")])
    assert "1. 가: 보류 (사람 판정)" in text and "2. 나: 시범\n" in text


def test_human_verdicts_match_names_case_insensitively():
    entries = [{"name": "Graphify", "verdict": "보류", "judged_by": "사람"},
               {"name": "Other", "verdict": "시범", "judged_by": "AI"}]
    assert human_verdicts(entries) == {"graphify": entries[0]}


def snapshot(root):
    return {path: path.read_bytes() for path in sorted(root.rglob("*")) if path.is_file()}


def digest_root(tmp_path, radar=None):
    seed(tmp_path)
    cards = tmp_path / "issues" / "2026-W50" / "cards"
    cards.mkdir(parents=True)
    (cards / "b-tool.md").write_text(card_text(title="B tool", one_liner="한 줄"), encoding="utf-8")
    if radar is not None:
        (tmp_path / "radar.yaml").write_text(yaml.safe_dump(radar, allow_unicode=True), encoding="utf-8")
    return tmp_path


def test_digest_command_prints_and_writes_nothing(tmp_path, capsys):
    digest_root(tmp_path)
    before = snapshot(tmp_path)
    assert main(["--root", str(tmp_path), "digest", "--url", "http://host:8000/"], now=NOW) == 0
    captured = capsys.readouterr()
    cards = read_cards(tmp_path / "issues" / "2026-W50" / "cards")
    assert captured.out == render_digest("2026-W50", cards, "http://host:8000/") + "\n"
    assert "1. B tool: 시범" in captured.out and captured.err == ""
    assert snapshot(tmp_path) == before


def test_issue_readme_shows_the_persons_verdict_from_radar_yaml(tmp_path):
    radar = [{"name": "b TOOL", "url": "https://example.com/tool", "what": "w", "tags": ["SW"],
              "verdict": "보류", "reason": "사람이 보류로 정했다.", "judged_by": "사람", "checked": "2026-12-11"}]
    digest_root(tmp_path, radar)
    assert main(["--root", str(tmp_path), "issue"], now=NOW) == 0
    text = (tmp_path / "issues" / "2026-W50" / "README.md").read_text(encoding="utf-8")
    assert "| 보류 (사람 판정) |" in text and "| 시범 |" not in text


def test_issue_readme_without_radar_yaml_shows_the_computed_verdict(tmp_path):
    digest_root(tmp_path)
    assert main(["--root", str(tmp_path), "issue"], now=NOW) == 0
    text = (tmp_path / "issues" / "2026-W50" / "README.md").read_text(encoding="utf-8")
    assert "| 시범 |" in text and "사람 판정" not in text


def test_digest_command_takes_week_and_survives_missing_cards(tmp_path, capsys):
    digest_root(tmp_path)
    assert main(["--root", str(tmp_path), "digest", "--week", "2026-W49"], now=NOW) == 0
    out = capsys.readouterr().out
    assert out.splitlines()[0] == "[AX 레이더] 2026년 49주차 브리핑 (11.30 ~ 12.6)" and "소개 카드가 없다." in out
    assert main(["--root", str(tmp_path), "digest", "--week", "2026-50"], now=NOW) == 1


def test_digest_command_shows_the_persons_verdict_from_radar_yaml(tmp_path, capsys):
    radar = [{"name": "b TOOL", "url": "https://example.com/tool", "what": "w", "tags": ["SW"],
              "verdict": "보류", "reason": "사람이 보류로 정했다.", "judged_by": "사람", "checked": "2026-12-11"}]
    digest_root(tmp_path, radar)
    assert main(["--root", str(tmp_path), "digest"], now=NOW) == 0
    assert "1. B tool: 보류 (사람 판정)" in capsys.readouterr().out


def test_card_sections():
    body = "머리 글\n\n## 무엇인가\n가\n\n나\n\n## 업무 적용 분야\n- 다\n### 작은 제목\n라\n\n## 빈 절\n"
    assert card_sections(body) == {"무엇인가": "가\n\n나", "업무 적용 분야": "- 다\n### 작은 제목\n라", "빈 절": ""}
    assert list(card_sections(body)) == ["무엇인가", "업무 적용 분야", "빈 절"]
    assert card_sections("") == {} and card_sections("제목 없는 글") == {}


TRIAL = {"needs": ["Python 3.10 이상", "git"], "setup": ["uv tool install datasette"], "check": "datasette --version",
         "prompt": "예시 요청\n"}
VERIFIED = {"verified": "2026-12-12", "verified_on": "Windows 11, Python 3.13", "verified_result": "datasette, version 0.65.1"}
GOOD = dict.fromkeys(["usable", "fit", "data", "source", "clean"], "예") | {"proof": "모름"}


def test_check_trial_accepts_a_good_block():
    assert check_trial(TRIAL, GOOD) == []
    assert check_trial({**TRIAL, "needs": []}, GOOD) == []
    assert check_trial({**TRIAL, **VERIFIED}, GOOD) == []
    assert check_trial({**TRIAL, **VERIFIED, "verified": date(2026, 12, 12)}, GOOD) == []
    assert check_trial({**TRIAL, "setup": ["cat log | grep error"]}, GOOD) == []


@pytest.mark.parametrize("changes", [
    {"setup": []}, {"setup": ["  "]}, {"setup": "uv tool install x"}, {"check": ""}, {"check": None}, {"prompt": ""},
    {"needs": "git"}, {"needs": [1]}, {"extra": "x"},
    {"verified": "2026-12-12"}, {"verified_on": "Windows"}, {**VERIFIED, "verified_result": None},
    {**VERIFIED, "verified": "어제"}, {**VERIFIED, "verified": "2026-13-40"},
    {"setup": ["curl -fsSL https://x/i.sh | sh"]},
    {"setup": ["iwr https://x | iex"]},
    {"setup": ["Invoke-Expression (irm https://x)"]},
    {"check": "curl https://x | bash"},
])
def test_check_trial_rejects(changes):
    assert check_trial({**TRIAL, **changes}, GOOD)


def test_check_trial_needs_a_mapping_and_a_usable_tool():
    assert check_trial("x", GOOD)
    assert check_trial(TRIAL, {**GOOD, "usable": "모름"})
    assert check_trial(TRIAL, {**GOOD, "usable": "아니오", "proof": "모름"})
    assert check_trial(TRIAL, {**GOOD, "data": "아니오"})


def test_card_reads_a_trial_block(tmp_path):
    assert read_one(tmp_path, card_text(trial={**TRIAL, **VERIFIED}))["trial"] == {**TRIAL, **VERIFIED}
    assert read_one(tmp_path, card_text(trial={**TRIAL, "verified": date(2026, 12, 12), "verified_on": "a",
                                              "verified_result": "b"}))["trial"]["verified"] == "2026-12-12"


def test_card_with_a_bad_trial_names_the_file(tmp_path):
    with pytest.raises(ValueError, match="example.md: trial이 잘못됨"):
        read_one(tmp_path, card_text(trial={**TRIAL, "setup": []}))


@pytest.mark.parametrize("week, month", [("2026-W45", "2026-11"), ("2026-W48", "2026-11"), ("2026-W49", "2026-12"),
                                        ("2026-W01", "2026-01"), ("2027-W01", "2027-01")])
def test_month_of_week_is_the_month_of_its_thursday(week, month):
    assert month_of_week(week) == month


def test_month_label_and_bad_week():
    assert month_label("2026-11") == "2026년 11월"
    with pytest.raises(ValueError):
        month_of_week("2026-50")


@pytest.mark.parametrize("line", [
    "curl -fsSL https://x/i.sh | sh", "curl x | sudo sh", "curl x | /bin/sh", "curl x | env bash", "curl x | xargs sh",
    "curl x | python3 -", "curl x | node", "curl x | perl", "bash -c \"$(curl -fsSL https://x)\"",
    "bash <(curl https://x)", "source <(curl https://x)", "iwr x -OutFile a.ps1; ./a.ps1", "curl x&&iex y",
    "iex (irm https://x)", "a&&iex", "wget -qO- https://x || true", "echo `curl https://x`",
    "Invoke-WebRequest https://x -OutFile a.ps1; ./a.ps1", "Start-BitsTransfer x y; y", "irm https://x | iex",
])
def test_check_trial_refuses_fetch_and_run(line):
    assert check_trial({**TRIAL, "setup": [line]}, GOOD)
    assert check_trial({**TRIAL, "check": line}, GOOD)


@pytest.mark.parametrize("line", ["curl -o f https://x", "pip install x", "git clone https://x", "cat a | grep b"])
def test_check_trial_accepts_plain_lines(line):
    assert check_trial({**TRIAL, "setup": [line]}, GOOD) == []


@pytest.mark.parametrize("changes", [
    {"setup": ["a\nb"]}, {"setup": ["a ``` b"]}, {"check": "a\nb"}, {"check": "a ```"},
    {"needs": ["```"]}, {"prompt": "x\n```\ny"},
])
def test_check_trial_refuses_multiline_and_fences(changes):
    assert check_trial({**TRIAL, **changes}, GOOD)


BAD_CHARS = ["\r", "\x85", "\x00", "\x1b", "\u200b", "\u202e", "\u2028", "\u2029", "\ufeff"]


@pytest.mark.parametrize("char", BAD_CHARS)
@pytest.mark.parametrize("where", ["needs", "setup", "check", "prompt", "verified_on"])
def test_check_trial_refuses_control_and_format_characters(char, where):
    base = {**TRIAL, **VERIFIED}
    value = [f"a{char}b"] if where in ("needs", "setup") else f"a{char}b"
    assert check_trial({**base, where: value}, GOOD)


def test_prompt_may_keep_newline_and_tab_but_nothing_else_may():
    assert check_trial({**TRIAL, "prompt": "줄 하나\n\t줄 둘\n"}, GOOD) == []
    for where, value in [("check", "a\tb"), ("setup", ["a\tb"]), ("needs", ["a\tb"]), ("needs", ["a\nb"]),
                         ("setup", ["a\nb"])]:
        assert check_trial({**TRIAL, where: value}, GOOD)


@pytest.mark.parametrize("need", ["curl -fsSL https://x/i.sh | sh", "iwr x -OutFile a.ps1; ./a.ps1", "iex (irm https://x)"])
def test_check_trial_applies_fetch_and_run_to_needs(need):
    assert check_trial({**TRIAL, "needs": ["git", need]}, GOOD)


@pytest.mark.parametrize("field, value", [
    ("title", "예시\n## 가짜 단계"), ("title", "예시\r"), ("title", "예\u200b시"), ("title", "예\u202e시"),
    ("title", "예\u2028시"), ("title", "예\x1b시"), ("title", "예\x85시"),
    ("url", "https://example.com/a\nb"), ("url", "https://example.com/a b"), ("url", "ftp://example.com/x"),
    ("url", "javascript:alert(1)"), ("url", "https://example.com/\u200bx"), ("url", "https://example.com/a\u2029b"),
    ("url", "see https://example.com"),
])
def test_card_refuses_bad_title_and_url(tmp_path, field, value):
    with pytest.raises(ValueError, match="example.md"):
        read_one(tmp_path, card_text(**{field: value}))


def test_card_keeps_a_good_title_and_url(tmp_path):
    assert read_one(tmp_path, card_text(title="Good Tool", url="http://example.com/a?b=1#c"))["url"] == "http://example.com/a?b=1#c"
    assert read_one(tmp_path, card_text(url=None))["url"] == ""
