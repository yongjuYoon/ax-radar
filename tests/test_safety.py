from datetime import date

import pytest

from ax_radar import safety
from ax_radar.safety import summarize

TODAY = date(2026, 12, 13)
GITHUB = "https://github.com/owner/tool"
NAMES = ["저장소 상태", "보안 검사", "의존성", "외부 전송"]


def clean(**changes):
    """Evidence where every automatic check finished and found nothing."""
    value = {
        "repo": {"license": "MIT", "last_commit": date(2026, 12, 1), "kind": "skills", "skills": 2,
                 "archived": "아니오", "advisories": "없음", "advisories_open": 0, "meta_source": "GitHub API",
                 "meta_date": TODAY},
        "scan": {"applies": "예", "tool": "SkillSpector 2.13.8", "recommendation": "SAFE", "code_critical": 0,
                 "code_high": 0, "docs_high": 0, "score": 0, "coverage": 100.0, "complete": "예"},
        "deps": {"applies": "예", "tool": "OSV-Scanner", "lockfiles": 1, "vulns": 0, "high": 0, "critical": 0,
                 "runtime_critical": 0, "unscored": 0, "top": []},
        "net": {"checked": "예", "files": 20, "telemetry": [], "model_hosts": [], "model_sdks": [], "hosts": [],
                "opt_out": [], "doc_mentions": [], "signals": 0, "truncated": "아니오", "tags": []},
    }
    for path, new in changes.items():
        part, key = path.split("__")
        value[part][key] = new
    return value


def row(result, name):
    (found,) = [r for r in result["rows"] if r["name"] == name]
    return found


def test_no_evidence_and_not_github_is_out_of_scope():
    result = summarize({}, "https://example.com/tool")
    assert result["level"] == "none"
    assert result["headline"] == "GitHub 저장소가 아니라 자동 점검 대상이 아니다"
    assert [r["name"] for r in result["rows"]] == NAMES and {r["state"] for r in result["rows"]} == {"na"}


def test_no_evidence_for_a_github_card_is_not_checked_yet():
    result = summarize(None, GITHUB)
    assert result["level"] == "unknown" and result["headline"] == "아직 자동 점검을 하지 않았다"


def test_everything_clean_is_ok():
    result = summarize(clean(), GITHUB, today=TODAY)
    assert result["level"] == "ok"
    assert [r["name"] for r in result["rows"]] == NAMES
    assert {r["state"] for r in result["rows"]} == {"ok"}
    assert "MIT" in row(result, "저장소 상태")["numbers"]


def test_skill_scan_findings_need_a_reader():
    result = summarize(clean(scan__recommendation="DO_NOT_INSTALL", scan__code_critical=2, scan__code_high=12),
                       GITHUB, today=TODAY)
    assert result["level"] == "read"
    scan = row(result, "보안 검사")
    assert scan["state"] == "read" and "2" in scan["numbers"] and "12" in scan["numbers"]
    assert "보안 검사" in result["headline"]


def test_a_repository_that_needs_no_scan_is_not_applicable():
    evidence = clean(repo__kind="none", repo__skills=0)
    evidence["scan"] = {"applies": "아니오"}
    result = summarize(evidence, GITHUB, today=TODAY)
    scan = row(result, "보안 검사")
    assert scan["state"] == "na" and "해당 없음" in scan["text"] and "스킬 폴더가 없다" in scan["text"]
    assert "미검사" not in str(result) and result["level"] == "ok"


def test_mcp_server_without_a_code_review_is_unknown_not_ok():
    """An MCP server or plugin the skill scanner cannot read: nobody looked at its code yet."""
    evidence = clean(repo__kind="none", repo__skills=0)
    evidence["scan"] = {"applies": "예"}
    result = summarize(evidence, GITHUB, today=TODAY)
    scan = row(result, "보안 검사")
    assert scan["state"] == "unknown" and "보안 검사를 하지 않았다" in scan["text"] and "사람이 검토" in scan["text"]
    assert result["level"] == "unknown" and "미검사" not in str(result)


