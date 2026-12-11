"""Reader page: the verdict list and each weekly briefing as one self-contained, offline HTML file."""
import html
import re
from datetime import date
from pathlib import Path

from ax_radar.issue import read_cards, week_candidates, week_label, week_range, week_span
from ax_radar.render import STALE_DAYS
from ax_radar.rubric import CRITERIA, RULE_CONDITIONS, RULES, VERDICT_INFO
from ax_radar.vocab import TAGS, VERDICTS

CSP = "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'"
EMPTY_NOTE = '<p class="empty" hidden>고른 조건에 맞는 것이 없다. 직군이나 판정을 전체로 바꿔 본다.</p>'
FILTER_TAGS = tuple(tag for tag in TAGS if tag != "공통")
STYLE = """\
:root {
  color-scheme: light dark;
  --bg: #f5f6f8; --paper: #ffffff; --ink: #191919; --muted: #666666;
  --rule: #c2c2c2; --hair: #e7e7e7;
  --go: #257de0; --stop: #f47230; --fill: #1b5fb0; --fill-ink: #ffffff; --link: #1b5fb0;
}
@media (prefers-color-scheme: dark) {
  :root {
    --bg: #121212; --paper: #191919; --ink: #efefef; --muted: #9c9c9c;
    --rule: #474747; --hair: #303030;
    --go: #338ced; --stop: #e76624; --fill: #338ced; --fill-ink: #121212; --link: #7db4f5;
  }
}
* { box-sizing: border-box; }
html { -webkit-text-size-adjust: 100%; }
body {
  margin: 0; background: var(--bg); color: var(--ink);
  font-family: system-ui, "Malgun Gothic", "Apple SD Gothic Neo", "Noto Sans KR", sans-serif;
  font-size: 1rem; line-height: 1.65; word-break: keep-all; overflow-wrap: break-word;
}
.page { max-width: 62rem; margin: 0 auto; padding: 0 1rem 4rem; }
h1, h2, h3, h4 { line-height: 1.3; margin: 0; }
h1 { font-size: 1.75rem; font-weight: 800; }
h2 { font-size: 1.375rem; font-weight: 800; margin: 3rem 0 0.75rem; }
h3 { font-size: 1.125rem; font-weight: 700; }
h4 { font-size: 1rem; font-weight: 700; }
p { margin: 0.25rem 0; max-width: 44rem; }
ul, ol, dl { margin: 0; padding: 0; }
a { color: var(--link); text-underline-offset: 0.2em; overflow-wrap: anywhere; }
code { font-size: 0.95em; overflow-wrap: anywhere; }
button, input { font: inherit; color: inherit; }
:focus-visible { outline: 3px solid var(--link); outline-offset: 2px; }
.top { padding: 2rem 0 1.25rem; border-bottom: 2px solid var(--ink); }
.masthead { display: flex; flex-wrap: wrap; gap: 0.75rem 1rem; align-items: center; justify-content: space-between; }
.lead { font-size: 1.0625rem; margin-top: 0.5rem; }
.updated { color: var(--muted); font-size: 0.875rem; }
.control, #open-help, #close-help {
  min-height: 2.5rem; padding: 0.35rem 0.85rem; border: 1px solid var(--rule); border-radius: 3px;
  background: var(--paper); cursor: pointer;
}
.control:hover, #open-help:hover, #close-help:hover { border-color: var(--ink); }
.start { display: flex; flex-wrap: wrap; gap: 0.25rem 1.5rem; align-items: baseline; margin: 1.25rem 0 0; }
.start h2 { font-size: 1rem; margin: 0; }
.steps { list-style: none; display: flex; flex-wrap: wrap; gap: 0.25rem 1.5rem; counter-reset: step; }
.steps li { counter-increment: step; }
.steps li::before { content: counter(step); font-weight: 800; margin-right: 0.4rem; }
.filters { margin: 1.25rem 0 0; padding: 1rem 0 0.75rem; border-top: 1px solid var(--rule); }
.filter { display: grid; grid-template-columns: 3.5rem minmax(0, 1fr); gap: 0.5rem; align-items: start; margin-bottom: 0.5rem; }
.filter-name { font-weight: 700; padding-top: 0.45rem; }
.choices { display: flex; flex-wrap: wrap; gap: 0.375rem; }
.choices .control[aria-pressed="true"] { border: 2px solid var(--ink); font-weight: 800; padding: calc(0.35rem - 1px) calc(0.85rem - 1px); }
.choices .control[aria-pressed="true"]::before { content: "\\2713\\00a0"; }
#q { width: 100%; max-width: 24rem; min-height: 2.5rem; padding: 0.35rem 0.6rem; border: 1px solid var(--rule); border-radius: 3px; background: var(--paper); }
#count { color: var(--muted); font-size: 0.9375rem; margin-top: 0.5rem; }
.sheet { background: var(--paper); border: 1px solid var(--rule); }
.group + .group { border-top: 2px solid var(--ink); }
.group-head { display: flex; flex-wrap: wrap; gap: 0.25rem 0.75rem; align-items: baseline; padding: 0.875rem 1rem; border-bottom: 1px solid var(--rule); }
.group-head p { color: var(--muted); font-size: 0.9375rem; margin: 0; }
.entry { display: grid; grid-template-columns: 4.25rem minmax(0, 1fr); gap: 0 1rem; padding: 1rem; border-top: 1px solid var(--hair); }
.group-head + .entry { border-top: 0; }
.entry-head { display: flex; flex-wrap: wrap; gap: 0.125rem 0.75rem; align-items: baseline; }
.entry-body { grid-column: 2; }
.name { font-size: 1.125rem; }
.tags, .meta { list-style: none; display: flex; flex-wrap: wrap; gap: 0 0.875rem; color: var(--muted); font-size: 0.875rem; }
.what { font-weight: 600; }
.reason { color: var(--ink); }
.meta { margin-top: 0.375rem; }
.meta .stale { color: var(--ink); font-weight: 700; }
.why { margin-top: 0.5rem; max-width: 44rem; }
.why summary, .card summary, .week > summary { cursor: pointer; }
.why summary { color: var(--link); font-size: 0.9375rem; }
.answers { display: grid; grid-template-columns: minmax(0, 1fr) auto; margin-top: 0.5rem; border-top: 1px solid var(--hair); }
.answers dt, .answers dd { margin: 0; padding: 0.3rem 0; border-bottom: 1px solid var(--hair); }
.answers dd { font-weight: 400; text-align: right; padding-left: 1rem; }
.empty, .none { padding: 0.875rem 1rem; color: var(--muted); }
.badge {
  display: inline-block; min-width: 3.5em; text-align: center; padding: 0.0625rem 0.5rem;
  border: 2px solid var(--muted); border-radius: 3px; font-weight: 800; font-size: 0.9375rem; line-height: 1.5;
  color: var(--ink); background: var(--paper); white-space: nowrap;
}
.badge-채택 { background: var(--fill); border-color: var(--fill); color: var(--fill-ink); }
.badge-시범 { border-color: var(--go); }
.badge-연구 { border-color: var(--muted); }
.badge-참고 { border-style: dashed; border-color: var(--muted); }
.badge-보류 { border-width: 3px; border-color: var(--stop); padding: 0 calc(0.5rem - 1px); }
.week { margin: 0 0 0.75rem; border-top: 2px solid var(--ink); }
.week > summary { padding: 0.75rem 0; font-size: 1.125rem; font-weight: 700; }
.span { color: var(--muted); font-weight: 400; }
.week h3 { font-size: 1rem; margin: 1rem 0 0.5rem; }
.list { background: var(--paper); border: 1px solid var(--rule); }
.list > .item + .item { border-top: 1px solid var(--hair); }
.card > summary { display: grid; grid-template-columns: 4.25rem minmax(0, 1fr); gap: 0 1rem; padding: 0.875rem 1rem; }
.card > summary > span:last-child { display: block; }
.card-line { display: block; }
.card-line strong, .one-liner { display: block; }
.card-body { padding: 0 1rem 1rem calc(5.25rem + 1rem); }
.card-body h4 { margin-top: 0.75rem; }
.card-body ul { padding-left: 1.25rem; }
.news { padding: 0.875rem 1rem; }
.news-title { font-weight: 700; }
.news strong { margin-right: 0.5rem; }
.request { margin-top: 3rem; padding-top: 1rem; border-top: 2px solid var(--ink); }
dialog { color: var(--ink); background: var(--paper); border: 2px solid var(--ink); padding: 0; margin: 3rem auto 0; max-width: 44rem; width: 100%; position: static; }
dialog:modal { position: fixed; margin: auto; width: calc(100% - 2rem); max-height: calc(100% - 2rem); overflow: auto; animation: open-help 160ms ease-out; }
dialog::backdrop { background: rgba(0, 0, 0, 0.45); }
@keyframes open-help { from { opacity: 0; transform: translateY(0.5rem); } to { opacity: 1; transform: none; } }
.help { padding: 1.25rem 1.25rem 1.5rem; }
.help-head { display: flex; gap: 1rem; align-items: center; justify-content: space-between; padding-bottom: 0.75rem; border-bottom: 2px solid var(--ink); }
.help h3 { margin: 1.5rem 0 0.5rem; }
.help h4 { margin: 1rem 0 0.25rem; }
.help ol { padding-left: 1.5rem; }
.help ol li { margin: 0.25rem 0; }
.legend { display: grid; grid-template-columns: 4.25rem minmax(0, 1fr); gap: 0.5rem 1rem; }
.legend dt, .legend dd { margin: 0; }
.legend dd p { margin: 0; }
.meanings { display: grid; grid-template-columns: 4.5rem minmax(0, 1fr); gap: 0.125rem 0.75rem; }
.meanings dt { font-weight: 700; }
.meanings dd { margin: 0; }
.words dt { font-weight: 700; margin-top: 0.5rem; }
.words dd { margin: 0; }
.rules li { margin: 0.5rem 0; }
.rule-when { display: block; font-weight: 700; }
.rule-then { display: flex; flex-wrap: wrap; gap: 0.25rem 0.5rem; align-items: baseline; }
.rule-line { margin-top: 0.5rem; }
.answers strong { font-weight: 800; }
[hidden] { display: none; }
@media (prefers-reduced-motion: reduce) { dialog:modal { animation: none; } }
@media (max-width: 30rem) {
  .entry, .card > summary { grid-template-columns: minmax(0, 1fr); gap: 0.375rem; }
  .entry-body { grid-column: 1; }
  .card-body { padding-left: 1rem; }
  .filter { grid-template-columns: minmax(0, 1fr); gap: 0.25rem; }
  .filter-name { padding-top: 0; }
}"""
SCRIPT = """\
(function () {
  var help = document.getElementById("help");
  var filters = document.getElementById("filters");
  var query = document.getElementById("q");
  var count = document.getElementById("count");
  var items = document.querySelectorAll(".item");
  var notes = document.querySelectorAll("p.empty");
  var groups = document.querySelectorAll(".group");
  var tagButtons = document.querySelectorAll("button[data-filter-tag]");
  var verdictButtons = document.querySelectorAll("button[data-filter-verdict]");
  var chosen = { tag: "전체", verdict: "전체" };
  var texts = [];
  for (var i = 0; i < items.length; i++) {
    texts.push(items[i].textContent.toLowerCase());
  }

  function press(buttons, name, value) {
    for (var b = 0; b < buttons.length; b++) {
      buttons[b].setAttribute("aria-pressed", buttons[b].getAttribute(name) === value ? "true" : "false");
    }
  }

  function apply() {
    var words = query.value.trim().toLowerCase();
    var total = 0;
    var shown = 0;
    for (var n = 0; n < items.length; n++) {
      var item = items[n];
      var tags = (item.getAttribute("data-tags") || "").split(" ");
      var tagOk = chosen.tag === "전체" || tags.indexOf(chosen.tag) >= 0 || tags.indexOf("공통") >= 0;
      var verdictOk = chosen.verdict === "전체" || item.getAttribute("data-verdict") === chosen.verdict;
      var wordOk = words === "" || texts[n].indexOf(words) >= 0;
      item.hidden = !(tagOk && verdictOk && wordOk);
      if (item.getAttribute("data-kind") === "verdict") {
        total += 1;
        if (!item.hidden) {
          shown += 1;
        }
      }
    }
    count.textContent = "판정 목록 " + total + "건 가운데 " + shown + "건이 보인다";
    for (var g = 0; g < groups.length; g++) {
      groups[g].hidden = chosen.verdict !== "전체" && !groups[g].classList.contains("group-" + chosen.verdict);
    }
    for (var e = 0; e < notes.length; e++) {
      var siblings = notes[e].parentNode.children;
      var any = false;
      for (var s = 0; s < siblings.length; s++) {
        if (siblings[s].classList.contains("item") && !siblings[s].hidden) {
          any = true;
        }
      }
      notes[e].hidden = any;
    }
  }

  function bind(buttons, name, key) {
    for (var b = 0; b < buttons.length; b++) {
      buttons[b].addEventListener("click", function () {
        chosen[key] = this.getAttribute(name);
        press(buttons, name, chosen[key]);
        apply();
      });
    }
  }

  bind(tagButtons, "data-filter-tag", "tag");
  bind(verdictButtons, "data-filter-verdict", "verdict");
  query.addEventListener("input", apply);
  filters.hidden = false;
  apply();

  if (help.open) {
    help.close();
  }
  document.getElementById("open-help").addEventListener("click", function () {
    help.showModal();
  });
  document.getElementById("close-help").addEventListener("click", function () {
    help.close();
  });
  help.addEventListener("click", function (event) {
    if (event.target === help) {
      help.close();
    }
  });
})();"""
CODE_OR_LINK = re.compile(r"`([^`]+)`|(?<!!)\[([^\]]*)\]\((https?://[^)\s]*)\)")
ANSWER_KEYS = (("yes", "예"), ("no", "아니오"), ("unknown", "모름"))
INSTALL_TEXT = {"필요": "설치 필요", "불필요": "설치 없이 사용"}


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


