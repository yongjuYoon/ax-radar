"""Weekly issue: candidates from triage, cards from the issue folder, and the README."""
import re
from datetime import date, timedelta
from pathlib import Path

import yaml

from ax_radar.render import INSTALL, md_cell, md_link
from ax_radar.rubric import check_criteria, decide

MIN_RELEVANCE = 3
CARD_HEAD = ["| 카드 | 한 줄 | 직군 | 판정 |", "| --- | --- | --- | --- |"]


def iso_week(day: date) -> str:
    year, week, _ = day.isocalendar()
    return f"{year}-W{week:02d}"


def week_range(week: str) -> tuple[date, date]:
    try:
        if not re.fullmatch(r"\d{4}-W\d{2}", week, re.ASCII):
            raise ValueError(week)
        monday = date.fromisocalendar(int(week[:4]), int(week[6:]), 1)
    except ValueError:
        raise ValueError(f"주차 형식이 잘못됨: {week} (예: 2026-W50)") from None
    return monday, monday + timedelta(days=6)


def week_label(week: str) -> str:
    week_range(week)
    return f"{week[:4]}년 {int(week[6:])}주차"


def month_of_week(week: str) -> str:
    """The month of the week's Thursday (ISO convention), as `YYYY-MM`."""
    thursday = week_range(week)[0] + timedelta(days=3)
    return f"{thursday.year}-{thursday.month:02d}"


def month_label(month: str) -> str:
    return f"{month[:4]}년 {int(month[5:])}월"


def week_span(week: str) -> str:
    first, last = week_range(week)
    return f"{first.month}.{first.day} ~ {last.month}.{last.day}"


def week_candidates(items: list[dict], triage: list[dict], week: str, top: int) -> list[dict]:
    first, last = week_range(week)
    by_id = {item["id"]: item for item in items}
    last_record = {record["id"]: record for record in triage}.values()
    merged = [{**by_id[record["id"]], **record} for record in last_record
              if record["id"] in by_id and record["relevance"] >= MIN_RELEVANCE
              and first <= date.fromisoformat(record["triaged_at"]) <= last]
    merged.sort(key=lambda c: c["title"])
    merged.sort(key=lambda c: c["published"] or "", reverse=True)
    merged.sort(key=lambda c: c["relevance"], reverse=True)
    return merged[:top]


CARD_BAN = re.compile(r"!\[|<\s*(img|iframe|script|link|object|embed|video|audio|source|style|svg|meta|base|form|picture)\b",
                      re.IGNORECASE)


def _time_text(header: str, name: str) -> str:
    """The `time` value as written, so `1:30` and `0` are not turned into numbers by YAML."""
    root = yaml.compose(header, Loader=yaml.SafeLoader)
    for key, value in root.value:
        if key.value == "time":
            if not isinstance(value, yaml.ScalarNode):
                raise ValueError(f"{name}: time은 글자여야 함")
            return "" if value.tag == "tag:yaml.org,2002:null" else value.value
    return ""


TRIAL_KEYS = {"needs", "setup", "check", "prompt"}
TRIAL_VERIFIED = ("verified", "verified_on", "verified_result")
RUNS_FETCHED = re.compile(
    r"\|\s*(sudo\s+)?(\S*/)?(env\s+)?(sh|bash|zsh|iex|pwsh|powershell|python\d*|node|perl|xargs)\b|Invoke-Expression|\biex\b",
    re.IGNORECASE)
DOWNLOADS = re.compile(r"\b(curl|wget|iwr|irm|Invoke-WebRequest|Invoke-RestMethod|Start-BitsTransfer)\b", re.IGNORECASE)
CHAINS = re.compile(r"\||\$\(|<\(|`|;|&&")


URL_FORM = re.compile(r"https?://\S+")


# Cc (C0, DEL, C1), Cf (soft hyphen, Arabic marks, zero-width, bidi, word joiner, BOM, tags ...), Zl, Zp, and CR.
UNSAFE = re.compile("[\x00-\x1f\x7f-\x9f\xad\u0600-\u0605\u061c\u06dd\u070f\u08e2\u180e\u200b-\u200f"
                    "\u2028-\u202e\u2060-\u2064\u2066-\u206f\ufeff\ufff9-\ufffb\U000110bd\U000110cd"
                    "\U0001bca0-\U0001bca3\U0001d173-\U0001d17a\U000e0001\U000e0020-\U000e007f]")


def _unsafe_chars(text: str, allow_newline_tab: bool = False) -> bool:
    """Control, format and line-separator characters that could hide or fake a line in the instruction."""
    return bool(UNSAFE.search(text.replace("\n", "").replace("\t", "") if allow_newline_tab else text))


