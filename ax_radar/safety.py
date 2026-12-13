"""The "안전 점검" summary of one card, built from its evidence file in plain words.

The reader page and the operator page both use `summarize`. It never raises: a hand-edited or half-written evidence
file gives "확인 못 함" for the parts it cannot read. Operator values (`operator.*`) win over values read
automatically (`repo.*`), as in the rules.
"""
import re
from datetime import date, datetime

LEVELS = ("ok", "read", "unknown", "none")
ROW_STATES = ("ok", "read", "unknown", "na")
ROW_NAMES = ("저장소 상태", "보안 검사", "의존성", "외부 전송")
LABELS = {"ok": "문제 없음", "read": "사람이 읽어야 함", "unknown": "확인 못 함", "none": "점검 대상 아님"}
# What the reader does next, one sentence per level (shown under the headline).
ADVICE = {"ok": "써 봐도 된다. 다만 자동 점검이 안전을 보증하지는 않는다.",
          "read": "쓰기 전에 아래 점검 항목을 읽고, 애매하면 담당자에게 묻는다.",
          "unknown": "확인되기 전에는 사내 자료가 든 PC에서 쓰지 않는다.",
          "none": "서비스의 개인정보와 데이터 안내를 직접 읽고 쓴다."}
STATE_LABELS = {"ok": "문제 없음", "read": "읽어 볼 것", "unknown": "확인 못 함", "na": "해당 없음"}
# What the automatic checks cannot see, so that passing is not read as a guarantee.
LIMITS = ("자동 점검은 저장소의 파일을 읽어 보는 것이다. 실행해 봐야 아는 동작, 사내 환경의 설정, "
          "서비스 쪽에서 일어나는 일은 보지 못한다.")
NOT_GITHUB = "GitHub 저장소가 아니라 자동 점검 대상이 아니다"
NOT_YET = "아직 자동 점검을 하지 않았다"
STALE_DAYS = 365
GITHUB = re.compile(r"https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")
RECOMMENDATION_TEXT = {"SAFE": "설치해도 됨", "CAUTION": "주의", "DO_NOT_INSTALL": "설치하지 말 것"}
SKILL_KINDS = ("skills", "plugin", "marketplace")
SECTIONS = ("repo", "scan", "deps", "net", "operator")
# Plain Korean names for evidence fields (`section.field`, as the rules and the operator page name them) and for the
# values that are identifiers (`none`, `DO_NOT_INSTALL`). Both pages use them wherever a field or a value would
# otherwise show as an identifier. Labels follow the operator page's own. `plain` looks a value up by its bare
# name, or as `field=value` (`repo.kind=none`), and gives the key back unchanged when the table has nothing.
PLAIN = {
    "repo.kind": "저장소 형태", "repo.last_commit": "마지막 커밋", "repo.license": "라이선스",
    "repo.collected": "수집한 날", "repo.skills": "SKILL.md 폴더", "repo.archived": "보관 여부",
    "repo.advisories": "보안 공지", "repo.advisories_open": "고쳐지지 않은 보안 공지 수",
    "repo.meta_source": "보관·보안 공지를 읽은 곳", "repo.meta_date": "보관·보안 공지를 읽은 날",
    "repo.meta_error": "보관·보안 공지를 자동으로 읽지 못한 이유",
    "scan.applies": "보안 검사 대상인가", "scan.complete": "보안 검사를 끝까지 했나",
    "scan.tool": "보안 검사 도구", "scan.date": "보안 검사를 한 날",
    "scan.code_critical": "실행 코드의 치명(CRITICAL) 지적 수", "scan.code_high": "실행 코드의 높음(HIGH) 지적 수",
    "scan.dependency_critical": "보안 검사가 센 의존성의 치명(CRITICAL) 지적 수",
    "scan.docs_high": "문서의 높음(HIGH) 이상 지적 수",
    "scan.coverage": "검사 범위(%)", "scan.top": "실행 코드 주요 지적",
    "scan.partial_files": "검사기가 다 보지 못한 파일", "scan.recommendation": "검사 권고",
    "deps.applies": "의존성 검사 대상인가", "deps.runtime_critical": "실행에 쓰는 부품의 치명 취약점 수",
    "deps.unscored": "실행에 쓰는 부품의 위험도가 아직 매겨지지 않은 취약점 수", "deps.top": "의존성 주요 취약점",
    "net.checked": "외부 전송 점검을 했나", "net.signals": "외부 전송 신호 수", "net.truncated": "외부 전송 점검이 중간에 멈췄나",
    "net.telemetry": "사용 통계 도구", "net.model_hosts": "외부 모델 API", "net.model_sdks": "모델 SDK",
    "net.hosts": "외부 주소", "net.tags": "분석기가 찾은 표시",
    "check.archived": "보관 처리됐나", "check.advisories": "고쳐지지 않은 보안 공지가 있나",
    "card.trial.verified": "카드에 적힌 실제로 돌려 본 기록",
    "operator.archived": "보관 여부", "operator.advisories": "보안 공지", "operator.data_out": "자료가 밖으로 나가나",
    "operator.source_link": "출처", "operator.scan_reviewed": "보안 검토(사람)", "operator.scan_review_note": "검토 메모",
    "operator.scan_tool": "다른 곳에서 한 보안 검사", "operator.scan_date": "그 검사를 한 날",
    "operator.scan_recommendation": "그 검사의 권고", "operator.scan_code_critical": "그 검사의 실행 코드 치명 지적 수",
    "operator.scan_code_high": "그 검사의 실행 코드 높음 지적 수", "operator.date": "운영자가 적은 날",
    "none": "스킬 폴더가 없는 저장소", "skills": "스킬 폴더가 있는 저장소", "plugin": "플러그인 저장소",
    "marketplace": "스킬 모음 저장소",
    "SAFE": RECOMMENDATION_TEXT["SAFE"], "CAUTION": RECOMMENDATION_TEXT["CAUTION"],
    "DO_NOT_INSTALL": RECOMMENDATION_TEXT["DO_NOT_INSTALL"],
}