def _badge(verdict: str) -> str:
    return f'<span class="badge badge-{_e(verdict)}">{_e(verdict)}</span>'


def _facts(values: list[str], inline: bool = False) -> str:
    """A row of short facts; each value is already escaped."""
    row, cell = ("span", "span") if inline else ("ul", "li")
    cells = "".join(f"<{cell}>{value}</{cell}>" for value in values if value)
    return f'<{row} class="meta">{cells}</{row}>' if cells else ""


def _item_attrs(kind: str, tags: list, verdict: str | None) -> str:
    attrs = f'data-kind="{kind}" data-tags="{_e(" ".join(str(tag) for tag in tags))}"'
    return attrs + (f' data-verdict="{_e(verdict)}"' if verdict else "")


def _week_text(week: str) -> str:
    return week_label(week) if week else "초기 목록"


# -- help dialog -------------------------------------------------------------


def _help_dialog() -> list[str]:
    lines = ['<dialog id="help" open aria-label="판정 기준">', '<div class="help">',
             '<div class="help-head"><h2>판정 기준</h2><button type="button" id="close-help">닫기</button></div>',
             "<h3>판정 다섯</h3>", '<dl class="legend">']
    for verdict, (meaning, action) in VERDICT_INFO.items():
        lines.append(f"<dt>{_badge(verdict)}</dt><dd><p>{_e(meaning)}</p><p>할 일: {_e(action)}</p></dd>")
    lines += ["</dl>", "<h3>판정은 이렇게 정해진다</h3>", "<ol>",
              "<li>AI가 여섯 질문에 근거를 대고 답한다. 답은 예, 아니오, 모름 가운데 하나이고, 확인하지 못하면 모름이다.</li>",
              "<li>판정은 정해진 규칙이 낸다. 아래 규칙을 위에서부터 보고 처음 맞는 것을 쓴다.</li>",
              "<li>사람은 필요할 때만 판정을 바꾼다. 그런 판정에는 사람 판정이라고 적는다.</li>",
              "</ol>", "<h3>여섯 질문</h3>"]
    for number, c in enumerate(CRITERIA, start=1):
        lines += [f"<h4>{number}. {_e(c['question'])}</h4>", '<dl class="meanings">',
                  *(f"<dt>{word}</dt><dd>{_e(c[key])}</dd>" for key, word in ANSWER_KEYS), "</dl>"]
    lines += ["<h3>규칙</h3>", "<p>위에서부터 보고 처음 맞는 규칙이 판정을 낸다.</p>", '<ol class="rules">',
              *(f'<li><span class="rule-when">규칙 {number}. {_e(RULE_CONDITIONS[number])}</span>'
                f'<span class="rule-then">{_badge(verdict)}<span>{_e(sentence)}</span></span></li>'
                for number, verdict, sentence in RULES), "</ol>",
              "<h3>낱말 풀이</h3>", '<dl class="words">',
              "<dt>관련도</dt><dd>눈여겨볼 소식이 우리 업무와 가까운 정도다. 0에서 5까지 적는다.</dd>",
              "<dt>설치 필요, 설치 없이 사용</dt><dd>내 PC나 서버에 설치해야 쓰는지, 접속만 하면 쓰는지를 적는다.</dd>",
              "<dt>공통</dt><dd>직군을 가리지 않고 쓸 만한 것이다. 어느 직군을 골라도 보인다.</dd>",
              "<dt>AI 판정, 사람 판정</dt><dd>AI 판정은 AI가 답한 여섯 질문에서 규칙이 낸 판정이다. "
              "사람 판정은 사람이 정하거나 바꾼 판정이다.</dd>",
              f"<dt>확인한 지 오래됨</dt><dd>내용을 마지막으로 확인한 지 {STALE_DAYS}일이 넘었다. 지금은 다를 수 있다.</dd>",
              "</dl>", "</div>", "</dialog>"]
    return lines


