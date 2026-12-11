"""Weekly issue: candidates from triage, cards from the issue folder, and the README."""
import re
from datetime import date, timedelta
from pathlib import Path

import yaml

from ax_radar.render import md_cell, md_link

MIN_RELEVANCE = 3
CARD_HEAD = ["| 카드 | 한 줄 | 직군 | 판정 |", "| --- | --- | --- | --- |"]
CANDIDATE_HEAD = ["| 관련도 | 제목 | 종류 | 직군 | 요약 | 근거 | 설치형 | id |",
                  "| --- | --- | --- | --- | --- | --- | --- | --- |"]


def iso_week(day: date) -> str:
    year, week, _ = day.isocalendar()
    return f"{year}-W{week:02d}"


def week_range(week: str) -> tuple[date, date]:
    try:
        if not re.fullmatch(r"\d{4}-W\d{2}", week):
            raise ValueError(week)
        monday = date.fromisocalendar(int(week[:4]), int(week[6:]), 1)
    except ValueError:
        raise ValueError(f"주차 형식이 잘못됨: {week} (예: 2026-W50)") from None
    return monday, monday + timedelta(days=6)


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
    title = front.get("title") if isinstance(front, dict) else None
    tags = front.get("tags", []) if isinstance(front, dict) else []
    if (not isinstance(title, str) or not title.strip() or not isinstance(tags, list)
            or not all(isinstance(tag, str) for tag in tags)):
        raise ValueError(f"{path.name}: 머리말을 읽을 수 없음")
    if CARD_BAN.search(text):
        raise ValueError(f"{path.name}: 카드에 그림이나 HTML을 넣을 수 없음")
    return front, "\n".join(lines[end + 1:]).strip()


def _read_card(path: Path) -> dict:
    front, body = split_card(path)
    return {"file": path.name, "title": front["title"].strip(), "one_liner": str(front.get("one_liner") or ""),
            "tags": front.get("tags", []), "verdict": str(front.get("verdict") or ""),
            "status": str(front.get("status") or "잠정"), "url": str(front.get("url") or ""),
            "scan": str(front.get("scan") or ""), "checked": str(front.get("checked") or ""), "body": body}


def read_cards(cards_dir: Path) -> list[dict]:
    if not cards_dir.is_dir():
        return []
    return [_read_card(path) for path in sorted(cards_dir.glob("*.md"))]


def _verdict_cell(card: dict) -> str:
    if not card["verdict"]:
        return "미정"
    return card["verdict"] if card["status"] == "확정" else f"{card['verdict']} (잠정)"


def render_issue(week: str, candidates: list[dict], cards: list[dict]) -> str:
    first, last = week_range(week)
    lines = [f"# AX 레이더 {week}", "", f"기간: {first.isoformat()} ~ {last.isoformat()}", "", "## 이번 주 카드", ""]
    if cards:
        lines += CARD_HEAD
        for card in cards:
            cells = [md_link(card["title"], "cards/" + card["file"]), md_cell(card["one_liner"]),
                     md_cell(", ".join(card["tags"])), md_cell(_verdict_cell(card))]
            lines.append("| " + " | ".join(cells) + " |")
    else:
        lines.append("아직 카드가 없다.")
    lines += ["", "## 후보", "",
              "그 주에 분류한 항목 가운데 관련도 3 이상을 높은 순으로 보여 준다. 여기서 3~5건을 골라 카드를 쓴다.", ""]
    if candidates:
        lines += CANDIDATE_HEAD
        for c in candidates:
            cells = [str(c["relevance"]), md_link(c["title"], c["url"]), md_cell(c["kind"]),
                     md_cell(", ".join(c["tags"])), md_cell(c["summary_ko"]), md_cell(c["reason"]),
                     "예" if c["installable"] else "아니오", f"`{c['id']}`"]
            lines.append("| " + " | ".join(cells) + " |")
    else:
        lines.append("관련도 3 이상인 항목이 없다.")
    return "\n".join(lines) + "\n"
