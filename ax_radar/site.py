"""Reader page: the verdict table and each weekly issue as one self-contained, offline HTML file."""
import html
import re
from datetime import date
from pathlib import Path

from ax_radar.issue import read_cards, week_candidates, week_range
from ax_radar.render import STALE_DAYS
from ax_radar.vocab import TAGS, VERDICTS

CSP = "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'"
STYLE = """\
body { font-family: system-ui, "Malgun Gothic", sans-serif; margin: 1rem auto; max-width: 70rem; padding: 0 1rem; color: #222222; }
nav { margin: 1rem 0; }
button { margin: 0 0.25rem 0.25rem 0; padding: 0.3rem 0.8rem; border: 1px solid #888888; background: #f4f4f4; cursor: pointer; }
button.on { background: #222222; color: #ffffff; }
table { border-collapse: collapse; display: block; overflow-x: auto; max-width: 100%; }
th, td { border: 1px solid #bbbbbb; padding: 0.3rem 0.5rem; text-align: left; vertical-align: top; }
th { background: #eeeeee; }
details.card { border: 1px solid #bbbbbb; padding: 0.4rem 0.8rem; margin: 0.5rem 0; }
summary { cursor: pointer; font-weight: bold; }
.nowrap { white-space: nowrap; }
[hidden] { display: none; }"""
SCRIPT = """\
(function () {
  var buttons = document.querySelectorAll("button[data-filter]");
  var targets = document.querySelectorAll("[data-tags]");
  function show(tag) {
    for (var i = 0; i < targets.length; i++) {
      var tags = targets[i].getAttribute("data-tags").split(" ");
      targets[i].hidden = tag !== "전체" && tags.indexOf(tag) < 0 && tags.indexOf("공통") < 0;
    }
    for (var j = 0; j < buttons.length; j++) {
      buttons[j].className = buttons[j].getAttribute("data-filter") === tag ? "on" : "";
    }
  }
  for (var k = 0; k < buttons.length; k++) {
    buttons[k].addEventListener("click", function () { show(this.getAttribute("data-filter")); });
  }
  show("전체");
})();"""
CODE_OR_LINK = re.compile(r"`([^`]+)`|(?<!!)\[([^\]]*)\]\((https?://[^)\s]*)\)")


def _anchor(label: str, url: str) -> str:
    """Build a link from text that is already escaped."""
    return f'<a href="{url}" rel="noreferrer noopener" target="_blank">{label}</a>'


def link(text: str, url: str) -> str:
    if not url.startswith(("http://", "https://")):
        return html.escape(text)
    return _anchor(html.escape(text), html.escape(url))


def _inline(escaped: str) -> str:
    def replace(match: re.Match) -> str:
        if match.group(1) is not None:
            return f"<code>{match.group(1)}</code>"
        return _anchor(match.group(2), match.group(3))
    return CODE_OR_LINK.sub(replace, escaped)


def md_to_html(text: str) -> str:
    blocks = []
    for block in re.split(r"\n\s*\n", html.escape(text)):
        lines = [line.strip() for line in block.strip().splitlines() if line.strip()]
        if not lines:
            continue
        if len(lines) == 1 and lines[0].startswith("## "):
            blocks.append(f"<h4>{_inline(lines[0][3:])}</h4>")
        elif all(line.startswith("- ") for line in lines):
            items = "\n".join(f"<li>{_inline(line[2:])}</li>" for line in lines)
            blocks.append(f"<ul>\n{items}\n</ul>")
        else:
            blocks.append(f"<p>{_inline(' '.join(lines))}</p>")
    return "\n".join(blocks)


def load_issues(root: Path, items: list[dict], triage: list[dict], top: int = 10) -> list[dict]:
    issues_dir = root / "issues"
    weeks = []
    if issues_dir.is_dir():
        for path in issues_dir.iterdir():
            try:
                week_range(path.name)
            except ValueError:
                continue
            if path.is_dir():
                weeks.append(path.name)
    return [{"week": week, "cards": read_cards(issues_dir / week / "cards"),
             "candidates": week_candidates(items, triage, week, top)} for week in sorted(weeks, reverse=True)]


def _e(value: object) -> str:
    return html.escape(str(value))


def _tags_attr(tags: list) -> str:
    return _e(" ".join(str(tag) for tag in tags))


def _row(cells: list[str], tags: list, nowrap: tuple[int, ...] = ()) -> str:
    tds = "".join(f'<td class="nowrap">{cell}</td>' if i in nowrap else f"<td>{cell}</td>"
                  for i, cell in enumerate(cells))
    return f'<tr data-tags="{_tags_attr(tags)}">' + tds + "</tr>"