# -- verdict list -------------------------------------------------------------


def _answer(value: str) -> str:
    return _e(value) if value == "예" else f"<strong>{_e(value)}</strong>"


def _rule_detail(rule: int | None, rule_text: str, criteria: dict) -> list[str]:
    """The rule that decided, then the six numbered answers; non-yes answers are bold."""
    lines = []
    if rule in RULE_CONDITIONS:
        lines.append(f'<p class="rule-line"><span class="rule-when">규칙 {rule}. {_e(RULE_CONDITIONS[rule])}</span>'
                     f"<span>{_e(rule_text)}</span></p>")
    lines.append('<dl class="answers">')
    lines += [f"<dt>{number}. {_e(c['question'])}</dt><dd>{_answer(str(criteria.get(c['id'], '')))}</dd>"
              for number, c in enumerate(CRITERIA, start=1)]
    return lines + ["</dl>"]


def _why(entry: dict) -> list[str]:
    lines = ['<details class="why">', "<summary>왜 이 판정인가</summary>"]
    if not entry["criteria"]:
        return lines + ["<p>사람이 정한 판정이다.</p>", "</details>"]
    return lines + _rule_detail(entry["rule"], entry["rule_text"], entry["criteria"]) + ["</details>"]


def _entry(entry: dict, today: date) -> list[str]:
    tags = "".join(f"<li>{_e(tag)}</li>" for tag in entry["tags"])
    facts = [_e(INSTALL_TEXT.get(entry["install"], "")), f"{_e(entry['judged_by'])} 판정",
             f"확인 {entry['checked'].isoformat()}"]
    stale = (today - entry["checked"]).days > STALE_DAYS
    meta = "".join(f"<li>{value}</li>" for value in facts if value)
    if stale:
        meta += '<li class="stale">확인한 지 오래됨</li>'
    meta += f"<li>들어온 때 {_e(_week_text(entry['week']))}</li>"
    return [f'<div class="item entry" {_item_attrs("verdict", entry["tags"], entry["verdict"])}>',
            f"<div>{_badge(entry['verdict'])}</div>", '<div class="entry-body">',
            f'<div class="entry-head"><h4 class="name">{link(entry["name"], entry["url"])}</h4>'
            f'<ul class="tags">{tags}</ul></div>',
            f'<p class="what">{_e(entry["what"])}</p>', f'<p class="reason">{_e(entry["reason"])}</p>',
            f'<ul class="meta">{meta}</ul>', *_why(entry), "</div>", "</div>"]