def test_operator_review_bad_makes_the_scan_row_read():
    evidence = clean(repo__kind="none", repo__skills=0)
    evidence["scan"] = {"applies": "예"}
    evidence["operator"] = {"scan_reviewed": "아니오"}
    result = summarize(evidence, GITHUB, today=TODAY)
    scan = row(result, "보안 검사")
    assert scan["state"] == "read" and "실제 문제" in scan["text"] and result["level"] == "read"
    flagged = clean(scan__recommendation="CAUTION", scan__code_high=1)
    flagged["operator"] = {"scan_reviewed": "아니오"}
    assert row(summarize(flagged, GITHUB, today=TODAY), "보안 검사")["state"] == "read"


def test_human_review_turns_findings_and_runtime_dependencies_ok():
    evidence = clean(scan__recommendation="CAUTION", scan__code_high=3, deps__vulns=4, deps__critical=1,
                     deps__runtime_critical=1, deps__unscored=2)
    evidence["operator"] = {"scan_reviewed": "예"}
    result = summarize(evidence, GITHUB, today=TODAY)
    scan, deps = row(result, "보안 검사"), row(result, "의존성")
    assert scan["state"] == "ok" and "사람이 검토했다" in scan["text"]
    assert deps["state"] == "ok" and "사람이 검토했다" in deps["text"]
    assert result["level"] == "ok"
    mcp = clean(repo__kind="none", repo__skills=0)
    mcp["scan"] = {"applies": "예"}
    mcp["operator"] = {"scan_reviewed": "예"}
    assert row(summarize(mcp, GITHUB, today=TODAY), "보안 검사")["state"] == "ok"
    partial = clean(scan__recommendation="CAUTION", scan__code_high=3, scan__complete="아니오")
    partial["operator"] = {"scan_reviewed": "예"}  # the person read the findings, but the scan saw only a part
    assert row(summarize(partial, GITHUB, today=TODAY), "보안 검사")["state"] == "ok"  # v0.6.2: the review covers it
    missing = clean(deps__applies="확인 못함")
    missing["operator"] = {"scan_reviewed": "예"}  # a review does not stand in for a check that never ran
    assert row(summarize(missing, GITHUB, today=TODAY), "의존성")["state"] == "unknown"


@pytest.mark.parametrize("field", ["scan_code_critical", "scan_code_high"])
def test_operator_scan_findings_without_a_recommendation_need_a_reader(field):
    evidence = clean()
    evidence["operator"] = {field: 1}
    scan = row(summarize(evidence, GITHUB, today=TODAY), "보안 검사")
    assert scan["state"] == "read" and "운영자" in scan["text"]


def test_unscored_runtime_vulnerabilities_need_a_reader():
    result = summarize(clean(deps__vulns=5, deps__runtime_critical=0, deps__unscored=5), GITHUB, today=TODAY)
    deps = row(result, "의존성")
    assert deps["state"] == "read" and "위험도가 아직 매겨지지 않은 취약점 5건" in deps["text"]
    assert "위험도가 아직 매겨지지 않은 취약점 5건" in deps["numbers"] and result["level"] == "read"


def test_half_empty_evidence_is_unknown():
    result = summarize({"repo": {"license": "MIT"}}, GITHUB, today=TODAY)
    assert result["level"] == "unknown"
    assert {r["state"] for r in result["rows"]} == {"unknown"}
    assert "미검사" not in str(result)


def test_repository_metadata_not_read_says_why():
    evidence = clean()
    for key in ("archived", "advisories", "advisories_open", "meta_source", "meta_date"):
        del evidence["repo"][key]
    evidence["repo"]["meta_error"] = "외부 접속이 꺼져 있어 읽지 않았다"
    result = summarize(evidence, GITHUB, today=TODAY)
    repo = row(result, "저장소 상태")
    assert repo["state"] == "unknown" and "외부 접속이 꺼져 있어 읽지 않았다" in repo["text"]
    assert result["level"] == "unknown"


def test_operator_value_wins_over_the_automatic_one():
    evidence = clean()
    evidence["operator"] = {"archived": "예"}
    assert row(summarize(evidence, GITHUB, today=TODAY), "저장소 상태")["state"] == "read"
    evidence = clean(repo__advisories="있음", repo__advisories_open=2)
    assert row(summarize(evidence, GITHUB, today=TODAY), "저장소 상태")["state"] == "read"
    evidence["operator"] = {"advisories": "없음"}
    assert row(summarize(evidence, GITHUB, today=TODAY), "저장소 상태")["state"] == "ok"


def test_old_repository_needs_a_reader():
    result = summarize(clean(repo__last_commit="2024-01-02"), GITHUB, today=TODAY)
    assert row(result, "저장소 상태")["state"] == "read"


