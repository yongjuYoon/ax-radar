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


CLEAN_OK = [("repo.last_commit", "within_days", 365), ("check.archived", "eq", "아니오")]
OPERATOR_ADVISORIES = [("check.advisories", "eq", "없음")]
AUTO_ADVISORIES = [("check.advisories", "eq", "없음"), ("deps.applies", "eq", "예"), ("deps.runtime_critical", "eq", 0),
                   ("deps.unscored", "eq", 0)]
NO_DEPS = [("check.advisories", "eq", "없음"), ("deps.applies", "eq", "아니오")]
SCANNED = [("scan.applies", "eq", "예"), ("scan.complete", "eq", "예"), ("scan.code_critical", "eq", 0),
           ("scan.code_high", "eq", 0)]
OPERATOR_SCANNED = [("operator.scan_recommendation", "eq", "SAFE"), ("operator.scan_code_critical", "eq", 0),
                    ("operator.scan_code_high", "eq", 0), ("operator.scan_tool", "exists", None),
                    ("operator.scan_date", "within_days", 365)]
NOT_SKILL = [("scan.applies", "eq", "아니오")]
REVIEWED = [("scan.complete", "eq", "예"), ("operator.scan_reviewed", "eq", "예"), ("repo.last_commit", "within_days", 365),
            ("check.archived", "eq", "아니오")]
REVIEWED_PARTIAL = [("scan.complete", "eq", "아니오"), ("operator.scan_reviewed", "eq", "예"),
                    ("repo.last_commit", "within_days", 365), ("check.archived", "eq", "아니오")]
REVIEWED_NONE = [("repo.kind", "eq", "none"), ("operator.scan_reviewed", "eq", "예"), ("repo.last_commit", "within_days", 365),
                 ("check.archived", "eq", "아니오")]
EXPECTED_RULES = [
    ("clean-operator-scan-critical", "clean", "아니오", [("operator.scan_code_critical", "gt", 0)]),
    ("clean-operator-scan-high", "clean", "아니오", [("operator.scan_code_high", "gt", 0)]),
    ("clean-reviewed-bad", "clean", "아니오", [("operator.scan_reviewed", "eq", "아니오")]),
    ("clean-archived", "clean", "아니오", [("check.archived", "eq", "예")]),
    ("clean-advisories", "clean", "아니오", [("check.advisories", "eq", "있음")]),
    ("clean-stale", "clean", "아니오", [("repo.last_commit", "older_than_days", 365)]),
    ("clean-ok-scanned", "clean", "예", SCANNED + CLEAN_OK + NO_DEPS),
    ("clean-ok-scanned-auto", "clean", "예", SCANNED + CLEAN_OK + AUTO_ADVISORIES),
    ("clean-ok-operator-scan", "clean", "예", OPERATOR_SCANNED + CLEAN_OK + NO_DEPS),
    ("clean-ok-operator-scan-auto", "clean", "예", OPERATOR_SCANNED + CLEAN_OK + AUTO_ADVISORIES),
    ("clean-ok-reviewed", "clean", "예", REVIEWED + OPERATOR_ADVISORIES),
    ("clean-ok-reviewed-partial", "clean", "예", REVIEWED_PARTIAL + OPERATOR_ADVISORIES),
    ("clean-ok-reviewed-none", "clean", "예", REVIEWED_NONE + OPERATOR_ADVISORIES),
    ("clean-ok-not-skill", "clean", "예", NOT_SKILL + CLEAN_OK + NO_DEPS),
    ("clean-ok-not-skill-auto", "clean", "예", NOT_SKILL + CLEAN_OK + AUTO_ADVISORIES),
    ("source-ok-license", "source", "예", [
        ("repo.license", "in", ["MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "ISC", "MPL-2.0", "0BSD",
                                "Unlicense"])]),
    ("source-agpl", "source", "아니오", [("repo.license", "matches", "^AGPL")]),
    ("data-out", "data", "아니오", [("operator.data_out", "eq", "있음")]),
    ("data-local", "data", "예", [("operator.data_out", "eq", "없음")]),
    ("data-local-auto", "data", "예", [("net.checked", "eq", "예"), ("net.truncated", "eq", "아니오"), ("net.signals", "eq", 0),
                                      ("net.tags", "eq", [])]),
    ("usable-verified", "usable", "예", [("card.trial.verified", "exists", None)]),
]


def test_repo_rules_file_is_pinned():
    data = load_rules(ROOT / "rules" / "promote.yaml")
    got = [(r["id"], r["question"], r["answer"], [(c["field"], c["op"], c.get("value")) for c in r["when"]])
           for r in data["rules"]]
    assert got == EXPECTED_RULES