def _radar_section(entries: list[dict], today: date) -> list[str]:
    lines = ['<section id="radar">', "<h2>판정 목록</h2>"]
    if not entries:
        return lines + ["<p>아직 판정이 없다.</p>", "</section>"]
    verdicts = [*VERDICTS, *sorted({e["verdict"] for e in entries} - set(VERDICTS))]
    lines.append('<div class="sheet">')
    for verdict in verdicts:
        group = sorted((e for e in entries if e["verdict"] == verdict), key=lambda e: e["name"].casefold())
        meaning = VERDICT_INFO.get(verdict)
        note = f"<p>{_e(meaning[0])}. {_e(meaning[1])}.</p>" if meaning else ""
        lines += [f'<div class="group group-{_e(verdict)}">',
                  f'<div class="group-head"><h3>{_badge(verdict)} {len(group)}건</h3>{note}</div>']
        for entry in group:
            lines += _entry(entry, today)
        lines += [EMPTY_NOTE if group else f'<p class="none">아직 {_e(verdict)} 판정을 받은 것이 없다.</p>', "</div>"]
    return lines + ["</div>", "</section>"]


# -- weekly briefings -----------------------------------------------------------


def _card(card: dict, overrides: dict[str, dict]) -> list[str]:
    human = overrides.get(card["title"].casefold())
    verdict, judged = (human["verdict"], "사람 판정") if human else (card["verdict"], "AI 판정")
    facts = [_e(INSTALL_TEXT.get(card["install"], "")),
             f"처음 써 보는 데 약 {_e(card['time'])}" if card["time"] else "", judged]
    lines = [f'<details class="item card" {_item_attrs("card", card["tags"], verdict)}>',
             f"<summary><span>{_badge(verdict)}</span>"
             f'<span><span class="card-line"><strong>{_e(card["title"])}</strong>'
             f'<span class="one-liner">{_e(card["one_liner"])}</span></span>{_facts(facts, inline=True)}</span></summary>',
             '<div class="card-body">']
    if card["url"]:
        lines.append(f"<p>출처: {link(card['url'], card['url'])}</p>")
    if card["scan"]:
        lines.append(f"<p>보안 검사: {_e(card['scan'])}</p>")
    if card["checked"]:
        lines.append(f"<p>확인: {_e(card['checked'])}</p>")
    lines.append(f"<p>판정 이유: {_e(card['reason'])}</p>")
    if not human:
        lines += _rule_detail(card["rule"], card["rule_text"], card["criteria"])
    body = md_to_html(card["body"])
    if body:
        lines.append(body)
    return lines + ["</div>", "</details>"]


