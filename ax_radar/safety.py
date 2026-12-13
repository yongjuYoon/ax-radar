"""The "안전 점검" summary of one card, built from its evidence file in plain words.

The reader page and the operator page both use `summarize`. It never raises: a hand-edited or half-written evidence
file gives "확인 못 함" for the parts it cannot read. Operator values (`operator.*`) win over values read
automatically (`repo.*`), as in the rules.
"""
import re
from datetime import date, datetime

LEVELS = ("ok", "read", "unknown", "none")
ROW_STATES = ("ok", "read", "unknown", "na")
ROW_NAMES = ("저장소 상태", "스킬 검사", "의존성", "외부 전송")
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


def _row(name: str, state: str, text: str, numbers: str = "") -> dict:
    return {"name": name, "state": state, "text": text, "numbers": numbers}


def _repo_row(repo: dict, operator: dict, today: date) -> dict:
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
        reason = _plain(repo.get("meta_error"))
        text = "보관 여부와 보안 공지를 아직 읽지 못했다." + (f" 이유: {reason}." if reason else "")
        return _row(name, "unknown", text, numbers)
    if not license_ or license_ == "확인 못함" or last is None:
        return _row(name, "unknown", "라이선스나 마지막 갱신 날짜를 확인하지 못했다.", numbers)
    return _row(name, "ok", "관리되고 있고, 고쳐지지 않은 보안 공지가 없다.", numbers)


def _scan_row(scan: dict, repo: dict, operator: dict) -> dict:
    name = ROW_NAMES[1]
    if operator.get("scan_recommendation") in RECOMMENDATION_TEXT:
        recommendation = operator["scan_recommendation"]
        critical, high = _count(operator.get("scan_code_critical")), _count(operator.get("scan_code_high"))
        tool = _plain(operator.get("scan_tool"))
        numbers = " · ".join(n for n in (f"검사 도구 {tool}" if tool else "",
                                         f"권고 {RECOMMENDATION_TEXT[recommendation]}",
                                         f"실행 코드 치명 {critical}" if critical is not None else "",
                                         f"높음 {high}" if high is not None else "") if n)
        if recommendation != "SAFE" or critical or high:
            return _row(name, "read", "다른 곳에서 한 보안 검사에서 지적이 나왔다(운영자가 적었다).", numbers)
        return _row(name, "ok", "다른 곳에서 한 보안 검사에서 지적이 없었다(운영자가 적었다).", numbers)
    applies, kind = scan.get("applies"), repo.get("kind")
    tool = _plain(scan.get("tool"))
    if applies == "아니오" or (kind == "none" and not tool and applies in ("예", None)):
        text = "해당 없음(스킬 폴더가 없다). 스킬 검사기는 SKILL.md가 든 폴더만 검사한다."
        if applies == "예":
            text += " MCP 서버나 플러그인이면 코드 검사는 따로 해야 한다."
        return _row(name, "na", text)
    if not tool:
        if kind in SKILL_KINDS:
            return _row(name, "unknown", "스킬 폴더가 있는데 검사 결과가 없다. 검사기가 없거나 검사가 실패했다.")
        return _row(name, "unknown", "스킬 검사를 하지 못했다.")
    recommendation = _plain(scan.get("recommendation"))
    critical, high = _count(scan.get("code_critical")), _count(scan.get("code_high"))
    docs = _count(scan.get("docs_high"))
    coverage = scan.get("coverage")
    coverage = coverage if isinstance(coverage, (int, float)) and not isinstance(coverage, bool) else None
    numbers = " · ".join(n for n in (
        f"권고 {RECOMMENDATION_TEXT.get(recommendation, recommendation)}" if recommendation else "",
        f"실행 코드 치명 {critical}" if critical is not None else "", f"높음 {high}" if high is not None else "",
        f"문서 높음 {docs}" if docs is not None else "", f"검사 범위 {coverage:g}%" if coverage is not None else "") if n)
    reviewed = " 운영자가 지적을 읽고 검토했다." if operator.get("scan_reviewed") == "예" else ""
    if recommendation in ("CAUTION", "DO_NOT_INSTALL") or critical or high:
        return _row(name, "read", "스킬 검사기가 지적한 것이 있다. 지적이 실제 문제인지 사람이 읽어야 한다." + reviewed,
                    numbers)
    if scan.get("complete") != "예" or recommendation != "SAFE":
        return _row(name, "unknown", "검사를 끝까지 하지 못해 일부만 봤다. 나머지는 보지 못했다.", numbers)
    return _row(name, "ok", "스킬 검사기가 끝까지 검사했고 지적이 없다.", numbers)


