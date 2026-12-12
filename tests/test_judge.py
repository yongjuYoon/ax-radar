from datetime import date

import yaml

from ax_radar.cli import RADAR_HEADER, main
from ax_radar.render import load_radar
from ax_radar.store import read_jsonl
from helpers import NOW, ROOT

ANSWERS = {"usable": "예", "fit": "예", "data": "예", "source": "예", "clean": "예", "proof": "모름"}


def entry(name="가", verdict="시범", judged_by="AI", **changes):
    values = {"name": name, "url": "https://example.com/old", "what": "예전 설명", "tags": ["공통"],
              "criteria": dict(ANSWERS), "verdict": verdict, "reason": "예전 이유", "judged_by": judged_by,
              "checked": date(2026, 1, 1)}
    values.update(changes)
    return {k: v for k, v in values.items() if v is not None}


def write_radar(root, entries):
    (root / "radar.yaml").write_text(yaml.safe_dump(entries, allow_unicode=True, sort_keys=False), encoding="utf-8")


def write_card(root, file="card.md", **front):
    values = {"title": "새 도구", "url": "https://example.com/new", "one_liner": "한 줄 설명", "tags": ["공정"],
              "install": "필요", "criteria": dict(ANSWERS), "reason": "쓸 조건은 갖췄지만 써 본 결과가 없다.",
              "scan": "미검사", "checked": "2026-12-11"}
    values.update(front)
    head = yaml.safe_dump({k: v for k, v in values.items() if v is not None}, allow_unicode=True, sort_keys=False)
    cards = root / "issues" / "2026-W50" / "cards"
    cards.mkdir(parents=True, exist_ok=True)
    (cards / file).write_text(f"---\n{head}---\n\n## 무엇인가\n\n본문\n", encoding="utf-8")


def run(root, *extra):
    return main(["--root", str(root), "judge", *extra], now=NOW)


def run_week(root):
    return run(root, "--week", "2026-W50")


def test_radar_header_matches_the_repo_file():
    lines = (ROOT / "radar.yaml").read_text(encoding="utf-8").splitlines()
    head = []
    for line in lines:
        if not line.startswith("#"):
            break
        head.append(line)
    assert len(head) == 9 and head[0] == "# AX 레이더 판정 목록"
    # the week line is reworded in code first; radar.yaml follows when judge rewrites it
    assert RADAR_HEADER.splitlines()[:-1] == head[:-1]
    assert RADAR_HEADER.splitlines()[-1] == "# week:    소개한 카드의 주차(예: 2026-W50). 없으면 초기 목록이다."


def test_judge_adds_new_entry_and_prints_rule(tmp_path, capsys):
    write_radar(tmp_path, [entry("가")])
    write_card(tmp_path)
    assert run_week(tmp_path) == 0
    out = capsys.readouterr().out
    assert "판정: 새 도구: 시범 (규칙 9: 쓸 조건을 갖췄다. 작게 써 보고 결과를 기록한다)" in out
    assert out.strip().endswith("판정 저장: radar.yaml (반영 1건, 사람 판정 유지 0건)")
    entries = load_radar(tmp_path / "radar.yaml")
    assert [e["name"] for e in entries] == ["가", "새 도구"]
    new = entries[1]
    assert (new["verdict"], new["judged_by"], new["week"], new["install"], new["what"]) == (
        "시범", "AI", "2026-W50", "필요", "한 줄 설명")
    assert (tmp_path / "radar.yaml").read_text(encoding="utf-8").startswith(RADAR_HEADER)


def test_judge_writes_keys_in_fixed_order_and_omits_empty_install(tmp_path):
    write_radar(tmp_path, [])
    write_card(tmp_path, install=None)
    assert run_week(tmp_path) == 0
    raw = yaml.safe_load((tmp_path / "radar.yaml").read_text(encoding="utf-8"))
    assert list(raw[0]) == ["name", "url", "what", "tags", "criteria", "verdict", "reason", "judged_by", "checked", "week"]
    assert raw[0]["checked"] == date(2026, 12, 11)


def test_judge_updates_existing_keeps_week_and_reports_change(tmp_path, capsys):
    clean_unknown = {**ANSWERS, "clean": "모름"}
    write_radar(tmp_path, [entry("새 도구", verdict="연구", criteria=clean_unknown)])
    write_card(tmp_path)
    assert run_week(tmp_path) == 0
    out = capsys.readouterr().out
    assert "  바뀜: 연구 → 시범" in out
    entries = load_radar(tmp_path / "radar.yaml")
    assert len(entries) == 1 and entries[0]["verdict"] == "시범"
    assert entries[0]["week"] == ""  # first value kept: an initial-list entry stays initial


def test_judge_keeps_the_first_week_of_an_existing_entry(tmp_path):
    write_radar(tmp_path, [entry("새 도구", week="2026-W49")])
    write_card(tmp_path)
    assert run_week(tmp_path) == 0
    assert load_radar(tmp_path / "radar.yaml")[0]["week"] == "2026-W49"