def test_human_review_of_scan_findings_decides_clean():
    data = load_rules(ROOT / "rules" / "promote.yaml")
    card = {"criteria": {"clean": "모름"}}
    base = {"scan": {"applies": "예", "complete": "예", "code_high": 2}, "repo": {"last_commit": "2026-11-01"},
            "operator": {"archived": "아니오", "advisories": "없음", "scan_reviewed": "예"}}

    def clean(evidence):
        got = evaluate(data, evidence, card, today=TODAY)["answers"]
        return got["clean"][:2] if "clean" in got else None

    assert clean(base)[0] == "예" and clean(base)[1] == "clean-ok-reviewed"
    with_deps = {**base, "deps": {"applies": "예", "runtime_critical": 11, "unscored": 0}}
    assert clean(with_deps)[1] == "clean-ok-reviewed"  # the human read the dependencies
    assert clean({**base, "scan": {**base["scan"], "complete": "아니오"}})[1] == "clean-ok-reviewed-partial"
    assert clean({**base, "repo": {"last_commit": "2024-01-01"}})[0] == "아니오"  # stale still disqualifies
    assert clean({**base, "operator": {**base["operator"], "advisories": "있음"}})[0] == "아니오"
    assert clean({**base, "operator": {"archived": "아니오", "scan_reviewed": "예"}}) is None  # advisories unknown
    bad = {**base, "operator": {**base["operator"], "scan_reviewed": "아니오"}}
    assert clean(bad)[0] == "아니오" and clean(bad)[1] == "clean-reviewed-bad"
    assert clean({**base, "operator": {"archived": "아니오", "advisories": "없음"}}) is None


def test_agpl_matches_spdx_ids():
    data = load_rules(ROOT / "rules" / "promote.yaml")
    card = {"criteria": {"source": "모름"}}
    for lic, want in (("AGPL-3.0", "아니오"), ("AGPL", "아니오"), ("MIT", "예"), ("GPL-3.0", None)):
        answers = evaluate(data, {"repo": {"license": lic}}, card, today=TODAY)["answers"]
        assert (answers["source"][0] if "source" in answers else None) == want


def test_repo_rules_file_has_the_spec_rules():
    data = load_rules(ROOT / "rules" / "promote.yaml")
    assert data["version"] == 1.3
    assert [r["id"] for r in data["rules"]] == [rid for rid, *_ in EXPECTED_RULES]
    assert all(r["reason"] and r["missing"] for r in data["rules"])


