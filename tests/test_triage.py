import json

import pytest

from ax_radar.cli import main
from ax_radar.store import append_jsonl, read_jsonl
from ax_radar.triage import inbox, validate_triage
from helpers import NOW

A, B, C = "a" * 12, "b" * 12, "c" * 12


def item(letter, title, published="2026-12-10"):
    return {"id": letter * 12, "source": "Blog", "title": title, "url": f"https://example.com/{letter}",
            "published": published, "summary": f"summary {letter}", "collected_at": "2026-12-10T00:00:00Z"}


ITEMS = [item("a", "Agent skills"), item("b", "MCP note 🚀", None), item("c", "Third")]
KNOWN = {A, B, C}


def rec(**change):
    base = {"id": A, "summary_ko": "에이전트 스킬 묶음", "kind": "스킬", "tags": ["SW"], "relevance": 4,
            "reason": "SW 직군이 바로 써 볼 수 있음", "installable": True}
    base.update(change)
    return base


def seed(root, triaged=()):
    append_jsonl(root / "data" / "items.jsonl", ITEMS)
    append_jsonl(root / "data" / "triage.jsonl", [{**rec(id=i), "triaged_at": "2026-12-10"} for i in triaged])


def apply(root, records, capsys):
    path = root / "triage.json"
    path.write_text(json.dumps(records, ensure_ascii=False), encoding="utf-8")
    code = main(["--root", str(root), "triage-apply", str(path)], now=NOW)
    return code, capsys.readouterr()


def test_inbox_skips_triaged_keeps_order_and_limits():
    assert inbox(ITEMS, {A}, 1) == [{"id": B, "source": "Blog", "title": "MCP note 🚀",
                                    "url": "https://example.com/b", "published": None, "summary": "summary b"}]
    assert [i["id"] for i in inbox(ITEMS, set(), 50)] == [A, B, C]


def test_validate_accepts_good_records():
    assert validate_triage([rec(), rec(id=B, model="haiku")], KNOWN, set()) == []


@pytest.mark.parametrize("change, expected", [
    ({"id": "z" * 12}, "1번 (zzzzzzzzzzzz): id: 알 수 없는 id"),
    ({"kind": "뉴스"}, "1번 (aaaaaaaaaaaa): kind:"),
    ({"tags": []}, "1번 (aaaaaaaaaaaa): tags:"),
    ({"tags": ["SW", "마케팅"]}, "1번 (aaaaaaaaaaaa): tags:"),
    ({"relevance": 6}, "1번 (aaaaaaaaaaaa): relevance:"),
    ({"relevance": True}, "1번 (aaaaaaaaaaaa): relevance:"),
    ({"relevance": 3.5}, "1번 (aaaaaaaaaaaa): relevance:"),
    ({"summary_ko": " "}, "1번 (aaaaaaaaaaaa): summary_ko:"),
    ({"summary_ko": "가" * 201}, "1번 (aaaaaaaaaaaa): summary_ko:"),
    ({"reason": ""}, "1번 (aaaaaaaaaaaa): reason:"),
    ({"installable": "yes"}, "1번 (aaaaaaaaaaaa): installable:"),
    ({"model": 3}, "1번 (aaaaaaaaaaaa): model:"),
    ({"extra": 1}, "1번 (aaaaaaaaaaaa): 알 수 없는 키: extra"),
])
def test_validate_rejects_one_bad_value(change, expected):
    errors = validate_triage([rec(**change)], KNOWN, set())
    assert len(errors) == 1 and errors[0].startswith(expected)


def test_validate_rejects_missing_key():
    record = rec()
    del record["reason"]
    assert validate_triage([record], KNOWN, set()) == ["1번 (aaaaaaaaaaaa): reason: 비어 있음"]


def test_validate_rejects_triaged_and_repeated_ids():
    assert validate_triage([rec()], KNOWN, {A}) == ["1번 (aaaaaaaaaaaa): id: 이미 분류된 id"]
    assert validate_triage([rec(), rec()], KNOWN, set()) == ["2번 (aaaaaaaaaaaa): id: 파일 안에서 중복됨"]