def _news(c: dict) -> list[str]:
    facts = [_e(c["kind"]), *(_e(tag) for tag in c["tags"]),
             "설치 필요" if c["installable"] else "설치 없이 사용", f"관련도 {_e(c['relevance'])}/5"]
    return [f'<div class="item news" {_item_attrs("news", c["tags"], None)}>',
            f'<p class="news-title">{link(c["title"], c["url"])}</p>', _facts(facts),
            f"<p><strong>요약</strong>{_e(c['summary_ko'])}</p>",
            f"<p><strong>우리와의 관련</strong>{_e(c['reason'])}</p>", "</div>"]


def _week_section(issue: dict, latest: bool, overrides: dict[str, dict]) -> list[str]:
    week = issue["week"]
    lines = [f'<details class="week"{" open" if latest else ""}>',
             f'<summary>{_e(week_label(week))} <span class="span">({_e(week_span(week))})</span></summary>',
             f"<h3>소개 카드 {len(issue['cards'])}건</h3>"]
    if issue["cards"]:
        lines.append('<div class="list">')
        for card in issue["cards"]:
            lines += _card(card, overrides)
        lines += [EMPTY_NOTE, "</div>"]
    else:
        lines.append("<p>아직 소개 카드가 없다.</p>")
    lines.append(f"<h3>눈여겨볼 소식 {len(issue['candidates'])}건</h3>")
    if issue["candidates"]:
        lines.append('<div class="list">')
        for c in issue["candidates"]:
            lines += _news(c)
        lines += [EMPTY_NOTE, "</div>"]
    else:
        lines.append("<p>이 주에는 관련도 3 이상인 소식이 없다.</p>")
    return lines + ["</details>"]