def plain(key: str) -> str:
    """The plain name of an evidence field or value; `key` itself when the table has none."""
    if key in PLAIN:
        return PLAIN[key]
    _, equals, value = key.partition("=")
    return PLAIN.get(value, key) if equals else key


def _part(evidence: dict, name: str) -> dict:
    value = evidence.get(name)
    return value if isinstance(value, dict) else {}


def _count(value: object) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else None


def _words(value: object) -> list[str]:
    return [str(item) for item in value if isinstance(item, (str, int))] if isinstance(value, list) else []


def _plain(value: object) -> str:
    return str(value) if isinstance(value, (str, int, float, date)) and not isinstance(value, bool) else ""


def _day(value: object) -> date | None:
    if isinstance(value, datetime):  # a YAML timestamp; datetime is a date subclass but cannot be subtracted from one
        return value.date()
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value)[:10]) if isinstance(value, str) else None
    except ValueError:
        return None


def _pick(operator: dict, repo: dict, name: str, allowed: tuple[str, ...]) -> str | None:
    for source in (operator, repo):
        if source.get(name) in allowed:
            return source[name]
    return None


def _row(name: str, state: str, text: str, numbers: str = "", tags: list[str] | None = None) -> dict:
    """`tags` are the code analyser's marks, kept out of the sentence; the pages fold them away."""
    return {"name": name, "state": state, "text": text, "numbers": numbers, "tags": tags or []}


def meta_unknown_text(repo: dict) -> str:
    """Why the archive flag and the security advisories are not known yet (shared with the operator page)."""
    reason = _plain(repo.get("meta_error"))
    return "보관 여부와 고쳐지지 않은 보안 공지를 아직 읽지 못했다." + (f" 이유: {reason}." if reason else "")


def repo_row(repo: dict, operator: dict, today: date) -> dict:
    name = ROW_NAMES[0]
    license_ = _plain(repo.get("license"))
    last = _day(repo.get("last_commit"))
    archived = _pick(operator, repo, "archived", ("예", "아니오"))
    advisories = _pick(operator, repo, "advisories", ("없음", "있음"))
    open_count = _count(repo.get("advisories_open"))
    if open_count and operator.get("advisories") is None:  # a hand-edited 없음 beside a count: the count wins
        advisories = "있음"
    numbers = [f"라이선스 {license_}" if license_ else "", f"마지막 갱신 {last.isoformat()}" if last else "",
               f"보관 {archived}" if archived else "",
               (f"보안 공지 {open_count}건" if open_count is not None and operator.get("advisories") is None
                else f"보안 공지 {advisories}" if advisories else "")]
    numbers = " · ".join(n for n in numbers if n)
    if archived == "예":
        return _row(name, "read", "저장소가 보관(만든 쪽이 더 이상 고치지 않는 읽기 전용 상태) 처리됐다. "
                                  "문제가 생겨도 고쳐지지 않으니 새로 들이지 않는다.", numbers)
    if advisories == "있음":
        return _row(name, "read", "고쳐지지 않은 보안 공지가 있다. 공지를 읽고 쓰려는 버전이 해당하는지 본다.", numbers)
    if last and (today - last).days > STALE_DAYS:
        return _row(name, "read", "1년 넘게 갱신이 없다. 관리가 멈췄을 수 있다.", numbers)
    if archived is None or advisories is None:
        return _row(name, "unknown", meta_unknown_text(repo), numbers)
    if not license_ or license_ == "확인 못함" or last is None:
        return _row(name, "unknown", "라이선스나 마지막 갱신 날짜를 확인하지 못했다.", numbers)
    return _row(name, "ok", "관리되고 있고, 고쳐지지 않은 보안 공지가 없다.", numbers)


