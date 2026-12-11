"""Load and check radar.yaml, and render it as the RADAR.md verdict list."""
from datetime import date
from pathlib import Path

import yaml

from ax_radar.rubric import CRITERIA, RULE_CONDITIONS, VERDICT_INFO, check_criteria, decide
from ax_radar.vocab import TAGS, VERDICTS

STALE_DAYS = 180
KNOWN_KEYS = {"name", "url", "what", "tags", "install", "criteria", "verdict", "reason", "judged_by", "checked", "week"}
JUDGES = ("AI", "사람")
INSTALL = ("필요", "불필요")


def md_cell(value: object) -> str:
    text = str(value).replace("|", "\\|").replace("<", "&lt;").replace("![", "!&#91;")
    return text.replace("\r\n", " ").replace("\n", " ").replace("\r", " ").strip()


def md_link(text: str, url: str) -> str:
    if url.startswith("//") or (":" in url and not url.startswith(("http://", "https://"))):
        return md_cell(text)
    label = md_cell(text).replace("[", "\\[").replace("]", "\\]")
    target = url.replace(" ", "%20").replace("(", "%28").replace(")", "%29").replace("|", "%7C")
    return f"[{label}]({target})"


def _text(raw: dict, key: str) -> str:
    value = raw.get(key)
    return value.strip() if isinstance(value, str) else ""


def _parse_checked(value: object) -> date | None:
    if isinstance(value, date):
        return value
    if isinstance(value, str) and len(value) == 10:
        try:
            return date.fromisoformat(value)
        except ValueError:
            return None
    return None


def check_entries(data: object) -> tuple[list[dict], list[str]]:
    """Check a parsed radar.yaml; return (entries, problems)."""
    if not isinstance(data, list):
        return [], ["radar.yaml: 최상위는 목록이어야 함"]
    problems: list[str] = []
    entries: list[dict] = []
    seen: set[str] = set()
    for number, raw in enumerate(data, start=1):
        raw = raw if isinstance(raw, dict) else {}
        name = _text(raw, "name")
        label = f"{number}번 ({name or '이름 없음'})"

        def problem(field: str, message: str) -> None:
            problems.append(f"{label}: {field}: {message}")

        if not name:
            problem("name", "비어 있음")
        elif name.casefold() in seen:
            problem("name", "이름이 중복됨")
        seen.add(name.casefold())
        url = _text(raw, "url")
        if not url.startswith(("http://", "https://")):
            problem("url", "http:// 또는 https://로 시작해야 함")
        what = _text(raw, "what")
        if not what:
            problem("what", "비어 있음")
        verdict = raw.get("verdict")
        if verdict not in VERDICTS:
            problem("verdict", f"{', '.join(VERDICTS)} 중 하나여야 함")
        reason = _text(raw, "reason")
        if not reason:
            problem("reason", "비어 있음")
        tags = raw.get("tags")
        if not isinstance(tags, list) or not tags or any(tag not in TAGS for tag in tags):
            problem("tags", f"{', '.join(TAGS)} 중에서 하나 이상 골라야 함")
        checked = _parse_checked(raw.get("checked"))
        if checked is None:
            problem("checked", "YYYY-MM-DD 날짜여야 함")
        install = raw.get("install")
        if install is not None and install not in INSTALL:
            problem("install", f"{', '.join(INSTALL)} 중 하나여야 함")
        week = raw.get("week")
        if week is not None:
            from ax_radar.issue import week_range  # local import: issue imports render
            try:
                week_range(week if isinstance(week, str) else "")
            except ValueError:
                problem("week", "주차 형식이 잘못됨 (예: 2026-W50)")
        judged_by = raw.get("judged_by")
        if judged_by not in JUDGES:
            problem("judged_by", f"{', '.join(JUDGES)} 중 하나여야 함")
        criteria = raw.get("criteria")
        rule, rule_text = None, ""
        if judged_by == "AI" or criteria is not None:
            criteria_problems = check_criteria(criteria)
            for message in criteria_problems:
                problem("criteria", message)
            if not criteria_problems:
                computed, rule, rule_text = decide(criteria)
                if judged_by == "AI" and verdict in VERDICTS and verdict != computed:
                    problem("verdict", f"기준대로면 {computed}이어야 함 (사람이 바꾼 것이면 judged_by를 사람으로 적는다)")
        for key in raw:
            if key not in KNOWN_KEYS:
                problems.append(f"{label}: 알 수 없는 키: {key}")
        entries.append({"name": name, "url": url, "what": what, "tags": tags,
                        "install": install if install in INSTALL else "",
                        "criteria": dict(criteria) if rule is not None else {},
                        "verdict": verdict, "reason": reason, "judged_by": judged_by, "checked": checked,
                        "week": week if isinstance(week, str) else "", "rule": rule, "rule_text": rule_text})
    return entries, problems


