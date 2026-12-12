"""Rule engine: pure functions, no network."""
from datetime import date

import pytest
import yaml

from ax_radar.rules import RulesError, evaluate, load_rules, read_evidence, write_evidence, write_operator_evidence
from helpers import ROOT

TODAY = date(2026, 12, 12)


def rule(rid="r1", question="clean", answer="예", when=None, **extra):
    return {"id": rid, "question": question, "answer": answer, "reason": "이유",
            "when": when if when is not None else [{"field": "scan.x", "op": "eq", "value": 1}], **extra}


def run(rules, evidence=None, criteria=None, card_extra=None):
    card = {"criteria": {"usable": "모름", "fit": "모름", "data": "모름", "source": "모름", "clean": "모름",
                         "proof": "모름", **(criteria or {})}, **(card_extra or {})}
    return evaluate({"version": 1, "rules": rules}, evidence or {}, card, today=TODAY)


def cond(op, value=None, field="scan.x"):
    c = {"field": field, "op": op}
    if op != "exists":
        c["value"] = value
    return [c]


@pytest.mark.parametrize("op,value,actual,expected", [
    ("exists", None, 0, True),
    ("eq", 3, 3, True), ("eq", 3, 4, False),
    ("ne", 3, 4, True), ("ne", 3, 3, False),
    ("gt", 3, 4, True), ("gt", 3, 3, False), ("gt", 3, "a", False),
    ("lt", 3, 2, True), ("lt", 3, 3, False),
    ("within_days", 365, date(2026, 6, 1), True), ("within_days", 365, date(2025, 1, 1), False),
    ("within_days", 30, "2026-12-01", True),
    ("older_than_days", 365, date(2025, 1, 1), True), ("older_than_days", 365, date(2026, 6, 1), False),
    ("in", ["MIT", "ISC"], "MIT", True), ("in", ["MIT", "ISC"], "GPL", False),
    ("matches", "^MIT", "MIT-0", True), ("matches", "^MIT", "GPL", False),
])
def test_each_op(op, value, actual, expected):
    result = run([rule(when=cond(op, value))], {"scan": {"x": actual}})
    assert result["checked"][0]["matched"] is expected
    assert ("clean" in result["answers"]) is expected


def test_missing_field_does_not_match_and_is_listed():
    result = run([rule(when=cond("eq", 1), missing="검사가 필요하다")])
    assert result["answers"] == {}
    assert result["checked"][0] == {"id": "r1", "question": "clean", "matched": False, "failed": ["scan.x"]}
    assert result["missing"] == {"clean": ["검사가 필요하다"]}


def test_default_missing_hint_names_the_field():
    result = run([rule(when=cond("eq", 1))])
    assert "scan.x" in result["missing"]["clean"][0]


def test_exists_false_when_absent_is_missing_hint():
    result = run([rule(question="usable", when=cond("exists", field="card.trial.verified"))])
    assert result["answers"] == {} and "usable" in result["missing"]


def test_failed_value_is_not_reported_missing():
    result = run([rule(when=cond("eq", 1))], {"scan": {"x": 2}})
    assert result["missing"] == {}


def test_first_match_wins():
    rules = [rule("a", answer="아니오"), rule("b", answer="예")]
    result = run(rules, {"scan": {"x": 1}})
    assert result["answers"] == {"clean": ("아니오", "a", "이유")}
    assert [c["matched"] for c in result["checked"]] == [True, True]


def test_decided_and_proof_untouched():
    rules = [rule("a", question="clean"), rule("b", question="data")]
    result = run(rules, {"scan": {"x": 1}}, criteria={"clean": "아니오"})
    assert set(result["answers"]) == {"data"}
    assert all(c["question"] != "clean" for c in result["checked"])


def test_card_fields_reachable():
    verified = rule("v", question="usable", when=cond("exists", field="card.trial.verified"))
    assert "usable" in run([verified], card_extra={"trial": {"verified": "돌려 봄"}})["answers"]
    assert run([verified], card_extra={"trial": None})["answers"] == {}


def dump(tmp_path, data):
    path = tmp_path / "r.yaml"
    path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    return path


@pytest.mark.parametrize("mutate,word", [
    (lambda r: r["when"][0].update(op="zzz"), "연산"),
    (lambda r: r.update(question="nope"), "질문"),
    (lambda r: r.update(answer="모름"), "answer"),
    (lambda r: r.update(question="proof"), "proof"),
    (lambda r: r.pop("when"), "when"),
    (lambda r: r.update(when=[]), "when"),
    (lambda r: r.pop("reason"), "reason"),
    (lambda r: r["when"][0].update(op="matches", value="("), "정규식"),
    (lambda r: r["when"][0].pop("value"), "value"),
])
def test_invalid_rules_raise_korean_error(tmp_path, mutate, word):
    r = rule()
    mutate(r)
    with pytest.raises(RulesError) as err:
        load_rules(dump(tmp_path, {"version": 1, "rules": [r]}))
    assert word in str(err.value)


def test_duplicate_id_and_bad_shape(tmp_path):
    with pytest.raises(RulesError, match="중복"):
        load_rules(dump(tmp_path, {"version": 1, "rules": [rule(), rule()]}))
    with pytest.raises(RulesError, match="version"):
        load_rules(dump(tmp_path, {"rules": []}))
    with pytest.raises(RulesError, match="읽지 못"):
        load_rules(tmp_path / "none.yaml")


def test_repo_rules_file_has_the_spec_rules():
    data = load_rules(ROOT / "rules" / "promote.yaml")
    assert data["version"] == 1
    assert [r["id"] for r in data["rules"]] == [
        "clean-code-critical", "clean-code-high", "clean-archived", "clean-advisories", "clean-stale",
        "clean-ok-scanned", "clean-ok-not-skill", "source-ok-license", "source-agpl", "data-out", "data-local",
        "usable-verified"]
    assert all(r["reason"] and r["missing"] for r in data["rules"])


def test_repo_rules_decide_a_clean_card():
    data = load_rules(ROOT / "rules" / "promote.yaml")
    evidence = {"repo": {"license": "MIT", "last_commit": date(2026, 12, 1)},
                "scan": {"applies": "예", "code_critical": 0, "code_high": 0},
                "operator": {"archived": "아니오", "advisories": "없음", "data_out": "없음"}}
    card = {"criteria": {"usable": "모름", "fit": "예", "data": "모름", "source": "모름", "clean": "모름", "proof": "모름"}}
    answers = evaluate(data, evidence, card, today=TODAY)["answers"]
    assert {q: a[0] for q, a in answers.items()} == {"clean": "예", "source": "예", "data": "예"}


def test_write_evidence_keeps_operator(tmp_path):
    path = tmp_path / "evidence" / "x.yaml"
    assert read_evidence(path) == {}
    write_operator_evidence(path, {"archived": "아니오"})
    write_evidence(path, {"repo": {"license": "MIT"}, "operator": {"archived": "예"}})
    write_evidence(path, {"scan": {"applies": "아니오"}})
    assert read_evidence(path) == {"operator": {"archived": "아니오"}, "repo": {"license": "MIT"},
                                   "scan": {"applies": "아니오"}}
    write_operator_evidence(path, {"data_out": "없음"})
    data = read_evidence(path)
    assert data["operator"] == {"archived": "아니오", "data_out": "없음"} and data["repo"] == {"license": "MIT"}