def _scan_numbers(scan: dict, operator: dict) -> str:
    if any(operator.get(key) is not None for key in ("scan_recommendation", "scan_code_critical", "scan_code_high")):
        recommendation = operator.get("scan_recommendation")
        critical, high = _count(operator.get("scan_code_critical")), _count(operator.get("scan_code_high"))
        tool = _plain(operator.get("scan_tool"))
        return " · ".join(n for n in (f"검사 도구 {tool}" if tool else "",
                                      f"권고 {RECOMMENDATION_TEXT[recommendation]}"
                                      if recommendation in RECOMMENDATION_TEXT else "",
                                      f"실행 코드 치명 {critical}" if critical is not None else "",
                                      f"높음 {high}" if high is not None else "") if n)
    recommendation = _plain(scan.get("recommendation"))
    critical, high = _count(scan.get("code_critical")), _count(scan.get("code_high"))
    docs = _count(scan.get("docs_high"))
    coverage = scan.get("coverage")
    coverage = coverage if isinstance(coverage, (int, float)) and not isinstance(coverage, bool) else None
    return " · ".join(n for n in (
        f"권고 {RECOMMENDATION_TEXT.get(recommendation, recommendation)}" if recommendation else "",
        f"실행 코드 치명 {critical}" if critical is not None else "", f"높음 {high}" if high is not None else "",
        f"문서 높음 {docs}" if docs is not None else "", f"검사 범위 {coverage:g}%" if coverage is not None else "") if n)


def scan_row(scan: dict, repo: dict, operator: dict) -> dict:
    """The skill scan row. What a person decided (`operator.*`) comes first, as in the rules: their findings or a
    review that found a real problem give read, a review that found none gives ok."""
    name = ROW_NAMES[1]
    numbers = _scan_numbers(scan, operator)
    reviewed, kind = operator.get("scan_reviewed"), repo.get("kind")
    if _count(operator.get("scan_code_critical")) or _count(operator.get("scan_code_high")):
        return _row(name, "read", "다른 곳에서 한 보안 검사에서 실행 코드 지적이 나왔다(운영자가 적었다).", numbers)
    if reviewed == "아니오":
        return _row(name, "read", "운영자가 보안 검사 지적과 코드를 읽고 실제 문제라고 봤다.", numbers)
    partial_reviewed = reviewed == "예" and scan.get("complete") == "아니오"  # as the rules do
    if reviewed == "예" and (kind == "none" or scan.get("complete") == "예" or partial_reviewed):
        if kind == "none":
            return _row(name, "ok", "보안 검사(SkillSpector)가 볼 것이 없는 저장소를 사람이 검토했다"
                                    "(의존성, 외부 전송, 분석기가 찾은 표시를 읽고 문제없다고 봤다).", numbers)
        if scan.get("complete") != "예":
            return _row(name, "ok", "보안 검사(SkillSpector)가 일부만 본 저장소를 사람이 검토했다(검사기가 다 보지 못한 파일과 지적을 "
                                    "읽고 문제없다고 봤다).", numbers)
        return _row(name, "ok", "보안 검사의 지적을 사람이 검토했다(읽고 문제없다고 봤다).", numbers)
    recommendation = operator.get("scan_recommendation")
    if recommendation in RECOMMENDATION_TEXT:
        if recommendation != "SAFE":
            return _row(name, "read", "다른 곳에서 한 보안 검사에서 지적이 나왔다(운영자가 적었다).", numbers)
        return _row(name, "ok", "다른 곳에서 한 보안 검사에서 지적이 없었다(운영자가 적었다).", numbers)
    applies = scan.get("applies")
    tool = _plain(scan.get("tool"))
    if applies == "아니오":
        return _row(name, "na", "해당 없음(스킬 폴더가 없다). 보안 검사(SkillSpector)는 SKILL.md가 든 폴더만 검사한다.")
    if kind == "none" and not tool:
        return _row(name, "unknown", "보안 검사를 하지 않았다. 보안 검사(SkillSpector)는 SKILL.md가 든 폴더만 검사하는데, "
                                     "이 저장소(MCP 서버나 플러그인 등)에는 그런 폴더가 없다. 사람이 검토해야 한다.")
    if not tool:
        if kind in SKILL_KINDS:
            return _row(name, "unknown", "스킬 폴더가 있는데 검사 결과가 없다. 검사기가 없거나 검사가 실패했다.")
        return _row(name, "unknown", "보안 검사를 하지 못했다.")
    recommendation = _plain(scan.get("recommendation"))
    critical, high = _count(scan.get("code_critical")), _count(scan.get("code_high"))
    if recommendation in ("CAUTION", "DO_NOT_INSTALL") or critical or high:
        return _row(name, "read", "보안 검사가 지적한 것이 있다. 지적이 실제 문제인지 사람이 읽어야 한다.", numbers)
    if scan.get("complete") != "예" or recommendation != "SAFE":
        return _row(name, "unknown", "검사를 끝까지 하지 못해 일부만 봤다. 나머지는 보지 못했다.", numbers)
    return _row(name, "ok", "보안 검사가 끝까지 검사했고 지적이 없다.", numbers)