def human_verdicts(entries: list[dict]) -> dict[str, dict]:
    """Entries a person judged, keyed by lower-cased name (a card with the same title shows that verdict)."""
    return {e["name"].casefold(): e for e in entries if e["judged_by"] == "사람"}


def load_radar(path: Path) -> list[dict]:
    entries, problems = check_entries(yaml.safe_load(path.read_text(encoding="utf-8")))
    if problems:
        raise ValueError("\n".join(problems))
    return entries


def _entry_block(entry: dict, today: date) -> list[str]:
    lines = [f"### {md_link(entry['name'], entry['url'])}", "", md_cell(entry["what"]), "",
             f"- 직군: {md_cell(', '.join(entry['tags']))}"]
    if entry["install"]:
        lines.append("- " + ("설치 필요" if entry["install"] == "필요" else "설치 없이 사용"))
    lines.append(f"- 판정 이유: {md_cell(entry['reason'])}")
    if entry["judged_by"] == "AI" and entry["rule_text"]:
        lines.append(f"- 규칙 이유: {md_cell(entry['rule_text'])} (규칙 {entry['rule']}: {RULE_CONDITIONS[entry['rule']]})")
    if entry["judged_by"] == "AI" and entry["criteria"]:
        answers = ", ".join(f"{c['question']}: {entry['criteria'][c['id']]}" for c in CRITERIA)
        lines.append(f"- 여섯 답: {md_cell(answers)}")
    checked = entry["checked"].isoformat()
    if (today - entry["checked"]).days > STALE_DAYS:
        checked += " (확인한 지 오래됨)"
    lines.append(f"- {entry['judged_by']} 판정 · 확인 {checked} · 들어온 때 {md_cell(entry['week'] or '초기 목록')}")
    return lines


def render_radar(entries: list[dict], today: date) -> str:
    counts = {verdict: sum(1 for e in entries if e["verdict"] == verdict) for verdict in VERDICTS}
    summary = f"전체 {len(entries)}건" + "".join(f" · {v} {n}" for v, n in counts.items() if n)
    lines = [
        "# AX 레이더 판정 목록",
        "",
        summary,
        "",
        "판정은 여섯 질문의 답에서 정해진 규칙으로 나온다. 사람이 바꾼 판정은 사람 판정으로 표시한다.",
        "",
        *(f"{number}. {c['question']}" for number, c in enumerate(CRITERIA, start=1)),
        "",
        "`radar.yaml`에서 만든 파일이다. 직접 고치지 않는다.",
    ]
    for verdict in VERDICTS:
        group = sorted((e for e in entries if e["verdict"] == verdict), key=lambda e: e["name"].casefold())
        if not group:
            continue
        meaning, action = VERDICT_INFO[verdict]
        lines += ["", f"## {verdict} ({len(group)})", "", f"{meaning}. {action}."]
        for entry in group:
            lines += ["", *_entry_block(entry, today)]
    return "\n".join(lines) + "\n"