def test_runtime_critical_dependency_needs_a_reader_but_dev_only_does_not():
    result = summarize(clean(deps__vulns=110, deps__high=41, deps__critical=1, deps__runtime_critical=1),
                       GITHUB, today=TODAY)
    deps = row(result, "의존성")
    assert deps["state"] == "read" and "110" in deps["numbers"]
    dev_only = summarize(clean(deps__vulns=5, deps__critical=1, deps__runtime_critical=0), GITHUB, today=TODAY)
    assert row(dev_only, "의존성")["state"] == "ok"
    no_lockfile = summarize(clean(deps__applies="아니오"), GITHUB, today=TODAY)
    assert row(no_lockfile, "의존성")["state"] == "na"
    failed = summarize(clean(deps__applies="확인 못함"), GITHUB, today=TODAY)
    assert row(failed, "의존성")["state"] == "unknown"


def test_data_out_signals_and_how_to_turn_them_off():
    result = summarize(clean(net__telemetry=["telemetry"], net__opt_out=["DO_NOT_TRACK"], net__signals=3),
                       GITHUB, today=TODAY)
    net = row(result, "외부 전송")
    assert net["state"] == "read" and "DO_NOT_TRACK" in net["text"]
    hosts_only = row(summarize(clean(net__hosts=["api.example.com"], net__signals=1), GITHUB, today=TODAY), "외부 전송")
    assert hosts_only["state"] == "read" and "외부 주소 1곳" in hosts_only["text"]
    assert "문서 링크" not in hosts_only["text"]
    tags = row(summarize(clean(net__tags=["OS.Network.Connection.Inbound.HTTP"]), GITHUB, today=TODAY), "외부 전송")
    assert tags["state"] == "read" and tags["tags"] == ["OS.Network.Connection.Inbound.HTTP"]
    cut = summarize(clean(net__truncated="예"), GITHUB, today=TODAY)
    assert row(cut, "외부 전송")["state"] == "unknown"
    told = clean(net__telemetry=["telemetry"])
    told["operator"] = {"data_out": "없음"}
    assert row(summarize(told, GITHUB, today=TODAY), "외부 전송")["state"] == "ok"


def test_partial_skill_scan_is_unknown():
    result = summarize(clean(scan__complete="아니오", scan__coverage=40.0), GITHUB, today=TODAY)
    assert row(result, "보안 검사")["state"] == "unknown" and result["level"] == "unknown"


def test_read_wins_over_unknown():
    evidence = clean(scan__recommendation="CAUTION", deps__applies="확인 못함")
    assert summarize(evidence, GITHUB, today=TODAY)["level"] == "read"


@pytest.mark.parametrize("evidence", [
    "repo", 3, [], {"repo": "x"}, {"repo": {"license": 5, "last_commit": "어제", "archived": ["예"]}},
    {"scan": {"applies": "예", "tool": "S", "code_critical": "많다", "code_high": True, "coverage": "x"}},
    {"deps": {"applies": "예", "vulns": None, "runtime_critical": "1"}},
    {"net": {"checked": "예", "telemetry": "telemetry", "opt_out": 3, "hosts": {"a": 1}, "signals": "x"}},
    {"operator": "예"}, {"repo": {"last_commit": date(2030, 1, 1)}}, {None: None},
])
@pytest.mark.parametrize("url", [GITHUB, "", None, 7])
def test_strange_input_never_raises(evidence, url):
    result = summarize(evidence, url)
    assert result["level"] in safety.LEVELS and isinstance(result["headline"], str)
    assert [r["name"] for r in result["rows"]] == NAMES
    for r in result["rows"]:
        assert r["state"] in safety.ROW_STATES and isinstance(r["text"], str) and isinstance(r["numbers"], str)


def test_labels_and_advice_cover_every_level():
    assert set(safety.LABELS) == set(safety.LEVELS) == set(safety.ADVICE)
    assert set(safety.STATE_LABELS) == set(safety.ROW_STATES)
    assert all("미검사" not in text for text in [*safety.LABELS.values(), *safety.ADVICE.values()])


# --- v0.6.1 Task 3: review fixes ---