def _table(head: list[str], rows: list[str]) -> list[str]:
    header = "".join(f"<th>{name}</th>" for name in head)
    return ["<table>", f"<thead><tr>{header}</tr></thead>", "<tbody>", *rows, "</tbody>", "</table>"]


def _radar_section(entries: list[dict], today: date) -> list[str]:
    lines = ['<section id="radar">', "<h2>판정표</h2>"]
    if not entries:
        return lines + ["<p>아직 판정이 없다.</p>", "</section>"]
    verdicts = [*VERDICTS, *sorted({e["verdict"] for e in entries} - set(VERDICTS))]
    for verdict in verdicts:
        group = sorted((e for e in entries if e["verdict"] == verdict), key=lambda e: e["name"].casefold())
        if not group:
            continue
        rows = []
        for entry in group:
            checked = entry["checked"].isoformat()
            if (today - entry["checked"]).days > STALE_DAYS:
                checked += " (재확인 필요)"
            rows.append(_row([link(entry["name"], entry["url"]), _e(entry["what"]), _e(", ".join(entry["tags"])),
                              _e(entry["reason"]), _e(checked), _e(entry["week"] or "초기 목록")], entry["tags"], nowrap=(4, 5)))
        lines += [f"<h3>{_e(verdict)} ({len(group)})</h3>",
                  *_table(["이름", "무엇인가", "직군", "근거", "확인일", "이슈"], rows)]
    return lines + ["</section>"]


def _verdict_text(card: dict) -> str:
    if not card["verdict"]:
        return "미정"
    return card["verdict"] if card["status"] == "확정" else f"{card['verdict']} (잠정)"


def _card(card: dict) -> list[str]:
    summary = " · ".join(_e(part) for part in (card["title"], card["one_liner"], _verdict_text(card)) if part)
    lines = [f'<details class="card" data-tags="{_tags_attr(card["tags"])}">', f"<summary>{summary}</summary>"]
    if card["url"]:
        lines.append(f"<p>출처: {link(card['url'], card['url'])}</p>")
    if card["scan"]:
        lines.append(f"<p>검사: {_e(card['scan'])}</p>")
    if card["checked"]:
        lines.append(f"<p>확인일: {_e(card['checked'])}</p>")
    body = md_to_html(card["body"])
    if body:
        lines.append(body)
    return lines + ["</details>"]


def _issue_section(issue: dict) -> list[str]:
    lines = ['<section class="issue">', f"<h3>{_e(issue['week'])}</h3>", "<h4>카드</h4>"]
    for card in issue["cards"]:
        lines += _card(card)
    if not issue["cards"]:
        lines.append("<p>아직 카드가 없다.</p>")
    lines.append("<h4>후보</h4>")
    if issue["candidates"]:
        rows = [_row([_e(c["relevance"]), link(c["title"], c["url"]), _e(c["kind"]), _e(", ".join(c["tags"])),
                      _e(c["summary_ko"]), _e(c["reason"]), "예" if c["installable"] else "아니오"], c["tags"])
                for c in issue["candidates"]]
        lines += _table(["관련도", "제목", "종류", "직군", "요약", "근거", "설치형"], rows)
    else:
        lines.append("<p>관련도 3 이상인 항목이 없다.</p>")
    return lines + ["</section>"]


def render_site(entries: list[dict], issues: list[dict], today: date) -> str:
    buttons = [f'<button type="button" data-filter="{_e(tag)}">{_e(tag)}</button>' for tag in ("전체", *TAGS)]
    lines = ["<!DOCTYPE html>", '<html lang="ko">', "<head>", '<meta charset="utf-8">',
             f'<meta http-equiv="Content-Security-Policy" content="{CSP}">',
             '<meta name="referrer" content="no-referrer">',
             '<meta name="viewport" content="width=device-width, initial-scale=1">',
             "<title>AX 레이더</title>", "<style>", STYLE, "</style>", "</head>", "<body>",
             "<h1>AX 레이더</h1>", f'<p class="made">만든 날 {today.isoformat()}</p>',
             "<nav>", *buttons, "</nav>", *_radar_section(entries, today),
             '<section id="issues">', "<h2>호</h2>"]
    for issue in issues:
        lines += _issue_section(issue)
    if not issues:
        lines.append("<p>아직 호가 없다.</p>")
    lines += ["</section>", "<script>", SCRIPT, "</script>", "</body>", "</html>"]
    return "\n".join(lines) + "\n"