# -- page -----------------------------------------------------------------------


def _filters(entries: list[dict]) -> list[str]:
    def button(attr: str, value: str, label: str) -> str:
        pressed = "true" if value == "전체" else "false"
        return (f'<button type="button" class="control" {attr}="{_e(value)}" aria-pressed="{pressed}">'
                f"{_e(label)}</button>")

    tag_buttons = [button("data-filter-tag", tag, tag) for tag in ("전체", *FILTER_TAGS)]
    counts = {verdict: sum(1 for e in entries if e["verdict"] == verdict) for verdict in VERDICTS}
    verdict_buttons = [button("data-filter-verdict", "전체", f"전체 {len(entries)}"),
                       *(button("data-filter-verdict", v, f"{v} {counts[v]}") for v in VERDICTS)]
    return ['<nav class="filters" id="filters" aria-label="걸러 보기" hidden>',
            '<div class="filter"><span class="filter-name">직군</span>'
            f'<div class="choices" role="group" aria-label="직군">{"".join(tag_buttons)}</div></div>',
            '<div class="filter"><span class="filter-name">판정</span>'
            f'<div class="choices" role="group" aria-label="판정">{"".join(verdict_buttons)}</div></div>',
            '<div class="filter"><label for="q" class="filter-name">찾기</label>'
            '<input type="search" id="q" placeholder="이름이나 낱말"></div>',
            f'<p id="count">판정 목록 {len(entries)}건 가운데 {len(entries)}건이 보인다</p>', "</nav>"]