def test_datetime_last_commit_is_read_as_its_date():
    from datetime import datetime, timezone
    result = summarize(clean(repo__last_commit=datetime(2026, 12, 1, 9, 30, tzinfo=timezone.utc)), GITHUB, today=TODAY)
    assert result["level"] == "ok" and row(result, "저장소 상태")["state"] == "ok"
    assert "마지막 갱신 2026-12-01" in row(result, "저장소 상태")["numbers"]
    stale = summarize(clean(repo__last_commit=datetime(2024, 1, 1, 0, 0)), GITHUB, today=TODAY)
    assert row(stale, "저장소 상태")["state"] == "read"


def test_open_advisories_count_wins_over_a_hand_edited_none():
    result = summarize(clean(repo__advisories="없음", repo__advisories_open=2), GITHUB, today=TODAY)
    assert row(result, "저장소 상태")["state"] == "read" and "보안 공지" in row(result, "저장소 상태")["text"]
    operator = clean(repo__advisories="없음", repo__advisories_open=2)
    operator["operator"] = {"advisories": "없음"}  # the operator read the advisories: their value wins
    assert row(summarize(operator, GITHUB, today=TODAY), "저장소 상태")["state"] == "ok"


# --- v0.6.1 final fix wave: the reader page never says more than the rules ---

def _meta_unread():
    evidence = clean()
    for key in ("archived", "advisories", "advisories_open", "meta_source", "meta_date"):
        del evidence["repo"][key]
    return evidence


def _mcp(**changes):
    evidence = clean(repo__kind="none", repo__skills=0, **changes)
    evidence["scan"] = {"applies": "예"}
    return evidence


def _not_skill():
    evidence = clean(repo__kind="none", repo__skills=0)
    evidence["scan"] = {"applies": "아니오"}
    return evidence


BASES = {
    "clean": clean, "mcp": _mcp, "not-skill": _not_skill, "meta-unread": _meta_unread,
    "mcp-hosts": lambda: _mcp(net__hosts=["registry.example.com"], net__signals=1),
    "findings": lambda: clean(scan__recommendation="CAUTION", scan__code_high=2),
    "partial": lambda: clean(scan__complete="아니오", scan__coverage=40.0),
    "runtime-critical": lambda: clean(deps__vulns=3, deps__critical=1, deps__runtime_critical=1),
    "unscored": lambda: clean(deps__vulns=3, deps__unscored=3),
    "no-lockfile": lambda: clean(deps__applies="아니오"),
    "stale": lambda: clean(repo__last_commit="2024-01-02"),
    "advisories": lambda: clean(repo__advisories="있음", repo__advisories_open=1),
    "archived": lambda: clean(repo__archived="예"),
}
OPERATORS = {
    "none": {}, "reviewed-ok": {"scan_reviewed": "예"}, "reviewed-bad": {"scan_reviewed": "아니오"},
    "op-critical": {"scan_code_critical": 1}, "op-high": {"scan_code_high": 2},
    "op-archived": {"archived": "예"}, "op-advisories": {"advisories": "있음"},
    "op-clear": {"archived": "아니오", "advisories": "없음", "scan_reviewed": "예"},
    "op-safe": {"scan_tool": "외부 검사기", "scan_date": TODAY, "scan_recommendation": "SAFE",
                "scan_code_critical": 0, "scan_code_high": 0},
    "op-caution": {"scan_tool": "외부 검사기", "scan_date": TODAY, "scan_recommendation": "CAUTION",
                   "scan_code_critical": 0, "scan_code_high": 0},
}


@pytest.mark.parametrize("operator", OPERATORS)
@pytest.mark.parametrize("base", BASES)
def test_summary_never_says_more_than_the_rules(base, operator):
    """Where the rules answer clean 아니오, the summary is never "문제 없음"; where a human review made it 예,
    the skill scan row says so."""
    from pathlib import Path

    from ax_radar import rules
    promote = rules.load_rules(Path(__file__).resolve().parents[1] / "rules" / "promote.yaml")
    evidence = BASES[base]()
    if OPERATORS[operator]:
        evidence["operator"] = dict(OPERATORS[operator])
    answer = rules.evaluate(promote, evidence, {"criteria": {}}, today=TODAY)["answers"].get("clean")
    result = summarize(evidence, GITHUB, today=TODAY)
    if answer and answer[0] == "아니오":
        assert result["level"] != "ok", (answer, result)
    if answer and answer[1] in ("clean-ok-reviewed", "clean-ok-reviewed-none",
                                      "clean-ok-reviewed-partial"):
        assert row(result, "보안 검사")["state"] == "ok", (answer, result)