def test_repo_rules_decide_a_clean_card():
    data = load_rules(ROOT / "rules" / "promote.yaml")
    evidence = {"repo": {"license": "MIT", "last_commit": date(2026, 12, 1)},
                "scan": {"applies": "예", "complete": "예", "code_critical": 0, "code_high": 0},
                "deps": {"applies": "아니오"},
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


# --- v1.1 ---

def repo_rules():
    return load_rules(ROOT / "rules" / "promote.yaml")


def answers_of(evidence, **criteria):
    card = {"criteria": {"usable": "예", "fit": "예", "data": "예", "source": "예", "clean": "예", "proof": "모름",
                         **criteria}}
    return {q: a for q, (a, _, _) in evaluate(repo_rules(), evidence, card, today=TODAY)["answers"].items()}


@pytest.mark.parametrize("version", [1, 1.1, "1.1"])
def test_version_may_be_a_number_or_text(tmp_path, version):
    assert load_rules(dump(tmp_path, {"version": version, "rules": [rule()]}))["version"] == version


@pytest.mark.parametrize("version", [True, None, "", [1]])
def test_bad_versions_are_refused(tmp_path, version):
    with pytest.raises(RulesError, match="version"):
        load_rules(dump(tmp_path, {"version": version, "rules": [rule()]}))


BASE = {"repo": {"last_commit": date(2026, 12, 1)}, "operator": {"archived": "아니오", "advisories": "없음"},
        "scan": {"applies": "예", "complete": "예", "code_critical": 0, "code_high": 0}}


def test_dependencies_stand_in_for_advisories():
    ok = {**BASE, "deps": {"applies": "예", "runtime_critical": 0, "unscored": 0}}
    assert answers_of(ok, clean="모름") == {"clean": "예"}
    assert answers_of({**BASE, "deps": {"applies": "예", "runtime_critical": 0, "unscored": 1}}, clean="모름") == {}
    assert answers_of({**BASE, "deps": {"applies": "예", "runtime_critical": 0}}, clean="모름") == {}
    assert answers_of({**BASE, "deps": {"applies": "예", "runtime_critical": 2}}, clean="모름") == {}
    assert answers_of({**BASE, "deps": {"applies": "아니오", "runtime_critical": 0}}, clean="모름") == {"clean": "예"}
    assert answers_of(BASE, clean="모름") == {}  # no dependency answer at all
    not_skill = {**ok, "scan": {"applies": "아니오"}}
    assert answers_of(not_skill, clean="모름") == {"clean": "예"}


def test_operator_advisories_still_disqualify_before_dependencies():
    evidence = {**BASE, "operator": {"archived": "아니오", "advisories": "있음"},
                "deps": {"applies": "예", "runtime_critical": 0}}
    assert answers_of(evidence, clean="모름") == {"clean": "아니오"}


def operator_scan(**extra):
    values = {"archived": "아니오", "advisories": "없음", "scan_recommendation": "SAFE", "scan_code_critical": 0,
              "scan_code_high": 0, "scan_tool": "SkillSpector 2.13.8", "scan_date": date(2026, 6, 1), **extra}
    return {"repo": {"last_commit": date(2026, 12, 1)}, "deps": {"applies": "아니오"},
            "operator": {k: v for k, v in values.items() if v is not None}}


def test_operator_scan_needs_a_tool_and_a_recent_date():
    assert answers_of(operator_scan(), clean="모름") == {"clean": "예"}
    assert answers_of(operator_scan(scan_tool=None), clean="모름") == {}
    assert answers_of(operator_scan(scan_date=date(2025, 6, 1)), clean="모름") == {}


def test_data_is_local_only_without_signals_or_tags():
    quiet = {"net": {"checked": "예", "truncated": "아니오", "signals": 0, "tags": []}}
    assert answers_of(quiet, data="모름") == {"data": "예"}
    assert answers_of({"net": {"checked": "예", "truncated": "아니오", "signals": 1, "tags": []}}, data="모름") == {}
    assert answers_of({"net": {"checked": "예", "truncated": "예", "signals": 0, "tags": []}}, data="모름") == {}
    assert answers_of({"net": {"checked": "예", "signals": 0, "tags": []}}, data="모름") == {}
    assert answers_of({"net": {"checked": "예", "truncated": "아니오", "signals": 0, "tags": ["OS.Network.Connection.Http"]}}, data="모름") == {}
    assert answers_of({"net": {"checked": "확인 못함"}}, data="모름") == {}
    assert answers_of({**quiet, "operator": {"data_out": "있음"}}, data="모름") == {"data": "아니오"}


@pytest.mark.parametrize("lic", ["0BSD", "Unlicense"])
def test_0bsd_and_unlicense_are_allowed(lic):
    assert answers_of({"repo": {"license": lic}}, source="모름") == {"source": "예"}


# --- v1.2: automatic archived / advisories ---

def clean_of(evidence):
    got = evaluate(repo_rules(), evidence, {"criteria": {"clean": "모름"}}, today=TODAY)["answers"]
    return got["clean"][:2] if "clean" in got else None


AUTO_META = {"repo": {"last_commit": date(2026, 12, 1), "archived": "아니오", "advisories": "없음"}, "deps": {"applies": "아니오"},
             "scan": {"applies": "예", "complete": "예", "code_critical": 0, "code_high": 0}}


def test_automatic_meta_stands_in_when_the_operator_wrote_nothing():
    assert clean_of(AUTO_META) == ("예", "clean-ok-scanned")
    archived = {**AUTO_META, "repo": {**AUTO_META["repo"], "archived": "예"}}
    assert clean_of(archived)[0] == "아니오"
    advisory = {**AUTO_META, "repo": {**AUTO_META["repo"], "advisories": "있음"}}
    assert clean_of(advisory)[0] == "아니오"


def test_operator_value_beats_the_automatic_one():
    archived = {**AUTO_META, "repo": {**AUTO_META["repo"], "archived": "아니오"}, "operator": {"archived": "예"}}
    assert clean_of(archived) == ("아니오", "clean-archived")
    cleared = {**AUTO_META, "repo": {**AUTO_META["repo"], "archived": "예"}, "operator": {"archived": "아니오"}}
    assert clean_of(cleared) == ("예", "clean-ok-scanned")
    advisory = {**AUTO_META, "repo": {**AUTO_META["repo"], "advisories": "있음"}, "operator": {"advisories": "없음"}}
    assert clean_of(advisory) == ("예", "clean-ok-scanned")


def test_read_failure_leaves_meta_unknown():
    unknown = {**AUTO_META, "repo": {"last_commit": date(2026, 12, 1), "meta_error": "읽지 못함"}}
    assert clean_of(unknown) is None


def test_review_path_for_a_repository_without_skills():
    base = {"repo": {"last_commit": date(2026, 12, 1), "kind": "none", "archived": "아니오", "advisories": "없음"},
            "scan": {"applies": "예"}, "operator": {"scan_reviewed": "예"}}
    assert clean_of(base) == ("예", "clean-ok-reviewed-none")
    unknown = {**base, "repo": {**base["repo"], "advisories": None}}
    assert clean_of(unknown) is None  # advisories unknown: a human review alone is not enough
    assert clean_of({**base, "operator": {}}) is None


def test_a_skill_repository_with_an_unfinished_scan_is_decided_by_the_review_alone():  # v1.3
    evidence = {"repo": {"last_commit": date(2026, 12, 1), "kind": "skills", "archived": "아니오", "advisories": "없음"},
                "scan": {"applies": "예", "complete": "아니오"}, "operator": {"scan_reviewed": "예"}}
    assert clean_of(evidence) == ("예", "clean-ok-reviewed-partial")
    assert clean_of({**evidence, "operator": {}}) is None  # without the review nothing is decided


# --- v1.2 fix round 1: automatic rules need safe dependencies and no open advisory ---

KEV = {"repo": {"last_commit": date(2026, 12, 1), "archived": "아니오", "advisories": "없음", "kind": "skills"},
       "scan": {"applies": "예", "complete": "예", "code_critical": 0, "code_high": 0},
       "deps": {"applies": "예", "runtime_critical": 11, "unscored": 0}}


def test_a_complete_clean_scan_does_not_hide_runtime_critical_dependencies():
    assert clean_of(KEV) is None
    assert clean_of({**KEV, "scan": {"applies": "아니오"}}) is None  # not-skill path too
    operator = {**KEV, "scan": {"applies": "예"},
                "operator": {"scan_recommendation": "SAFE", "scan_code_critical": 0, "scan_code_high": 0,
                             "scan_tool": "x", "scan_date": date(2026, 12, 1)}}
    assert clean_of(operator) is None


def test_a_human_review_still_decides_despite_dependencies():
    reviewed = {**KEV, "operator": {"scan_reviewed": "예"}}
    assert clean_of(reviewed) == ("예", "clean-ok-reviewed")
    none_kind = {**reviewed, "repo": {**KEV["repo"], "kind": "none"}, "scan": {"applies": "아니오"}}
    assert clean_of(none_kind) == ("예", "clean-ok-reviewed-none")


def test_automatic_rules_need_no_open_advisory_evidence_and_safe_deps():
    safe = {**KEV, "deps": {"applies": "예", "runtime_critical": 0, "unscored": 0}}
    assert clean_of(safe) == ("예", "clean-ok-scanned-auto")
    assert clean_of({**safe, "deps": {"applies": "아니오"}}) == ("예", "clean-ok-scanned")
    no_read = {**safe, "repo": {k: v for k, v in safe["repo"].items() if k != "advisories"}}
    assert clean_of(no_read) is None  # advisories unknown
    assert clean_of({**safe, "deps": {"applies": "예", "runtime_critical": 0, "unscored": 2}}) is None
    assert clean_of({**safe, "deps": {"applies": "예", "runtime_critical": 0}}) is None
    assert clean_of({k: v for k, v in safe.items() if k != "deps"}) is None  # no dependency answer at all


# --- v1.3: a person's review decides clean for a scan that saw only a part ---

def test_a_human_review_of_a_partial_scan_decides_clean():
    data = repo_rules()
    card = {"criteria": {"clean": "모름"}}
    base = {"scan": {"applies": "예", "complete": "아니오", "code_critical": 2, "code_high": 3, "coverage": 77.78},
            "repo": {"last_commit": date(2026, 12, 1)},
            "operator": {"archived": "아니오", "advisories": "없음", "scan_reviewed": "예"}}

    def clean(evidence):
        got = evaluate(data, evidence, card, today=TODAY)["answers"]
        return got["clean"][:2] if "clean" in got else None

    assert clean(base) == ("예", "clean-ok-reviewed-partial")
    without = {**base, "operator": {"archived": "아니오", "advisories": "없음"}}
    assert clean(without) is None  # no review: nothing matches
    bad = {**base, "operator": {**base["operator"], "scan_reviewed": "아니오"}}
    assert clean(bad) == ("아니오", "clean-reviewed-bad")
    assert clean({**base, "repo": {"last_commit": "2024-01-01"}})[0] == "아니오"
    assert clean({**base, "operator": {**base["operator"], "archived": "예"}})[0] == "아니오"
    assert clean({**base, "operator": {**base["operator"], "advisories": "있음"}})[0] == "아니오"
    deps = {**base, "deps": {"applies": "예", "runtime_critical": 4, "unscored": 1}}
    assert clean(deps) == ("예", "clean-ok-reviewed-partial")  # the person read the dependencies too
    ids = [r["id"] for r in data["rules"]]
    assert ids.index("clean-ok-reviewed-partial") == ids.index("clean-ok-reviewed") + 1