def test_validate_rejects_wrong_shapes():
    assert validate_triage({"id": A}, KNOWN, set()) == ["분류 파일은 JSON 배열이어야 함"]
    assert validate_triage(["x"], KNOWN, set()) == ["1번 (id 없음): 객체가 아님"]
    assert validate_triage([{}], KNOWN, set())[0] == "1번 (id 없음): id: 비어 있음"


def test_inbox_command_prints_untriaged_json(tmp_path, capsys):
    seed(tmp_path, triaged=[A])
    assert main(["--root", str(tmp_path), "inbox", "--limit", "5"], now=NOW) == 0
    assert [i["id"] for i in json.loads(capsys.readouterr().out)] == [B, C]


def test_inbox_command_writes_utf8_file(tmp_path, capsys):
    seed(tmp_path)
    out = tmp_path / "inbox.json"
    assert main(["--root", str(tmp_path), "inbox", "--out", str(out)], now=NOW) == 0
    assert capsys.readouterr().out == f"받은 항목 3건: {out}\n"
    assert json.loads(out.read_text(encoding="utf-8"))[1]["title"] == "MCP note 🚀"


def test_triage_apply_stores_records_with_date_and_logs_run(tmp_path, capsys):
    seed(tmp_path)
    code, captured = apply(tmp_path, [rec(), rec(id=B, model="haiku")], capsys)
    assert (code, captured.out) == (0, "분류 저장: 2건\n")
    stored = read_jsonl(tmp_path / "data" / "triage.jsonl")
    assert stored[0] == {**rec(), "triaged_at": "2026-12-11"}
    assert stored[1]["model"] == "haiku"
    assert read_jsonl(tmp_path / "data" / "runs.jsonl")[-1] == {
        "ts": "2026-12-11T00:00:00Z", "cmd": "triage-apply", "applied": 2}


def test_triage_apply_rejects_the_whole_file_on_one_error(tmp_path, capsys):
    seed(tmp_path)
    code, captured = apply(tmp_path, [rec(), rec(id=B, relevance=9)], capsys)
    assert code == 1
    assert captured.err.startswith("오류: 2번 (bbbbbbbbbbbb): relevance:")
    assert not (tmp_path / "data" / "triage.jsonl").exists()
    assert not (tmp_path / "data" / "runs.jsonl").exists()


def test_triage_apply_twice_is_rejected(tmp_path, capsys):
    seed(tmp_path)
    assert apply(tmp_path, [rec()], capsys)[0] == 0
    code, captured = apply(tmp_path, [rec()], capsys)
    assert code == 1 and "이미 분류된 id" in captured.err
    assert len(read_jsonl(tmp_path / "data" / "triage.jsonl")) == 1


def test_triage_apply_reports_unreadable_json(tmp_path, capsys):
    seed(tmp_path)
    path = tmp_path / "triage.json"
    path.write_text("not json", encoding="utf-8")
    assert main(["--root", str(tmp_path), "triage-apply", str(path)], now=NOW) == 1
    assert capsys.readouterr().err.startswith("오류: JSON을 읽을 수 없음")


def test_triage_apply_accepts_a_utf8_bom_file(tmp_path, capsys):
    seed(tmp_path)
    path = tmp_path / "triage.json"
    path.write_text(json.dumps([rec()], ensure_ascii=False), encoding="utf-8-sig")
    assert main(["--root", str(tmp_path), "triage-apply", str(path)], now=NOW) == 0
    assert "분류 저장: 1건" in capsys.readouterr().out


def test_triage_apply_reports_a_non_utf8_file_as_unreadable_json(tmp_path, capsys):
    seed(tmp_path)
    path = tmp_path / "triage.json"
    path.write_bytes("분류".encode("cp949"))
    assert main(["--root", str(tmp_path), "triage-apply", str(path)], now=NOW) == 1
    assert capsys.readouterr().err.startswith("오류: JSON을 읽을 수 없음")