def _deps_row(deps: dict) -> dict:
    name = ROW_NAMES[2]
    applies = deps.get("applies")
    if applies == "아니오":
        return _row(name, "na", "해당 없음(설치할 부품 목록인 잠금 파일이 없다).")
    vulns, runtime = _count(deps.get("vulns")), _count(deps.get("runtime_critical"))
    if applies != "예" or vulns is None or runtime is None:
        return _row(name, "unknown", "의존성(이 도구가 가져다 쓰는 부품)의 알려진 취약점을 조회하지 못했다.")
    critical, high = _count(deps.get("critical")), _count(deps.get("high"))
    numbers = (f"알려진 취약점 {vulns}건" + (f"(치명 {critical}, 높음 {high})" if critical is not None and high is not None
                                       else "") + f" · 실행에 쓰는 부품의 치명 {runtime}건")
    if runtime:
        return _row(name, "read", "실행에 쓰는 부품에 치명 취약점(이미 공개된 보안 구멍)이 있다. "
                                  "고친 버전이 나왔는지 본다.", numbers)
    if vulns:
        return _row(name, "ok", "알려진 취약점이 있지만 실행에 쓰는 부품의 치명 취약점은 없다. "
                                "대부분 개발할 때만 쓰는 부품일 수 있다.", numbers)
    return _row(name, "ok", "알려진 취약점이 없다.", numbers)


def _net_row(net: dict, operator: dict) -> dict:
    name = ROW_NAMES[3]
    telemetry, models = _words(net.get("telemetry")), _words(net.get("model_hosts"))
    sdks, hosts, opt_out = _words(net.get("model_sdks")), _words(net.get("hosts")), _words(net.get("opt_out"))
    signals = _count(net.get("signals"))
    numbers = " · ".join(n for n in (f"신호 {signals}개" if signals is not None else "",
                                     f"사용 통계 {len(telemetry)}" if telemetry else "",
                                     f"외부 AI 주소 {len(models)}" if models else "",
                                     f"AI 연결 부품 {len(sdks)}" if sdks else "",
                                     f"코드에 적힌 외부 주소 {len(hosts)}" if hosts else "") if n)
    if operator.get("data_out") == "있음":
        return _row(name, "read", "운영자가 확인했다: 쓰면 자료가 밖으로 나간다. 무엇이 나가는지 읽고 쓴다.", numbers)
    if operator.get("data_out") == "없음":
        return _row(name, "ok", "운영자가 확인했다: 사내 자료가 밖으로 나가지 않는다.", numbers)
    if net.get("checked") != "예":
        return _row(name, "unknown", "밖으로 자료를 보내는 코드가 있는지 점검하지 못했다.", numbers)
    found = []
    if telemetry:
        found.append("사용 통계를 보내는 코드가 있다.")
    if models or sdks:
        shown = ", ".join((models or sdks)[:2])
        found.append(f"외부 AI 서비스({shown})에 접속하는 코드가 있다.")
    if found:
        off = (f" 끄는 방법: {', '.join(opt_out[:3])}." if opt_out else " 끄는 방법은 찾지 못했다.")
        return _row(name, "read", " ".join(found) + off, numbers)
    if net.get("truncated") == "예":
        return _row(name, "unknown", "파일이 많아 점검이 중간에 멈췄다. 신호가 없다는 뜻이 아니다.", numbers)
    text = "사용 통계나 외부 AI 서비스로 보내는 코드를 찾지 못했다."
    if hosts:
        text += f" 코드에 적힌 외부 주소 {len(hosts)}곳은 문서 링크일 수 있다."
    return _row(name, "ok", text, numbers)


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
        rows = [_repo_row(repo, operator, today), _scan_row(_part(evidence, "scan"), repo, operator),
                _deps_row(_part(evidence, "deps")), _net_row(_part(evidence, "net"), operator)]
        states = {row["state"] for row in rows}
        level = next((state for state in ("read", "unknown", "ok") if state in states), "none")
        return {"level": level, "headline": _headline(level, rows) if level != "none" else NOT_GITHUB, "rows": rows}
    except Exception:  # a broken file must never break a screen
        return {"level": "unknown", "headline": "근거 파일을 읽지 못했다",
                "rows": [_row(name, "unknown", "근거 파일을 읽지 못했다.") for name in ROW_NAMES]}
