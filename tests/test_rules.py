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


def test_future_date_is_not_within_days():
    assert run([rule(when=cond("within_days", 30))], {"scan": {"x": date(2026, 12, 13)}})["answers"]
    assert not run([rule(when=cond("within_days", 30))], {"scan": {"x": date(2027, 3, 1)}})["answers"]


def test_failed_lists_present_but_not_matching_fields():
    r = rule(when=[{"field": "scan.x", "op": "eq", "value": 1}, {"field": "scan.y", "op": "eq", "value": 1}])
    result = run([r], {"scan": {"x": 2}})
    assert result["checked"][0]["failed"] == ["scan.x", "scan.y"]
    assert result["missing"]["clean"] and "scan.y" in result["missing"]["clean"][0]


def test_exists_value_must_be_bool(tmp_path):
    r = rule(when=[{"field": "scan.x", "op": "exists", "value": "아니오"}])
    with pytest.raises(RulesError, match="exists"):
        load_rules(dump(tmp_path, {"version": 1, "rules": [r]}))


def test_exists_false_matches_absent():
    r = rule(when=[{"field": "scan.x", "op": "exists", "value": False}])
    assert run([r])["answers"]


def test_broken_files_raise_rules_error(tmp_path):
    bad = tmp_path / "bad.yaml"
    bad.write_bytes("version: 1\nx: \udcff".encode("utf-8", "surrogateescape") + b"\xff\xfe")
    with pytest.raises(RulesError, match="규칙 파일"):
        load_rules(bad)
    bad.write_text("rules: [", encoding="utf-8")
    with pytest.raises(RulesError, match="규칙 파일"):
        load_rules(bad)


def test_broken_evidence_raises_korean_error(tmp_path):
    bad = tmp_path / "e.yaml"
    bad.write_text("repo: [", encoding="utf-8")
    with pytest.raises(RulesError, match="근거 파일"):
        read_evidence(bad)
    bad.write_bytes(b"\xff\xfe\x00")
    with pytest.raises(RulesError, match="근거 파일"):
        read_evidence(bad)


def test_write_evidence_replaces_stale_scan(tmp_path):
    path = tmp_path / "e.yaml"
    write_evidence(path, {"scan": {"applies": "예", "code_critical": 3}, "repo": {"license": "MIT", "last_commit": "2026-01-01"}})
    write_operator_evidence(path, {"archived": "아니오"})
    write_evidence(path, {"scan": {"applies": "아니오"}, "repo": {"license": "ISC"}})
    data = read_evidence(path)
    assert data["scan"] == {"applies": "아니오"}
    assert data["repo"] == {"license": "ISC"}
    assert data["operator"] == {"archived": "아니오"}


