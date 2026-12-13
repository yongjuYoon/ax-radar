from datetime import date

import pytest

from ax_radar import safety
from ax_radar.safety import summarize

TODAY = date(2026, 12, 13)
GITHUB = "https://github.com/owner/tool"
NAMES = ["저장소 상태", "스킬 검사", "의존성", "외부 전송"]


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
    scan = row(result, "스킬 검사")
    assert scan["state"] == "read" and "2" in scan["numbers"] and "12" in scan["numbers"]
    assert "스킬 검사" in result["headline"]


def test_not_a_skill_repository_is_not_applicable_not_unchecked():
    evidence = clean(repo__kind="none", repo__skills=0)
    evidence["scan"] = {"applies": "예"}
    result = summarize(evidence, GITHUB, today=TODAY)
    scan = row(result, "스킬 검사")
    assert scan["state"] == "na" and "해당 없음" in scan["text"] and "스킬 폴더가 없다" in scan["text"]
    assert "미검사" not in str(result)
    assert result["level"] == "ok"
    evidence["scan"] = {"applies": "아니오"}
    assert row(summarize(evidence, GITHUB, today=TODAY), "스킬 검사")["state"] == "na"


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
    hosts_only = summarize(clean(net__hosts=["docs.example.com"], net__signals=1), GITHUB, today=TODAY)
    assert row(hosts_only, "외부 전송")["state"] == "ok"
    cut = summarize(clean(net__truncated="예"), GITHUB, today=TODAY)
    assert row(cut, "외부 전송")["state"] == "unknown"
    told = clean(net__telemetry=["telemetry"])
    told["operator"] = {"data_out": "없음"}
    assert row(summarize(told, GITHUB, today=TODAY), "외부 전송")["state"] == "ok"


def test_partial_skill_scan_is_unknown():
    result = summarize(clean(scan__complete="아니오", scan__coverage=40.0), GITHUB, today=TODAY)
    assert row(result, "스킬 검사")["state"] == "unknown" and result["level"] == "unknown"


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
