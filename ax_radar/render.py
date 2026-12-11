"""Load radar.yaml and render it as the RADAR.md verdict table."""
from datetime import date
from pathlib import Path

import yaml

from ax_radar.vocab import TAGS, VERDICTS

STALE_DAYS = 180
KNOWN_KEYS = {"name", "url", "what", "verdict", "reason", "tags", "checked", "issue"}
TABLE_HEAD = ["| 이름 | 무엇인가 | 직군 | 근거 | 확인일 | 이슈 |", "| --- | --- | --- | --- | --- | --- |"]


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


def load_radar(path: Path) -> list[dict]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError("radar.yaml: 최상위는 목록이어야 함")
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
        issue = raw.get("issue")
        for key in raw:
            if key not in KNOWN_KEYS:
                problems.append(f"{label}: 알 수 없는 키: {key}")
        entries.append({"name": name, "url": url, "what": what, "verdict": verdict, "reason": reason,
                        "tags": tags, "checked": checked, "issue": "" if issue is None else str(issue)})
    if problems:
        raise ValueError("\n".join(problems))
    return entries


def render_radar(entries: list[dict], today: date) -> str:
    counts = {verdict: sum(1 for e in entries if e["verdict"] == verdict) for verdict in VERDICTS}
    summary = f"전체 {len(entries)}건" + "".join(f" · {v} {n}" for v, n in counts.items() if n)
    lines = [
        "# AX 레이더 판정표",
        "",
        summary,
        "",
        "판정 기준: 채택(바로 쓴다) · 시범(작게 써 본다) · 연구(더 알아본다) · 참고(알고만 있는다) · 보류(지금은 쓰지 않는다)",
        "",
        "`radar.yaml`에서 만든 파일이다. 직접 고치지 않는다.",
    ]
    for verdict in VERDICTS:
        group = sorted((e for e in entries if e["verdict"] == verdict), key=lambda e: e["name"].casefold())
        if not group:
            continue
        lines += ["", f"## {verdict} ({len(group)})", "", *TABLE_HEAD]
        for entry in group:
            checked = entry["checked"].isoformat()
            if (today - entry["checked"]).days > STALE_DAYS:
                checked += " (재확인 필요)"
            cells = [md_link(entry["name"], entry["url"]), md_cell(entry["what"]), md_cell(", ".join(entry["tags"])),
                     md_cell(entry["reason"]), checked, md_cell(entry["issue"])]
            lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"