# --- v0.6.2 Task 1: plain names, tags kept out of the sentence ---

PLAIN_REQUIRED = ["scan.complete", "scan.applies", "scan.code_high", "scan.code_critical", "scan.coverage", "scan.top",
                  "scan.recommendation", "deps.applies", "deps.runtime_critical", "deps.unscored", "deps.top",
                  "repo.kind", "repo.last_commit", "repo.license", "check.archived", "check.advisories",
                  "operator.scan_reviewed", "operator.scan_code_critical", "operator.scan_code_high",
                  "operator.scan_recommendation", "operator.scan_tool", "operator.scan_date", "operator.data_out",
                  "none", "skills", "marketplace", "DO_NOT_INSTALL", "CAUTION", "SAFE"]


def test_plain_names_cover_the_evidence_fields_and_values():
    for key in PLAIN_REQUIRED:
        assert safety.PLAIN.get(key), key
        assert safety.PLAIN[key] != key and "우리" not in safety.PLAIN[key]
    assert safety.plain("scan.complete") == "보안 검사를 끝까지 했나"
    assert safety.plain("none") == "스킬 폴더가 없는 저장소"
    assert safety.plain("marketplace") == "스킬 모음 저장소"
    assert safety.plain("skills") == "스킬 폴더가 있는 저장소"
    assert safety.plain("DO_NOT_INSTALL") == "설치하지 말 것"


def test_plain_gives_back_what_it_does_not_know_and_reads_field_equals_value():
    assert safety.plain("no.such.key") == "no.such.key" and safety.plain("") == ""
    assert safety.plain("repo.kind=none") == "스킬 폴더가 없는 저장소"
    assert safety.plain("repo.kind=unheard") == "repo.kind=unheard"


def test_data_out_sentence_leaves_the_tag_names_out_and_keeps_them_in_the_row():
    tags = ["AI.Library.GenerativeAI", "CloudServices.Code.CI.Microsoft.Azure"]
    net = row(summarize(clean(net__tags=tags, net__signals=2), GITHUB, today=TODAY), "외부 전송")
    assert net["state"] == "read" and net["tags"] == tags
    assert "AI.Library" not in net["text"] and "CloudServices" not in net["text"]
    assert "AI.Library" not in net["numbers"] and "분석기가 찾은 표시 2" in net["numbers"]
    assert row(summarize(clean(), GITHUB, today=TODAY), "외부 전송")["tags"] == []


def test_the_dependency_numbers_say_not_yet_rated_instead_of_no_score():
    result = summarize(clean(deps__vulns=5, deps__runtime_critical=0, deps__unscored=5), GITHUB, today=TODAY)
    assert "위험도가 아직 매겨지지 않은 취약점 5건" in row(result, "의존성")["numbers"]
    assert "점수 없는" not in row(result, "의존성")["numbers"]


# --- v0.6.2 Task 2: a partial scan a person reviewed ---

def test_a_partial_scan_with_a_human_review_shows_like_other_reviewed_scans():
    evidence = clean(scan__complete="아니오", scan__coverage=77.78, scan__recommendation="CAUTION", scan__code_high=1,
                     scan__partial_files=["SKILL.md"])
    evidence["operator"] = {"scan_reviewed": "예"}
    result = summarize(evidence, GITHUB, today=TODAY)
    scan = row(result, "보안 검사")
    assert scan["state"] == "ok" and "사람이 검토했다" in scan["text"] and "일부만" in scan["text"]
    assert result["level"] == "ok"
    evidence["operator"] = {}
    assert row(summarize(evidence, GITHUB, today=TODAY), "보안 검사")["state"] == "read"  # findings still need a reader
    quiet = clean(scan__complete="아니오", scan__coverage=77.78)
    assert row(summarize(quiet, GITHUB, today=TODAY), "보안 검사")["state"] == "unknown"
    assert safety.review_causes(quiet) == []


def test_a_review_that_found_a_real_problem_still_reads_for_a_partial_scan():
    evidence = clean(scan__complete="아니오", scan__coverage=40.0)
    evidence["operator"] = {"scan_reviewed": "아니오"}
    assert row(summarize(evidence, GITHUB, today=TODAY), "보안 검사")["state"] == "read"