def _text(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def check_trial(value: object, criteria: dict | None) -> list[str]:
    """Problems with a card's `trial` block (empty when valid)."""
    if not isinstance(value, dict):
        return ["trial은 맵이어야 함"]
    problems = []
    unknown = [str(k) for k in value if k not in TRIAL_KEYS and k not in TRIAL_VERIFIED]
    if unknown:
        problems.append("알 수 없는 키: " + ", ".join(unknown))
    needs, setup = value.get("needs"), value.get("setup")
    if not isinstance(needs, list) or not all(_text(n) for n in needs):
        problems.append("needs는 글 목록이어야 함")
    if not isinstance(setup, list) or not setup or not all(_text(line) for line in setup):
        problems.append("setup은 비지 않은 글 목록이어야 함")
    for key in ("check", "prompt"):
        if not _text(value.get(key)):
            problems.append(f"{key}는 비지 않은 글이어야 함")
    for key, text in [*[(k, v) for k, v in value.items() if isinstance(v, str)],
                      *[("needs", n) for n in (needs if isinstance(needs, list) else []) if isinstance(n, str)],
                      *[("setup", n) for n in (setup if isinstance(setup, list) else []) if isinstance(n, str)]]:
        if "```" in text:
            problems.append(f"{key}에 ```를 넣을 수 없음")
    for key, text in [*[(k, v) for k, v in value.items() if isinstance(v, str)],
                      *[("needs", n) for n in (needs if isinstance(needs, list) else []) if isinstance(n, str)],
                      *[("setup", n) for n in (setup if isinstance(setup, list) else []) if isinstance(n, str)]]:
        if _unsafe_chars(text, key == "prompt"):
            problems.append(f"{key}에 제어 문자나 보이지 않는 문자를 넣을 수 없음")
    for line in ([*setup] if isinstance(setup, list) else []) + [value.get("check")]:
        if isinstance(line, str) and "\n" in line.strip():
            problems.append("setup의 각 줄과 check는 한 줄이어야 함")
    for need in needs if isinstance(needs, list) else []:
        if isinstance(need, str) and "\n" in need.strip():
            problems.append("needs의 각 항목은 한 줄이어야 함")
    lines = (setup if isinstance(setup, list) else []) + [value.get("check")] + (needs if isinstance(needs, list) else [])
    for line in lines:
        if isinstance(line, str) and (RUNS_FETCHED.search(line) or (DOWNLOADS.search(line) and CHAINS.search(line))):
            problems.append(f"받은 것을 바로 실행하는 꼴은 쓸 수 없음: {line.strip()}")
    present = [k for k in TRIAL_VERIFIED if k in value]
    if present and len(present) != len(TRIAL_VERIFIED):
        problems.append("verified, verified_on, verified_result는 함께 있거나 함께 없어야 함")
    elif present:
        if _verified_text(value["verified"]) is None:
            problems.append("verified는 YYYY-MM-DD 날짜여야 함")
        if not _text(value["verified_on"]) or not _text(value["verified_result"]):
            problems.append("verified_on과 verified_result는 비지 않은 글이어야 함")
    if isinstance(criteria, dict) and (criteria.get("usable") != "예" or criteria.get("data") == "아니오"):
        problems.append("trial은 usable이 예이고 data가 아니오가 아닐 때만 쓸 수 있음")
    return problems


def _verified_text(value: object) -> str | None:
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", value, re.ASCII):
        try:
            return date.fromisoformat(value).isoformat()
        except ValueError:
            return None
    return None


def split_card(path: Path) -> tuple[dict, str]:
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    if not lines or lines[0] != "---" or "---" not in lines[1:]:
        raise ValueError(f"{path.name}: 머리말을 읽을 수 없음")
    end = lines.index("---", 1)
    try:
        front = yaml.safe_load("\n".join(lines[1:end]))
    except yaml.YAMLError:
        raise ValueError(f"{path.name}: 머리말을 읽을 수 없음") from None
    head_end = text.find("\n---", 4)
    if re.search("[\x85\u2028\u2029]", text if head_end < 0 else text[:head_end]):
        raise ValueError(f"{path.name}: 머리말에 줄을 바꾸는 특수 문자가 있음")
    title = front.get("title") if isinstance(front, dict) else None
    tags = front.get("tags", []) if isinstance(front, dict) else []
    if (not isinstance(title, str) or not title.strip() or not isinstance(tags, list)
            or not all(isinstance(tag, str) for tag in tags)):
        raise ValueError(f"{path.name}: 머리말을 읽을 수 없음")
    if "verdict" in front or "status" in front:
        raise ValueError(f"{path.name}: verdict와 status는 쓰지 않음 (판정은 criteria에서 계산한다)")
    problems = check_criteria(front.get("criteria"))
    if problems:
        raise ValueError(f"{path.name}: 판정 기준 답이 잘못됨: " + "; ".join(problems))
    if not isinstance(front.get("reason"), str) or not front["reason"].strip():
        raise ValueError(f"{path.name}: reason이 비어 있음")
    if front.get("install") is not None and front["install"] not in INSTALL:
        raise ValueError(f"{path.name}: install은 {', '.join(INSTALL)} 중 하나여야 함")
    if _unsafe_chars(title) or "\n" in title.strip():
        raise ValueError(f"{path.name}: title은 제어 문자 없는 한 줄이어야 함")
    url = front.get("url")
    if url is not None and url != "" and not (isinstance(url, str) and URL_FORM.fullmatch(url) and not _unsafe_chars(url)):
        raise ValueError(f"{path.name}: url은 http:// 또는 https://로 시작하는 공백 없는 한 줄이어야 함")
    if front.get("trial") is not None:
        problems = check_trial(front["trial"], front["criteria"])
        if problems:
            raise ValueError(f"{path.name}: trial이 잘못됨: " + "; ".join(problems))
    front["time"] = _time_text("\n".join(lines[1:end]), path.name)
    if CARD_BAN.search(text):
        raise ValueError(f"{path.name}: 카드에 그림이나 HTML을 넣을 수 없음")
    return front, "\n".join(lines[end + 1:]).strip()


def card_sections(body: str) -> dict[str, str]:
    """Split a card body into its `## ` sections: heading -> text, in order. Text before the first heading is dropped."""
    sections: dict[str, str] = {}
    name, lines = None, []
    for line in body.splitlines():
        if line.startswith("## "):
            if name is not None:
                sections[name] = "\n".join(lines).strip()
            name, lines = line[3:].strip(), []
        elif name is not None:
            lines.append(line)
    if name is not None:
        sections[name] = "\n".join(lines).strip()
    return sections


def _read_card(path: Path) -> dict:
    front, body = split_card(path)
    verdict, rule, rule_text = decide(front["criteria"])
    trial = front.get("trial")
    if trial is not None:
        trial = {**trial, "needs": list(trial["needs"]), "setup": list(trial["setup"])}
        if "verified" in trial:
            trial["verified"] = _verified_text(trial["verified"])
    return {"file": path.name, "title": front["title"].strip(), "one_liner": str(front.get("one_liner") or ""),
            "tags": front.get("tags", []), "url": str(front.get("url") or ""), "scan": str(front.get("scan") or ""),
            "checked": str(front.get("checked") or ""), "body": body, "install": front.get("install") or "",
            "time": front["time"], "criteria": dict(front["criteria"]),
            "reason": front["reason"].strip(), "verdict": verdict, "rule": rule, "rule_text": rule_text,
            "trial": trial}


def read_cards(cards_dir: Path) -> list[dict]:
    if not cards_dir.is_dir():
        return []
    return [_read_card(path) for path in sorted(cards_dir.glob("*.md"))]


def _candidate_block(number: int, c: dict) -> list[str]:
    facts = ", ".join([str(c["relevance"]), c["kind"], *c["tags"], "설치 필요" if c["installable"] else "설치 없이 사용"])
    return [f"### {number}. {md_link(c['title'], c['url'])}", "", f"- 관련도 {facts}",
            f"- 요약: {md_cell(c['summary_ko'])}", f"- 우리와의 관련: {md_cell(c['reason'])}", f"- id: `{c['id']}`"]


def render_issue(week: str, candidates: list[dict], cards: list[dict]) -> str:
    first, last = week_range(week)
    lines = [f"# AX 레이더 주간 브리핑: {week_label(week)}", "", f"기간: {first.isoformat()} ~ {last.isoformat()}", "",
             "## 이번 주 카드", ""]
    if cards:
        lines += CARD_HEAD
        for card in cards:
            cells = [md_link(card["title"], "cards/" + card["file"]), md_cell(card["one_liner"]),
                     md_cell(", ".join(card["tags"])), md_cell(card["verdict"] + (" (사람 판정)" if card.get("by_human") else ""))]
            lines.append("| " + " | ".join(cells) + " |")
    else:
        lines.append("아직 카드가 없다.")
    lines += ["", "## 후보", "",
              "그 주에 분류한 항목 가운데 관련도 3 이상을 높은 순으로 보여 준다. 여기서 3~5건을 골라 카드를 쓴다.", ""]
    if candidates:
        for number, c in enumerate(candidates, start=1):
            lines += [*([""] if number > 1 else []), *_candidate_block(number, c)]
    else:
        lines.append("관련도 3 이상인 항목이 없다.")
    return "\n".join(lines) + "\n"


def render_digest(week: str, cards: list[dict], url: str = "") -> str:
    """Plain text for a messenger or mail. A card with `by_human` set carries a person's verdict."""
    lines = [f"[AX 레이더] {week_label(week)} 브리핑 ({week_span(week)})", ""]
    if not cards:
        lines.append("소개 카드가 없다.")
    else:
        lines.append(f"소개 카드 {len(cards)}건")
        for number, c in enumerate(cards, start=1):
            mark = " (사람 판정)" if c.get("by_human") else ""
            facts = [f"직군 {', '.join(c['tags'])}", {"필요": "설치 필요", "불필요": "설치 없이 사용"}.get(c.get("install", ""), ""),
                     f"약 {c['time']}" if c.get("time") else ""]
            lines += [f"{number}. {c['title']}: {c['verdict']}{mark}", f"   {c['one_liner']}",
                      "   " + " / ".join(part for part in facts if part)]
    if url:
        lines += ["", f"판정 뜻과 써 보는 방법은 화면에서 본다: {url}"]
    return "\n".join(lines)