DEPS_UNKNOWN = "의존성(이 도구가 가져다 쓰는 부품)의 알려진 취약점을 조회하지 못했다."


def deps_row(deps: dict, operator: dict) -> dict:
    """The dependency row. A person's security review (`operator.scan_reviewed` 예) covers the runtime findings,
    as in the rules; it does not stand in for a check that never ran."""
    name = ROW_NAMES[2]
    applies = deps.get("applies")
    if applies == "아니오":
        return _row(name, "na", "해당 없음(설치할 부품 목록인 잠금 파일이 없다).")
    vulns, runtime = _count(deps.get("vulns")), _count(deps.get("runtime_critical"))
    if applies != "예" or vulns is None or runtime is None:
        return _row(name, "unknown", DEPS_UNKNOWN)
    critical, high, unscored = _count(deps.get("critical")), _count(deps.get("high")), _count(deps.get("unscored")) or 0
    numbers = (f"알려진 취약점 {vulns}건" + (f"(치명 {critical}, 높음 {high})" if critical is not None and high is not None
                                       else "") + f" · 실행에 쓰는 부품의 치명 {runtime}건"
               + (f" · 실행에 쓰는 부품의 위험도가 아직 매겨지지 않은 취약점 {unscored}건" if unscored else ""))
    if (runtime or unscored) and operator.get("scan_reviewed") == "예":
        return _row(name, "ok", "실행에 쓰는 부품의 취약점을 사람이 검토했다(읽고 문제없다고 봤다).", numbers)
    found = []
    if runtime:
        found.append(f"실행에 쓰는 부품에 치명 취약점(이미 공개된 보안 구멍) {runtime}건이 있다.")
    if unscored:
        found.append(f"실행에 쓰는 부품에 위험도가 아직 매겨지지 않은 취약점 {unscored}건이 있다(치명일 수도 있다).")
    if found:
        return _row(name, "read", " ".join(found) + " 고친 버전이 나왔는지 본다.", numbers)
    if vulns:
        return _row(name, "ok", "알려진 취약점이 있지만 실행에 쓰는 부품의 치명 취약점은 없다. "
                                "대부분 개발할 때만 쓰는 부품일 수 있다.", numbers)
    return _row(name, "ok", "알려진 취약점이 없다.", numbers)