def render_site(entries: list[dict], issues: list[dict], today: date, contact: str = "") -> str:
    overrides = {e["name"].casefold(): e for e in entries if e["judged_by"] == "사람"}
    lines = ["<!DOCTYPE html>", '<html lang="ko">', "<head>", '<meta charset="utf-8">',
             f'<meta http-equiv="Content-Security-Policy" content="{CSP}">',
             '<meta name="referrer" content="no-referrer">',
             '<meta name="viewport" content="width=device-width, initial-scale=1">',
             "<title>AX 레이더</title>", "<style>", STYLE, "</style>", "</head>", "<body>", '<div class="page">',
             '<header class="top">',
             '<div class="masthead"><h1>AX 레이더</h1>'
             '<button type="button" id="open-help">판정 기준 보기</button></div>',
             '<p class="lead">우리 일에 쓸 만한 AI 도구를 매주 고르고, 써도 되는지를 알려 준다.</p>',
             f'<p class="updated">화면 갱신 {today.isoformat()}</p>',
             '<div class="start"><h2>처음이라면</h2><ol class="steps"><li>내 직군을 고른다</li>'
             "<li>판정을 본다</li><li>소개 카드에서 써 보는 방법을 읽는다</li></ol></div>",
             *_filters(entries), "</header>", "<main>", *_radar_section(entries, today),
             '<section id="weeks">', "<h2>주간 브리핑</h2>"]
    for number, issue in enumerate(issues):
        lines += _week_section(issue, number == 0, overrides)
    if not issues:
        lines.append("<p>아직 주간 브리핑이 없다.</p>")
    lines += ["</section>", '<section id="request" class="request">', "<h2>검토 요청</h2>",
              f"<p>보고 싶은 도구가 있다면 도구 이름과 주소를 {_e(contact) if contact else '운영자'}에게 보낸다.</p>",
              "</section>", "</main>", *_help_dialog(), "</div>", "<script>", SCRIPT, "</script>", "</body>",
              "</html>"]
    return "\n".join(lines) + "\n"