EXPECTED_RULES = [
    ("clean-code-critical", "clean", "아니오", [("scan.complete", "eq", "예"), ("scan.code_critical", "gt", 0)]),
    ("clean-code-high", "clean", "아니오", [("scan.complete", "eq", "예"), ("scan.code_high", "gt", 0)]),
    ("clean-operator-scan-critical", "clean", "아니오", [("operator.scan_code_critical", "gt", 0)]),
    ("clean-operator-scan-high", "clean", "아니오", [("operator.scan_code_high", "gt", 0)]),
    ("clean-archived", "clean", "아니오", [("operator.archived", "eq", "예")]),
    ("clean-advisories", "clean", "아니오", [("operator.advisories", "eq", "있음")]),
    ("clean-stale", "clean", "아니오", [("repo.last_commit", "older_than_days", 365)]),
    ("clean-ok-scanned", "clean", "예", [
        ("scan.applies", "eq", "예"), ("scan.complete", "eq", "예"), ("scan.code_critical", "eq", 0),
        ("scan.code_high", "eq", 0), ("repo.last_commit", "within_days", 365), ("operator.archived", "eq", "아니오"),
        ("operator.advisories", "eq", "없음")]),
    ("clean-ok-operator-scan", "clean", "예", [
        ("operator.scan_recommendation", "eq", "SAFE"), ("operator.scan_code_critical", "eq", 0),
        ("operator.scan_code_high", "eq", 0), ("repo.last_commit", "within_days", 365),
        ("operator.archived", "eq", "아니오"), ("operator.advisories", "eq", "없음")]),
    ("clean-ok-not-skill", "clean", "예", [
        ("scan.applies", "eq", "아니오"), ("repo.last_commit", "within_days", 365),
        ("operator.archived", "eq", "아니오"), ("operator.advisories", "eq", "없음")]),
    ("source-ok-license", "source", "예", [
        ("repo.license", "in", ["MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "ISC", "MPL-2.0"])]),
    ("source-agpl", "source", "아니오", [("repo.license", "matches", "^AGPL")]),
    ("data-out", "data", "아니오", [("operator.data_out", "eq", "있음")]),
    ("data-local", "data", "예", [("operator.data_out", "eq", "없음")]),
    ("usable-verified", "usable", "예", [("card.trial.verified", "exists", None)]),
]


def test_repo_rules_file_is_pinned():
    data = load_rules(ROOT / "rules" / "promote.yaml")
    got = [(r["id"], r["question"], r["answer"], [(c["field"], c["op"], c.get("value")) for c in r["when"]])
           for r in data["rules"]]
    assert got == EXPECTED_RULES


def test_agpl_matches_spdx_ids():
    data = load_rules(ROOT / "rules" / "promote.yaml")
    card = {"criteria": {"source": "모름"}}
    for lic, want in (("AGPL-3.0", "아니오"), ("AGPL", "아니오"), ("MIT", "예"), ("GPL-3.0", None)):
        answers = evaluate(data, {"repo": {"license": lic}}, card, today=TODAY)["answers"]
        assert (answers["source"][0] if "source" in answers else None) == want


def test_repo_rules_file_has_the_spec_rules():
    data = load_rules(ROOT / "rules" / "promote.yaml")
    assert data["version"] == 1
    assert [r["id"] for r in data["rules"]] == [
        "clean-code-critical", "clean-code-high", "clean-operator-scan-critical", "clean-operator-scan-high",
        "clean-archived", "clean-advisories", "clean-stale", "clean-ok-scanned", "clean-ok-operator-scan",
        "clean-ok-not-skill", "source-ok-license", "source-agpl", "data-out", "data-local",
        "usable-verified"]
    assert all(r["reason"] and r["missing"] for r in data["rules"])


def test_repo_rules_decide_a_clean_card():
    data = load_rules(ROOT / "rules" / "promote.yaml")
    evidence = {"repo": {"license": "MIT", "last_commit": date(2026, 12, 1)},
                "scan": {"applies": "예", "complete": "예", "code_critical": 0, "code_high": 0},
                "operator": {"archived": "아니오", "advisories": "없음", "data_out": "없음"}}
    card = {"criteria": {"usable": "모름", "fit": "예", "data": "모름", "source": "모름", "clean": "모름", "proof": "모름"}}
    answers = evaluate(data, evidence, card, today=TODAY)["answers"]
    assert {q: a[0] for q, a in answers.items()} == {"clean": "예", "source": "예", "data": "예"}


def test_write_evidence_writes_shared_values_without_yaml_aliases(tmp_path):
    path = tmp_path / "e.yaml"
    day = date(2026, 12, 12)
    write_evidence(path, {"repo": {"collected": day}, "scan": {"applies": "예", "date": day}})
    text = path.read_text(encoding="utf-8")
    assert "&id" not in text and "*id" not in text
    assert text.count("2026-12-12") == 2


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


def test_a_partial_scan_neither_clears_nor_disqualifies():
    data = load_rules(ROOT / "rules" / "promote.yaml")
    evidence = {"repo": {"last_commit": date(2026, 12, 1)},
                "scan": {"applies": "예", "complete": "아니오", "code_critical": 2, "code_high": 3},
                "operator": {"archived": "아니오", "advisories": "없음"}}
    assert "clean" not in evaluate(data, evidence, {"criteria": {"clean": "모름"}}, today=TODAY)["answers"]