def test_judge_name_match_ignores_case_and_keeps_spelling(tmp_path):
    write_radar(tmp_path, [entry("new tool", verdict="연구", criteria={**ANSWERS, "clean": "모름"})])
    write_card(tmp_path, title="New Tool")
    assert run_week(tmp_path) == 0
    entries = load_radar(tmp_path / "radar.yaml")
    assert [(e["name"], e["verdict"], e["url"]) for e in entries] == [("new tool", "시범", "https://example.com/new")]


def test_judge_keeps_human_entries(tmp_path, capsys):
    write_radar(tmp_path, [entry("새 도구", verdict="보류", judged_by="사람")])
    write_card(tmp_path)
    assert run_week(tmp_path) == 0
    out = capsys.readouterr().out
    assert "사람 판정 유지: 새 도구" in out and "반영 0건, 사람 판정 유지 1건" in out
    kept = load_radar(tmp_path / "radar.yaml")[0]
    assert (kept["verdict"], kept["judged_by"], kept["what"]) == ("보류", "사람", "예전 설명")
    assert "판정: 새 도구" not in out


def test_judge_refuses_an_invalid_radar_yaml_before_merging(tmp_path, capsys):
    typo = entry("새 도구", verdict="보류", judged_by="사람")
    typo["judged_by"] = "사랑"
    write_radar(tmp_path, [typo])
    write_card(tmp_path)
    before = (tmp_path / "radar.yaml").read_bytes()
    assert run_week(tmp_path) == 1
    err = capsys.readouterr().err
    assert "radar.yaml을 먼저 고친다" in err and "judged_by" in err
    assert (tmp_path / "radar.yaml").read_bytes() == before


def test_judge_writes_nothing_when_a_card_is_bad(tmp_path, capsys):
    write_radar(tmp_path, [entry("가")])
    write_card(tmp_path, "a.md", title="좋은 카드")
    write_card(tmp_path, "b.md", title="나쁜 카드", url="ftp://x", checked="어제")
    before = (tmp_path / "radar.yaml").read_bytes()
    assert run_week(tmp_path) == 1
    captured = capsys.readouterr()
    assert "url" in captured.err and "checked" in captured.err and "나쁜 카드" in captured.err
    assert captured.out == ""
    assert (tmp_path / "radar.yaml").read_bytes() == before and not (tmp_path / "data" / "runs.jsonl").exists()


def test_judge_without_cards_is_an_error(tmp_path, capsys):
    write_radar(tmp_path, [entry("가")])
    assert run_week(tmp_path) == 1
    assert "오류: 카드가 없음: issues/2026-W50/cards" in capsys.readouterr().err


def test_judge_rejects_a_bad_week(tmp_path, capsys):
    assert run(tmp_path, "--week", "2026-50") == 1
    assert capsys.readouterr().err.startswith("오류: 주차 형식이 잘못됨")


def test_judge_logs_run_and_is_idempotent(tmp_path):
    write_radar(tmp_path, [entry("가")])
    write_card(tmp_path)
    run_week(tmp_path)
    first = (tmp_path / "radar.yaml").read_bytes()
    run_week(tmp_path)
    assert (tmp_path / "radar.yaml").read_bytes() == first
    assert read_jsonl(tmp_path / "data" / "runs.jsonl")[-1] | {"ts": 0} == {
        "ts": 0, "cmd": "judge", "week": "2026-W50", "applied": 1, "kept": 0}


def test_judge_defaults_to_this_week(tmp_path, capsys):
    write_radar(tmp_path, [entry("가")])
    write_card(tmp_path)
    assert run(tmp_path) == 0
    assert "판정 저장: radar.yaml (반영 1건" in capsys.readouterr().out
    assert read_jsonl(tmp_path / "data" / "runs.jsonl")[-1]["week"] == "2026-W50"


def test_judge_refuses_duplicate_card_titles(tmp_path, capsys):
    write_radar(tmp_path, [entry("가")])
    write_card(tmp_path, "a.md", title="New Tool")
    write_card(tmp_path, "b.md", title="new tool")
    before = (tmp_path / "radar.yaml").read_bytes()
    assert run_week(tmp_path) == 1
    captured = capsys.readouterr()
    assert "오류: 카드 제목이 겹침: New Tool (a.md, b.md)" in captured.err
    assert captured.out == ""
    assert (tmp_path / "radar.yaml").read_bytes() == before and not (tmp_path / "data" / "runs.jsonl").exists()


def test_judge_reports_a_changed_url(tmp_path, capsys):
    write_radar(tmp_path, [entry("새 도구", verdict="연구", criteria={**ANSWERS, "clean": "모름"})])
    write_card(tmp_path)
    assert run_week(tmp_path) == 0
    lines = capsys.readouterr().out.splitlines()
    verdict_at = lines.index("  바뀜: 연구 → 시범")
    assert lines[verdict_at + 1] == "  바뀜: 주소 https://example.com/old → https://example.com/new"


def test_judge_prints_no_url_line_when_the_url_is_the_same(tmp_path, capsys):
    write_radar(tmp_path, [entry("새 도구", url="https://example.com/new")])
    write_card(tmp_path)
    assert run_week(tmp_path) == 0
    assert "바뀜: 주소" not in capsys.readouterr().out