def net_row(net: dict, operator: dict) -> dict:
    """The data-out row. Any signal the rules count (addresses, telemetry, AI services, network tags) needs a
    reader; only a finished check with none of them is ok."""
    name = ROW_NAMES[3]
    telemetry, models = _words(net.get("telemetry")), _words(net.get("model_hosts"))
    sdks, hosts, opt_out = _words(net.get("model_sdks")), _words(net.get("hosts")), _words(net.get("opt_out"))
    tags = _words(net.get("tags"))
    signals = _count(net.get("signals"))
    numbers = " · ".join(n for n in (f"신호 {signals}개" if signals is not None else "",
                                     f"사용 통계 {len(telemetry)}" if telemetry else "",
                                     f"외부 AI 주소 {len(models)}" if models else "",
                                     f"AI 연결 부품 {len(sdks)}" if sdks else "",
                                     f"코드에 적힌 외부 주소 {len(hosts)}" if hosts else "",
                                     f"분석기가 찾은 표시 {len(tags)}개" if tags else "") if n)
    if operator.get("data_out") == "있음":
        return _row(name, "read", "운영자가 확인했다: 쓰면 자료가 밖으로 나간다. 무엇이 나가는지 읽고 쓴다.", numbers, tags)
    if operator.get("data_out") == "없음":
        return _row(name, "ok", "운영자가 확인했다: 사내 자료가 밖으로 나가지 않는다.", numbers, tags)
    if net.get("checked") != "예":
        return _row(name, "unknown", "밖으로 자료를 보내는 코드가 있는지 점검하지 못했다.", numbers, tags)
    found = []
    if telemetry:
        found.append("사용 통계를 보내는 코드가 있다.")
    if models or sdks:
        shown = ", ".join((models or sdks)[:2])
        found.append(f"외부 AI 서비스({shown})에 접속하는 코드가 있다.")
    if hosts:
        found.append(f"코드에 외부 주소 {len(hosts)}곳({', '.join(hosts[:2])})이 적혀 있다.")
    if tags:
        found.append("코드 분석기가 외부 연결, AI 사용, 클라우드 서비스로 보이는 부분도 찾았다.")
    if not found and signals:
        found.append(f"밖으로 나가는 신호 {signals}개를 찾았다.")
    if found:
        off = ""
        if telemetry or models or sdks:
            off = f" 끄는 방법: {', '.join(opt_out[:3])}." if opt_out else " 끄는 방법은 찾지 못했다."
        return _row(name, "read", " ".join(found) + " 무엇을 보내는지 사람이 본다." + off, numbers, tags)
    if net.get("truncated") == "예":
        return _row(name, "unknown", "파일이 많아 점검이 중간에 멈췄다. 신호가 없다는 뜻이 아니다.", numbers, tags)
    return _row(name, "ok", "외부 주소, 사용 통계, 외부 AI 서비스로 보내는 코드를 찾지 못했다.", numbers, tags)


def review_causes(evidence: dict) -> list[str]:
    """What a person's security review (`operator.scan_reviewed`) would cover, as the row sentences shown
    without that review: skill scan findings, an MCP server or plugin nobody checked, runtime dependency findings."""
    repo, scan, deps = _part(evidence, "repo"), _part(evidence, "scan"), _part(evidence, "deps")
    operator = {key: value for key, value in _part(evidence, "operator").items() if key != "scan_reviewed"}
    causes = []
    scan_part = scan_row(scan, repo, operator)
    if scan_part["state"] == "read" or (scan_part["state"] == "unknown" and repo.get("kind") == "none"):
        causes.append(scan_part["text"])
    deps_part = deps_row(deps, operator)
    if deps_part["state"] == "read":
        causes.append(deps_part["text"])
    return causes


def _headline(level: str, rows: list[dict]) -> str:
    names = ", ".join(row["name"] for row in rows if row["state"] == level)
    if level == "read":
        return f"{names}에서 사람이 읽어 볼 것이 나왔다"
    if level == "unknown":
        return f"확인하지 못한 항목이 있다: {names}"
    return "자동 점검에서 걸린 것이 없다"


def _empty(url: object) -> dict:
    github = isinstance(url, str) and GITHUB.match(url) is not None
    level, text = ("unknown", NOT_YET) if github else ("none", NOT_GITHUB)
    return {"level": level, "headline": text,
            "rows": [_row(name, "unknown" if github else "na", text + ".") for name in ROW_NAMES]}


def summarize(evidence: object, url: str, today: date | None = None) -> dict:
    """`{"level", "headline", "rows"}` for one card; rows always hold the four checks in `ROW_NAMES` order."""
    try:
        if not isinstance(evidence, dict) or not any(isinstance(evidence.get(name), dict) for name in SECTIONS):
            return _empty(url)
        today = today or date.today()
        repo, operator = _part(evidence, "repo"), _part(evidence, "operator")
        rows = [repo_row(repo, operator, today), scan_row(_part(evidence, "scan"), repo, operator),
                deps_row(_part(evidence, "deps"), operator), net_row(_part(evidence, "net"), operator)]
        states = {row["state"] for row in rows}
        level = next((state for state in ("read", "unknown", "ok") if state in states), "none")
        return {"level": level, "headline": _headline(level, rows) if level != "none" else NOT_GITHUB, "rows": rows}
    except Exception:  # a broken file must never break a screen
        return {"level": "unknown", "headline": "근거 파일을 읽지 못했다",
                "rows": [_row(name, "unknown", "근거 파일을 읽지 못했다.") for name in ROW_NAMES]}
