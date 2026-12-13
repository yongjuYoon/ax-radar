import html
import itertools
import math
import re
import shutil
from pathlib import Path
from datetime import date, timedelta
from html.parser import HTMLParser
from urllib.parse import unquote

import pytest

from ax_radar import site
from ax_radar.cli import build_site, main
from ax_radar.issue import week_candidates
from ax_radar.rubric import CRITERIA, RULE_CONDITIONS, RULES, VERDICT_INFO
from ax_radar.trial import agent_prompt
from ax_radar.site import link, load_issues, render_site
from ax_radar.textfmt import render_text
from ax_radar.store import read_jsonl
from ax_radar.vocab import VERDICTS
from helpers import NOW, ROOT

TODAY = date(2026, 12, 11)
ALLOWED_TAGS = set("html head meta title style body h1 h2 h3 h4 p nav button section ul li a code span script "
                   "details summary dialog pre input header footer main ol dl dt dd strong label div article aside".split())
ALLOWED_TAGS |= set("svg defs clippath lineargradient radialgradient stop path line circle g text figure figcaption "
                    "i b rect".split())
ALLOWED_ATTRS = set("lang charset http-equiv content name type data-tags id class href rel target "
                    "data-filter-tag data-filter-verdict data-kind data-verdict hidden for open aria-label "
                    "placeholder aria-pressed role aria-labelledby aria-expanded aria-controls aria-modal".split())
ALLOWED_ATTRS |= set("viewbox d cx cy r x y x1 y1 x2 y2 fill stroke stroke-width stroke-linecap stroke-linejoin "
                     "stroke-opacity stroke-dasharray stroke-dashoffset clip-path gradientunits offset stop-color "
                     "stop-opacity width height rx focusable aria-hidden tabindex style disabled data-jump data-group "
                     "data-step data-week data-week-panel data-month data-month-panel data-trial data-copy "
                     "data-route data-pick data-home".split())
ROLES = {"group", "dialog", "search"}
BANNED_WORDS = ["fetch", "XMLHttpRequest", "sendBeacon", "WebSocket", "EventSource", "import", "url(", "http", "//",
                "location.href", "location.assign", "location.replace", "location.reload", "window.location",
                "window.open", "document.cookie", "Storage",
                "innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval("]
STYLE_BANNED = ["@import", "@font-face", "http", "//", "expression(", "text-transform", "monospace"]
SECTIONS = ["overview", "week", "weeks", "months", "radar", "criteria"]
FRAGMENT = re.compile(r"#(overview|week|weeks|months|radar|criteria|item/[^\s\"/]+|weeks/\d{4}-W\d\d|months/\d{4}-\d\d)")
ADMIN = "http://127.0.0.1:8001/"
VOID = {"meta", "input", "br", "img", "hr", "link"}
GOOD = {"usable": "예", "fit": "예", "data": "예", "source": "예", "clean": "예", "proof": "모름"}


class Collector(HTMLParser):
    """Tags, attributes, links, inline code and visible text of a page."""

    def __init__(self):
        super().__init__()
        self.tags, self.attrs, self.anchors, self.code = [], [], [], {"style": "", "script": ""}
        self.pairs = []
        self.text = []
        self.open = None

    def handle_starttag(self, tag, attrs):
        self.tags.append(tag)
        self.attrs += [name for name, _ in attrs]
        self.pairs += [(name, value or "") for name, value in attrs]
        if tag == "a":
            self.anchors.append(dict(attrs))
        self.open = tag if tag in self.code else None

    def handle_endtag(self, tag):
        self.open = None

    def handle_data(self, data):
        if self.open:
            self.code[self.open] += data
        else:
            self.text.append(data)


class Elements(HTMLParser):
    """Outer HTML and attributes of every element, by source position."""

    def __init__(self, page, strict=False):
        super().__init__(convert_charrefs=True)
        self.page, self.strict = page, strict
        self.starts = [0]
        for line in page.splitlines(keepends=True):
            self.starts.append(self.starts[-1] + len(line))
        self.stack, self.found = [], []
        self.feed(page)

    def position(self):
        line, col = self.getpos()
        return self.starts[line - 1] + col

    def handle_starttag(self, tag, attrs):
        if tag in VOID:
            return
        self.stack.append((tag, dict(attrs), self.position()))

    def handle_endtag(self, tag):
        if tag in VOID:
            return
        if not self.strict and not any(open_tag == tag for open_tag, _, _ in self.stack):
            return  # a fragment cut out of a page may close what it did not open
        open_tag, attrs, start = self.stack.pop()
        assert open_tag == tag, (open_tag, tag)
        end = self.position() + len(f"</{tag}>")
        self.found.append((start, attrs, self.page[start:end]))

    def ordered(self):
        return sorted(self.found, key=lambda found: found[0])


def collect(page):
    collector = Collector()
    collector.feed(page)
    return collector


def check_structure(page):
    collector = collect(page)
    assert set(collector.tags) <= ALLOWED_TAGS, set(collector.tags) - ALLOWED_TAGS
    assert set(collector.attrs) <= ALLOWED_ATTRS, set(collector.attrs) - ALLOWED_ATTRS
    parsed = Elements(page, strict=True)
    assert not parsed.stack
    ids = [attrs["id"] for _, attrs, _ in parsed.ordered() if "id" in attrs]
    assert len(ids) == len(set(ids)), [i for i in ids if ids.count(i) > 1]
    for anchor in collector.anchors:
        if anchor["href"].startswith(("http://", "https://")):
            assert set(anchor["rel"].split()) == {"noreferrer", "noopener"} and anchor["target"] == "_blank"
        else:
            assert FRAGMENT.fullmatch(anchor["href"]), anchor["href"]
            assert "rel" not in anchor and "target" not in anchor
            assert unquote(anchor["href"][1:]) in ids, anchor["href"]
    for body in (collector.code["script"],):
        for word in BANNED_WORDS:
            assert word not in body, word
    style = collector.code["style"]
    for word in STYLE_BANNED:
        assert word not in style, word
    assert all(re.fullmatch(r"#[\w-]+", ref) for ref in re.findall(r"url\(([^)]*)\)", style))
    for name, value in collector.pairs:
        if "url(" in value:
            assert re.fullmatch(r"url\(#[\w-]+\)", value), value
        if name == "style":
            assert re.fullmatch(r"animation-delay:\d+\.\d\ds", value), value
        if name == "aria-pressed":
            assert value in ("true", "false")
        if name == "role":
            assert value in ROLES
        if name == "src":
            raise AssertionError(f"src={value}")
    return collector


def esc(text):
    return html.escape(text)


def text_of(page):
    return " ".join(collect(page).text)


def between(page, start, end):
    first = page.index(start)
    return page[first:page.index(end, first) + len(end)]


def element(page, id_):
    """Outer HTML of the element with this id."""
    (outer,) = [outer for _, attrs, outer in Elements(page).ordered() if attrs.get("id") == id_]
    return outer


def section(page, name):
    outer = element(page, name)
    assert outer.startswith("<section"), name
    return outer


def items(page, kind=None):
    return [(attrs, outer) for _, attrs, outer in Elements(page).ordered()
            if "item" in attrs.get("class", "").split() and (kind is None or attrs.get("data-kind") == kind)]


def rows(page, kind=None):
    return [(attrs, outer) for attrs, outer in items(page, kind) if outer.startswith('<a class="row')]


def details(page):
    """Every card or verdict detail, by id."""
    return {attrs["id"]: outer for _, attrs, outer in Elements(page).ordered()
            if outer.startswith("<article") and "detail" in attrs.get("class", "").split()}


def item_html(page, name):
    """The detail of the verdict-list entry with this name."""
    matches = [outer for id_, outer in details(page).items() if id_.startswith("r-") and f">{esc(name)}</a>" in outer]
    assert len(matches) == 1, name
    return matches[0]


def card_details(page):
    return {id_: outer for id_, outer in details(page).items() if id_.startswith("c-")}


def first_card(page):
    return next(iter(card_details(page).values()))


def row_name(outer):
    return re.search(r'<span class="row-name">([^<]*)</span>', outer).group(1)


def button_texts(page, attr):
    return [" ".join(re.sub(r"<[^>]+>", " ", outer).split()) for _, attrs, outer in Elements(page).ordered()
            if attrs.get(attr) is not None and outer.startswith("<button")]


def tag_buttons(page):
    return button_texts(page, "data-filter-tag")


def verdict_buttons(page):
    return button_texts(page, "data-filter-verdict")


def entry(name="도구", verdict="시범", tags=("SW",), checked=TODAY, **extra):
    value = {"name": name, "url": "https://x.example/t", "what": "무엇", "verdict": verdict, "reason": "근거",
             "tags": list(tags), "install": "", "criteria": dict(GOOD), "judged_by": "AI", "checked": checked,
             "week": "", "rule": 9, "rule_text": RULES[8][2]}
    value.update(extra)
    return value


def human(name="사람 도구", verdict="보류", **extra):
    value = {"criteria": {}, "judged_by": "사람", "rule": None, "rule_text": ""}
    value.update(extra)
    return entry(name, verdict, **value)


def card(title="카드", **extra):
    value = {"file": "c.md", "title": title, "one_liner": "한 줄", "tags": ["SW"], "url": "https://x.example/c",
             "scan": "", "checked": "2026-12-10", "body": "본문", "install": "불필요", "time": "",
             "criteria": dict(GOOD), "reason": "카드 근거", "verdict": "시범", "rule": 9, "rule_text": RULES[8][2]}
    value.update(extra)
    return value


def candidate(title="소식", **extra):
    value = {"id": "a" * 12, "relevance": 4, "title": title, "url": "https://x.example/k", "kind": "도구",
             "tags": ["공정", "설비"], "summary_ko": "요약 글", "reason": "관련 글", "installable": False}
    value.update(extra)
    return value


def week(name="2026-W50", cards=(), candidates=()):
    return {"week": name, "cards": list(cards), "candidates": list(candidates)}


def render(entries=(), issues=()):
    page = render_site(list(entries), list(issues), TODAY)
    check_structure(page)
    return page


def contrast(a, b):
    """WCAG 2 contrast ratio of two #rrggbb colours."""
    def luminance(colour):
        channels = [int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        r, g, b = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
        return 0.2126 * r + 0.7152 * g + 0.0722 * b
    high, low = sorted((luminance(a), luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def tokens(style, dark):
    """The --name: #hex colour tokens of :root, with the dark block laid over them when dark."""
    marker = "@media (prefers-color-scheme: dark)"
    pattern = r"--([\w-]+):\s*(#[0-9a-f]{6})\b"
    values = dict(re.findall(pattern, style[style.index(":root"):style.index(marker)]))
    if dark:
        block = style[style.index(marker):]
        values.update(re.findall(pattern, block[:block.index("\n}\n")]))
    return values


def dot_colours(style):
    return re.findall(r"--v-dot:\s*(#[0-9a-f]{6})", style)


# v0.2 safety machinery


def test_link():
    assert link("a<b", "https://x.example/?a=1&b=2") == (
        '<a href="https://x.example/?a=1&amp;b=2" rel="noreferrer noopener" target="_blank">a&lt;b</a>')
    assert link("이름", "javascript:alert(1)") == "이름"
    assert link("a", "") == "a"


def test_card_text_renders_headings_sentences_and_links():
    out = render_text("## 제목\n\n문단 한\n줄이다. 둘째다.\n\n- 가\n- 나")
    assert out == "<h4>제목</h4>\n<ul>\n<li>문단 한 줄이다.</li>\n<li>둘째다.</li>\n</ul>\n<ul>\n<li>가</li>\n<li>나</li>\n</ul>"
    assert render_text("`a<b` 와 [글](https://x.example/p)") == (
        '<ul>\n<li><code>a&lt;b</code> 와 <a href="https://x.example/p" target="_blank" rel="noopener noreferrer">글</a></li>\n</ul>')


def test_render_text_url_ampersand_escaped_once():
    assert 'href="https://x.example/?a=1&amp;b=2"' in render_text("[글](https://x.example/?a=1&b=2)")


@pytest.mark.parametrize("text", ["![x](https://x.example/i.png)", "[글](javascript:alert(1))",
                                  "<script>alert(1)</script>", "<img src=x onerror=alert(1)>"])
def test_render_text_blocks_dangerous_markup(text):
    out = render_text(text)
    assert "<a" not in out and "<img" not in out and "<script" not in out


def test_load_issues(tmp_path):
    for name in ("2026-W49/cards", "2026-W50/cards", "notes"):
        (tmp_path / "issues" / name).mkdir(parents=True)
    items_ = read_jsonl(ROOT / "data" / "items.jsonl")
    triage = read_jsonl(ROOT / "data" / "triage.jsonl")
    issues = load_issues(tmp_path, items_, triage)
    assert [i["week"] for i in issues] == ["2026-W50", "2026-W49"]
    assert issues[0]["candidates"] == week_candidates(items_, triage, "2026-W50", 10)
    assert issues[0]["cards"] == []


def malicious_input():
    entries = [entry(name="n", verdict="<img src=https://x.example/a.png>", reason='"><script>alert(1)</script>',
                     url='https://x.example/?q="onmouseover="alert(1)')]
    bad_card = card(title="</summary><iframe src=https://x.example>", one_liner="<b>x</b>",
                    url="javascript:alert(1)", scan="<svg>", checked="2026-01-01",
                    body="<script>x</script>\n\n![a](https://x.example/a.png)")
    cand = candidate(title="![a](https://x.example/a.png)", url="javascript:alert(1)", summary_ko="<img src=x>")
    return entries, [week(cards=[bad_card], candidates=[cand])]


def test_render_site_is_safe_with_hostile_input():
    entries, issues = malicious_input()
    page = render(entries, issues)
    assert "<img" not in page and "<iframe" not in page and 'onmouseover="' not in page.replace("&quot;", "")
    assert "&lt;svg&gt;" in page                  # the hostile text is shown, not drawn
    clean = render([entry(name="n")], [week(cards=[card()], candidates=[candidate()])])
    assert page.count("<svg") == clean.count("<svg")   # no raw <svg ...> came from the data


def test_render_site_head_and_single_script():
    page = render([entry(tags=("스태프", "공통"))])
    assert page.startswith('<!DOCTYPE html>\n<html lang="ko">') and page.endswith("\n") and "\r" not in page
    assert f'<meta http-equiv="Content-Security-Policy" content="{site.CSP}">' in page
    assert '<meta name="referrer" content="no-referrer">' in page
    assert 'data-tags="스태프 공통"' in page
    collector = collect(page)
    assert collector.tags.count("script") == 1 and collector.tags.count("style") == 1


def test_render_site_stale_marker():
    assert "확인한 지 오래됨" in item_html(render([entry(checked=TODAY - timedelta(days=181))]), "도구")
    assert "확인한 지 오래됨" not in item_html(render([entry(checked=TODAY - timedelta(days=180))]), "도구")


def test_render_site_deterministic():
    entries, issues = malicious_input()
    assert render(entries, issues) == render(entries, issues)


# v0.5 contract: nav, one section at a time, rows and a detail drawer


def full_page():
    cards = [card(f"카드{i}", file=f"k{i}.md", verdict=v) for i, v in enumerate(["보류", "시범", "채택", "참고", "연구",
                                                                                  "시범", "참고"])]
    return render([entry("가"), entry("나", "보류")],
                  [week("2026-W50", cards, [candidate()]), week("2026-W49", [card("옛 카드")])])


def test_csp_is_unchanged():
    assert site.CSP == ("default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; "
                        "form-action 'none'")


def test_side_nav_links_the_six_sections_in_order():
    page = full_page()
    nav = between(page, '<nav class="side"', "</nav>")
    assert re.findall(r'href="#(overview|week|weeks|months|radar|criteria)"', nav) == SECTIONS
    assert '<nav class="side" id="side" aria-label="' in page and page.count("<nav") == 1
    assert 'href="#weeks/2026-W50"' in nav and 'href="#weeks/2026-W49"' in nav
    for text in ["개요", "이번 주", "주차별", "월별 추천", "판정 목록", "판정 기준", "화면 갱신 2026-12-11", "판정 2건"]:
        assert text in nav, text


def test_sections_follow_the_nav_and_none_is_hidden_without_script():
    page = full_page()
    found = [(attrs, outer) for _, attrs, outer in Elements(page).ordered() if outer.startswith("<section")
             and attrs.get("id") in SECTIONS]
    assert [a["id"] for a, _ in found] == SECTIONS
    assert not re.search(r"<section[^>]*\bhidden\b", page)
    main_html = between(page, '<main id="main"', "</main>")
    assert all(f'<section id="{name}"' in main_html for name in SECTIONS)


def test_overview_holds_the_radar_five_tiles_and_at_most_five_rows():
    page = full_page()
    overview = section(page, "overview")
    assert '<svg class="scope-svg"' in overview
    tiles = [a for _, a, o in Elements(overview).ordered() if "tile" in a.get("class", "").split()]
    assert [t["data-pick"] for t in tiles] == list(VERDICTS) and all(t["href"] == "#radar" for t in tiles)
    shown = rows(overview)
    assert len(shown) == 5
    assert [a["data-verdict"] for a, _ in shown] == ["채택", "시범", "시범", "연구", "참고"]
    assert 'href="#week"' in overview and "전체 보기" in overview
    assert len(rows(section(render([], [week("2026-W50", [card()])]), "overview"))) == 1


def test_each_card_is_a_row_and_one_detail():
    page = render([], [week("2026-W50", [card("가", file="ga.md")])])
    targets = {a["href"] for a, _ in rows(page)}
    assert targets == {"#item/c-2026-W50-ga"}
    (outer,) = [o for i, o in details(page).items() if i == "c-2026-W50-ga"]
    assert outer.startswith('<article class="detail v-시범" id="c-2026-W50-ga"')
    assert 'id="item/c-2026-W50-ga"' in page            # the row target exists, so it also works without script
    assert re.search(r'aria-labelledby="c-2026-W50-ga-title"', outer) and 'id="c-2026-W50-ga-title"' in outer
    week_rows = rows(section(page, "week"), "card")
    assert len(week_rows) == 1
    shown = week_rows[0][1]
    assert "badge v-시범" in shown and row_name(shown) == "가" and "한 줄" in shown


def test_drawer_is_one_aside_closed_in_the_static_page():
    page = full_page()
    drawer = element(page, "drawer")
    assert drawer.startswith('<aside id="drawer"') and 'role="dialog"' in drawer and " hidden" in drawer.split(">")[0]
    assert 'aria-modal="true"' in drawer.split(">")[0]
    assert 'id="close-drawer"' in drawer and "닫기" in drawer
    assert page.index("</main>") < page.index('<aside id="drawer"')


def test_card_ids_are_percent_encoded_in_links():
    page = render([entry("a%b#c")], [week("2026-W50", [card("a%b#c", file="a%b#c.md")])])
    assert "c-2026-W50-a%b#c" in details(page)
    hrefs = {a["href"] for a, _ in rows(page, "card")}
    assert hrefs == {"#item/c-2026-W50-a%25b%23c"}
    assert 'href="#item/c-2026-W50-a%25b%23c"' in item_html(page, "a%b#c")   # the verdict entry's card link
    korean = render([], [week("2026-W50", [card("가", file="채택.md")])])
    assert {a["href"] for a, _ in rows(korean)} == {"#item/c-2026-W50-채택"}


def test_script_keeps_the_drawer_modal_and_history_tidy():
    script = collect(full_page()).code["script"]
    for name in ["inert", "history.back()", "history.replaceState", '"Tab"', "shiftKey"]:
        assert name in script, name


def test_admin_link_is_present_and_hidden():
    page = full_page()
    (anchor,) = [a for a in collect(page).anchors if a.get("id") == "admin-link"]
    assert anchor["href"] == ADMIN and anchor["target"] == "_blank" and "hidden" in anchor
    assert "운영자 화면" in element(page, "admin-link")
    script = collect(page).code["script"]
    assert "location.hostname" in script and '"127.0.0.1"' in script and '"localhost"' not in script


def test_only_source_links_leave_the_page():
    body = "## 출처\n\n공식 문서는 https://x.example/doc 이다."
    page = render([entry("가", url="https://x.example/t")],
                  [week("2026-W50", [card("나", body=body, url="https://x.example/c")], [candidate(url="https://x.example/k")])])
    outside = {a["href"] for a in collect(page).anchors if not a["href"].startswith("#")}
    assert outside == {"https://x.example/t", "https://x.example/c", "https://x.example/doc", "https://x.example/k", ADMIN}


def test_script_routes_by_hash_and_closes_the_drawer_with_escape():
    script = collect(full_page()).code["script"]
    for name in ["hashchange", "location.hash", "aria-current", "Escape", "focus()", "data-home", "nav-open",
                 "aria-expanded", "scrollTo", "decodeURIComponent"]:
        assert name in script, name


def test_groups_fold_by_verdict():
    page = full_page()
    for name in ("week", "radar"):
        groups = [(a, o) for _, a, o in Elements(section(page, name)).ordered() if o.startswith("<details")
                  and "group" in a.get("class", "").split()]
        assert groups and all("open" in a for a, _ in groups)
        assert all("<summary" in o and "badge v-" in o.split("</summary>")[0] for _, o in groups)
    week_groups = re.findall(r'data-group="([^"]+)"', section(page, "week"))
    assert week_groups == ["채택", "시범", "연구", "참고", "보류"]


def test_style_has_the_layout_and_the_mobile_rules():
    style = collect(full_page()).code["style"]
    for token in [".side", ".drawer", ".row", "@media (max-width: 767px)", ".nav-open", "grid-template-columns: 15rem"]:
        assert token in style, token


# v0.3 contract kept: the reader page


def test_overview_says_what_the_page_is():
    page = render([entry("가"), entry("나", "보류")], [week("2026-W50", [card()])])
    hero = section(page, "overview")
    for text in ["2026년 50주차", "12.7 ~ 12.13", "업무에 쓸 만한 AI 도구를 매주 고르고,",
                 "써도 되는지를 알려 준다.", "처음이라면", "내 직군을 고른다", "소개 카드를 읽는다",
                 "써도 되는지 판정을 본다", "점 하나가 판정 목록의 도구 하나다. 안쪽 고리일수록 바로 쓸 수 있다."]:
        assert text in hero, text
    assert "AX 레이더" in between(page, '<nav class="side"', "</nav>")
    legend = between(hero, '<ul class="scope-legend"', "</ul>")
    assert [" ".join(re.sub(r"<[^>]+>", " ", row).split()) for row in legend.split("</li>")[:5]] == [
        "채택 0", "시범 1", "연구 0", "참고 0", "보류 1"]
    no_briefing = section(render([entry()]), "overview")
    assert "2026년" not in no_briefing   # no briefing: no edition chip


def test_scope_draws_one_dot_per_entry_and_links_to_it():
    entries = [entry("나", "시범"), entry("가", "시범"), entry("다", "보류"), human("라", "채택")]
    page = render(entries)
    blips = re.findall(r'<a class="blip v-(\S+)" href="#item/(r-[^"]+)" data-jump tabindex="-1">'
                       r'<circle [^>]*><title>([^<]*)</title></circle></a>', page)
    assert [(v, t) for v, _, t in blips] == [("채택", "라 (채택)"), ("시범", "가 (시범)"), ("시범", "나 (시범)"),
                                             ("보류", "다 (보류)")]
    found = details(page)
    for verdict, target, title in blips:
        assert f">{title.split(' (')[0]}</a>" in found[target]
    assert '<svg class="scope-svg"' in page and 'aria-hidden="true"' in between(page, '<svg class="scope-svg"', ">")


@pytest.mark.parametrize("ring", range(5))
def test_scope_points_stay_inside_their_ring_and_apart(ring):
    capacity = site.scope_capacity(ring)
    assert capacity >= 8
    inner = 0 if ring == 0 else site.RING_RADII[ring - 1]
    for count in (0, 1, 2, capacity - 1, capacity, capacity + 7):
        points = site.scope_points(ring, count)
        assert len(points) == min(count, capacity) and points == site.scope_points(ring, count)
        for x, y, angle in points:
            distance = math.hypot(x - site.SCOPE_CX, y - site.SCOPE_CY)
            assert inner + site.DOT_R <= distance <= site.RING_RADII[ring] - site.DOT_R + 0.2
            assert y <= site.SCOPE_CY - site.DOT_R and 0 <= x <= site.SCOPE_W
        for a, b in itertools.combinations(points, 2):
            assert math.hypot(a[0] - b[0], a[1] - b[1]) >= 2 * site.DOT_R


def test_scope_says_when_a_ring_is_full():
    many = site.scope_capacity(0) + 3
    page = render([human(f"도구{i:02d}", "채택") for i in range(many)])
    assert page.count('class="blip v-채택"') == site.scope_capacity(0)
    assert "자리가 모자라 점을 다 그리지 못했다. 건수는 위 숫자가 맞다." in page and f"채택 <b>{many}</b>" in page
    assert "자리가 모자라" not in render([entry()])


def test_tiles_count_and_say_what_to_do():
    page = render([entry("가"), entry("나", tags=("공통",)), entry("다", "보류")])
    assert verdict_buttons(page) == ["전체 3 건 모두 본다", "채택 0 건 바로 쓴다", "시범 2 건 작게 써 본다",
                                     "연구 0 건 확인을 기다린다", "참고 0 건 알아만 둔다", "보류 1 건 쓰지 않는다"]
    tiles = [attrs for _, attrs, outer in Elements(page).ordered() if attrs.get("data-filter-verdict") is not None]
    assert all("disabled" in t and "tile" in t["class"].split() for t in tiles)
    assert [t["aria-pressed"] for t in tiles] == ["true", "false", "false", "false", "false", "false"]
    assert tag_buttons(page) == ["전체", "기구", "공정", "설비", "로봇", "SW", "스태프", "마케팅"]
    assert re.search(r'<div[^>]*id="filters"[^>]*hidden', page)
    overview_tiles = [" ".join(re.sub(r"<[^>]+>", " ", o).split()) for _, a, o in Elements(section(page, "overview")).ordered()
                      if a.get("data-pick")]
    assert overview_tiles == ["채택 0 건 바로 쓴다", "시범 2 건 작게 써 본다", "연구 0 건 확인을 기다린다",
                              "참고 0 건 알아만 둔다", "보류 1 건 쓰지 않는다"]


def test_filters_and_counts():
    page = render([entry("가", tags=("SW",)), entry("나", tags=("공통",)), entry("다", "보류")])
    assert '<input type="search" id="q"' in page and '<label for="q"' in page
    assert '<p id="count">판정 목록 3건 가운데 3건이 보인다</p>' in page
    pressed = [attrs for _, attrs, _ in Elements(page).ordered() if "data-filter-tag" in attrs]
    assert [a["data-filter-tag"] for a in pressed if a["aria-pressed"] == "true"] == ["전체"]
    assert "아직 채택 판정을 받은 것이 없다." in page and 'data-group="채택"' in page
    assert section(page, "radar").count('class="group-count"') == 5


def test_every_empty_note_is_hidden_and_sits_with_rows_it_speaks_for():
    page = render([entry("가"), entry("다", "보류")], [week(cards=[card()], candidates=[candidate()])])
    found = Elements(page).ordered()

    def parent(start):
        around = [(s, attrs, outer) for s, attrs, outer in found if s < start < s + len(outer)]
        return min(around, key=lambda trio: len(trio[2]))

    notes = [start for start, attrs, _ in found if "empty" in attrs.get("class", "").split()]
    assert len(notes) >= 5
    assert all("hidden" in attrs for _, attrs, _ in found if "empty" in attrs.get("class", "").split())
    for note in notes:
        assert 'class="row item' in parent(note)[2] or 'class="item news' in parent(note)[2]


def test_this_week_shows_the_latest_week():
    body = ("## 무엇인가\n\n설명\n\n## 업무 적용 분야\n\n공정 `기록`을 [정리](https://x.example/a)한다.\n\n둘째 문단\n\n"
            "## 써 보려면\n\n- 하나")
    page = render([], [week("2026-W50", [card("가", body=body, install="필요", time="10분", reason="카드 근거",
                                              scan="통과")])])
    shown = section(page, "week")
    assert "이번 주 소개 카드" in shown and "2026년 50주차" in shown and "12.7 ~ 12.13" in shown and "1건" in shown
    (row,) = rows(shown, "card")
    assert row[0]["href"] == "#item/c-2026-W50-c" and row_name(row[1]) == "가"
    detail = first_card(page)
    for text in ["badge v-시범", "작게 써 본다", "설치 필요", "처음 써 보는 데 약 10분", "AI 판정", ">가<", "한 줄",
                 "판정 이유", "카드 근거", "왜 이 판정인가", "규칙 9", RULE_CONDITIONS[9], RULES[8][2], "주소",
                 "보안 검사", "확인", "<h4>시작하는 법</h4>", "<h4>이런 분께</h4>", "둘째 문단", "공정 <code>기록</code>"]:
        assert text in detail, text
    assert 'data-home="week"' in detail
    assert "최근 소개 카드" in render([], [week("2026-W48", [card()])])
    assert "이번 주 소개 카드" not in render([], [week("2026-W48", [card()])])


def test_person_verdict_never_shows_the_computed_rule():
    kept = human("가", "보류", criteria=dict(GOOD), rule=9, rule_text=RULES[8][2])
    page = render([kept], [week("2026-W50", [card("가")])])
    for shown in (item_html(page, "가"), first_card(page)):
        assert "사람 판정" in shown and "badge v-보류" in shown and "규칙 9" not in shown
        assert RULES[8][2] not in shown
    assert "사람이 정한 판정이다." in item_html(page, "가")
    assert all(a["data-verdict"] == "보류" for a, _ in rows(page, "card"))


def test_verdict_entry_shows_everything_a_reader_needs():
    page = render([entry("가", install="필요", week="2026-W50"), human("나", checked=TODAY - timedelta(days=200))])
    item = item_html(page, "가")
    for text in ["badge v-시범", "설치 필요", "AI 판정", "확인 2026-12-11", "2026년 50주차", "왜 이 판정인가", "규칙 9",
                 RULE_CONDITIONS[9], RULES[8][2], "무엇", "근거"]:
        assert text in item
    for c in CRITERIA:
        assert esc(c["question"]) in item
    assert item.count("<dd>예</dd>") == 5 and item.count("<dd><strong>모름</strong></dd>") == 1
    assert re.search(r'id="r-[^"]+"', item) and 'data-home="radar"' in item
    (row,) = [o for a, o in rows(page, "verdict") if row_name(o) == "가"]
    assert 'data-verdict="시범"' in row and 'data-tags="SW"' in row and "무엇" in row
    person = item_html(page, "나")
    for text in ["사람 판정", "사람이 정한 판정이다.", "확인한 지 오래됨", "초기 목록"]:
        assert text in person


def test_install_wording():
    page = render([entry("가", install="필요"), entry("나", install="불필요"), entry("다")])
    assert "설치 필요" in item_html(page, "가") and "설치 없이 사용" in item_html(page, "나")
    assert "설치" not in item_html(page, "다")


def test_verdicts_are_ordered_and_named():
    page = render([entry("b", "참고"), entry("B2", "채택"), entry("a", "채택"), entry("z", "보류"),
                   entry("m", "시범")])
    found = [(attrs["data-verdict"], row_name(outer)) for attrs, outer in rows(section(page, "radar"))]
    assert found == [("채택", "a"), ("채택", "B2"), ("시범", "m"), ("참고", "b"), ("보류", "z")]


def test_groups_follow_verdict_order_and_say_when_empty():
    page = render([entry("나"), entry("가"), entry("다", "보류")])
    groups = re.findall(r'data-group="([^"]+)"', section(page, "radar"))
    assert groups == list(VERDICTS)
    assert [a["href"] for a, _ in rows(page, "verdict")] == ["#item/r-가", "#item/r-나", "#item/r-다"]
    assert [i for i in details(page)] == ["r-가", "r-나", "r-다"]
    assert "아직 채택 판정을 받은 것이 없다." in page and "아직 시범 판정을 받은 것이 없다." not in page
    assert "아직 판정이 없다." in render([])


def test_news_items_are_labelled():
    page = render([], [week("2026-W50", [], [candidate("소식 하나", relevance=4)])])
    news = items(section(page, "week"), "news")[0][1]
    for text in ["소식 하나", "도구", "공정", "설비", "설치 없이 사용", "관련도 4/5", "요약", "요약 글", "업무 연관성",
                 "관련 글"]:
        assert text in news
    assert news.count('class="on"') == 4 and "data-verdict" not in news and "<table" not in page
    assert 'data-tags="공정 설비"' in news
    assert "이 주에는 관련도 3 이상인 소식이 없다." in render([], [week("2026-W50", [card()], [])])


def panels(page, attr):
    return [(attrs, outer) for _, attrs, outer in Elements(page).ordered() if attrs.get(attr) is not None]


def three_weeks():
    return [week("2026-W50", [card("새 카드")], [candidate("새 소식")]), week("2026-W49", [card("옛 카드")]),
            week("2026-W45", [card("십일월 카드", file="n.md")])]


def test_weeks_section_has_one_panel_per_week():
    page = render([], three_weeks())
    shown = section(page, "weeks")
    links = [(attrs, outer) for attrs, outer in panels(shown, "data-week") if outer.startswith("<a")]
    assert [a["href"] for a, _ in links] == ["#weeks/2026-W50", "#weeks/2026-W49", "#weeks/2026-W45"]
    assert all("control" in a["class"].split() for a, _ in links)
    assert "2026년 45주차" in links[2][1]
    found = panels(shown, "data-week-panel")
    assert [a["data-week-panel"] for a, _ in found] == ["2026-W50", "2026-W49", "2026-W45"]
    assert [a["id"] for a, _ in found] == ["weeks/2026-W50", "weeks/2026-W49", "weeks/2026-W45"]
    assert "새 카드" in found[0][1] and "옛 카드" not in found[0][1] and "새 소식" in found[0][1]
    assert "옛 카드" in found[1][1] and "십일월 카드" in found[2][1]
    assert not any("hidden" in a for a, _ in found)          # the script hides the other panels
    assert "이 주는 소식을 모으기 전이다" in found[1][1] and "이 주는 소식을 모으기 전이다" not in found[0][1]
    assert 'href="#item/c-2026-W45-n"' in found[2][1] and "c-2026-W45-n" in details(page)
    assert 'data-home="weeks/2026-W45"' in details(page)["c-2026-W45-n"]


def test_months_section_newest_first():
    page = render([], three_weeks())
    shown = section(page, "months")
    links = [(a, o) for a, o in panels(shown, "data-month") if o.startswith("<a")]
    assert [a["href"] for a, _ in links] == ["#months/2026-12", "#months/2026-11"]
    assert "2026년 12월" in links[0][1] and "2026년 11월" in links[1][1]
    found = panels(shown, "data-month-panel")
    assert [a["data-month-panel"] for a, _ in found] == ["2026-12", "2026-11"]
    assert "새 카드" in found[0][1] and "옛 카드" in found[0][1] and "십일월 카드" not in found[0][1]
    assert "십일월 카드" in found[1][1] and "2026년 45주차" in found[1][1]


def test_month_panel_groups_cards_by_verdict():
    def make(title, **criteria):
        return card(title, file=f"{title}.md", criteria={**GOOD, **criteria})
    cards = [make("가"), make("나", proof="예"), make("다", proof="예", usable="아니오"), make("라", fit="아니오"),
             make("마", source="모름")]
    page = render([human("가", "채택")], [week("2026-W50", cards)])
    (_, panel), = panels(section(page, "months"), "data-month-panel")
    for text in ["써 볼 만한 것", "확인 중인 것", "그 밖", "2026년 50주차"]:
        assert text in panel
    assert panel.index("써 볼 만한 것") < panel.index("확인 중인 것") < panel.index("그 밖")
    good = panel[panel.index("써 볼 만한 것"):panel.index("확인 중인 것")]
    assert '<span class="row-name">가</span>' in good and "badge v-채택" in good and "한 줄" in good
    other = panel[panel.index("그 밖"):]
    assert "한 줄" not in other and "건" in other
    empty = render([], [week("2026-W50", [make("가")])])
    assert "이 달에는 아직 없다." in empty


def test_rows_follow_the_filters_and_stay_visible_without_script():
    page = render([], [week("2026-W50", [card("가")])])
    found = rows(page)
    assert {a["data-kind"] for a, _ in found} == {"card", "month"}
    assert len(found) == 4             # overview, this week, the week panel and the month panel
    assert all("hidden" not in a and a["data-tags"] == "SW" for a, _ in found)


def test_card_ids_name_the_week_so_equal_file_names_stay_unique():
    page = render([], [week("2026-W50", [card("가", file="same.md")]), week("2026-W49", [card("나", file="same.md")])])
    assert list(card_details(page)) == ["c-2026-W50-same", "c-2026-W49-same"]


def test_month_group_counts_follow_the_filters_and_say_when_nothing_matches():
    page = render([], [week("2026-W50", [card("가")])])
    (_, panel), = panels(section(page, "months"), "data-month-panel")
    good = panel[panel.index("써 볼 만한 것"):panel.index("확인 중인 것")]
    assert '<span class="group-count">1건</span>' in good and 'class="empty" hidden' in good
    assert "아직 없다" in panel[panel.index("확인 중인 것"):] and panel.count('class="empty"') == 1
    script = collect(page).code["script"]
    for name in [".group", "group-count", ".empty"]:
        assert name in script, name


def test_dead_timeline_styles_are_gone():
    style = collect(render([entry()])).code["style"]
    for name in [".timeline", ".week-body", ".span", ".week > summary", ".week::before", ".card-grid", ".excerpt"]:
        assert name not in style, name


def test_script_switches_week_and_month_panels():
    script = collect(render([entry()], three_weeks())).code["script"]
    for name in ["data-week", "data-week-panel", "data-month", "data-month-panel"]:
        assert name in script, name


def test_no_cards_means_empty_notes_in_the_sections():
    page = render([], [week("2026-W50", [], [candidate()])])
    assert "아직 소개 카드가 없다." in section(page, "week")
    assert "아직 월별 추천이 없다." in section(page, "months")
    assert "아직 월별 추천이 없다." in render([])


def test_verdict_entry_shows_its_week_label():
    page = render([entry("가", week="2026-W49")])
    assert "들어온 때 2026년 49주차" in item_html(page, "가")


def test_empty_page_says_what_is_missing():
    page = render([])
    for text in ["아직 주간 브리핑이 없다.", "아직 판정이 없다."]:
        assert text in page
    assert "아직 소개 카드가 없다." in render([], [week("2026-W50", [], [candidate()])])


def test_card_without_override_shows_computed_verdict():
    page = render([], [week(cards=[card("가", scan="통과", body="## 써 보기\n\n- 하나")])])
    shown = first_card(page)
    assert "badge v-시범" in shown and "AI 판정" in shown and "처음 써 보는 데" not in shown
    for text in ["https://x.example/c", "통과", "2026-12-10", "카드 근거", "<h4>써 보기</h4>"]:
        assert text in shown


def test_hostile_text_is_escaped_everywhere():
    bad = "<script>alert(1)</script>\"'>"
    hostile_tags = 'x" onload="y'
    page = render([entry(bad, tags=(hostile_tags, "SW"), what=bad, reason=bad)],
                  [week("2026-W50", [card(bad, one_liner=bad, time=bad, reason=bad, body=f"## 업무 적용 분야\n{bad}")],
                        [candidate(bad, summary_ko=bad, reason=bad)])])
    assert "<script>alert" not in page and page.count("<script>") == 1
    assert "onload=" not in page.replace(esc(hostile_tags), "") and "\"'>" not in page.split("<script>")[0]


def test_no_old_words_and_no_generated_tells():
    page = render([entry(), human(checked=TODAY - timedelta(days=400))],
                  [week(cards=[card()], candidates=[candidate()])])
    visible = text_of(page)
    for word in ["잠정", "확정", "이슈", "만든 날", "재확인 필요", "판정표", "후보", "→", " · "]:
        assert word not in visible, word
    assert not re.search(r"\d호|첫 호|[^가-힣]호[^가-힣환]", visible)
    assert "화면 갱신 2026-12-11" in visible and "처음이라면" in visible


def test_colours_keep_their_contrast():
    style = collect(render([entry()])).code["style"]
    light, dark = tokens(style, dark=False), tokens(style, dark=True)
    assert len(dot_colours(style)) == 5
    for t in (light, dark):
        for name in ("ink", "sub", "muted", "link"):
            assert contrast(t[name], t["surface"]) >= 4.5, name
        assert contrast(t["muted"], t["page"]) >= 4.5 and contrast(t["accent-ink"], t["accent"]) >= 4.5
        for verdict in VERDICTS:
            assert contrast(t[f"{verdict}-ink"], t[f"{verdict}-bg"]) >= 4.5, verdict
            assert contrast(t[f"{verdict}-mark"], t["surface"]) >= 3, verdict
        for stop in ("hero-a", "hero-b", "hero-c"):
            assert contrast("#ffffff", t[stop]) >= 4.5 and contrast(light["hero-sub"], t[stop]) >= 4.5
            for dot in dot_colours(style):
                assert contrast(dot, t[stop]) >= 3


def test_style_keeps_the_floor():
    style = collect(render([entry()])).code["style"]
    for token in ["prefers-color-scheme: dark", "prefers-reduced-motion", "word-break: keep-all", "tabular-nums",
                  ":focus-visible", '"Pretendard Variable", Pretendard, system-ui', '"Malgun Gothic"', ":target"]:
        assert token in style, token


def test_script_contract():
    script = collect(render([entry()])).code["script"]
    for name in ["data-filter-tag", "data-filter-verdict", "data-jump", "data-step", "data-pick", "focus", "showModal",
                 "textContent", "hidden", "aria-pressed", "disabled", "공통", "toLowerCase", "close()"]:
        assert name in script, name


def test_script_search_text_leaves_out_the_six_answers_and_the_rule_line():
    script = collect(render([entry()])).code["script"]
    assert "cloneNode(true)" in script and '".answers, .rule-line, .trial, .try, .safety"' in script
    assert "innerHTML" not in script


def test_no_script_page_is_readable():
    page = render([entry()], [week("2026-W50", [card()], [candidate()])])
    assert re.search(r'<div[^>]*id="filters"[^>]*\bhidden\b', page)
    assert not re.search(r'class="(row )?item[^"]*"[^>]*\bhidden\b', page)
    library = element(page, "library")
    assert " hidden" not in library.split(">")[0]
    assert set(details(page)) <= set(re.findall(r'<article class="detail[^"]*" id="([^"]+)"', library))
    assert 'id="criteria"' in page and "<dialog id=\"help\"" not in page


def criteria_html(page=None):
    return section(page or render(), "criteria")


def test_criteria_tab_says_the_fit_answer_in_reader_words_while_the_rubric_keeps_the_agent_pointer():
    from ax_radar.rubric import CRITERIA
    fit = next(c for c in CRITERIA if c["id"] == "fit")
    assert "CONTEXT.md" in fit["yes"]
    text = text_of(criteria_html())
    assert "이 화면의 직군 설명에 적힌 업무" in text and "CONTEXT.md" not in text


def test_entry_ids_stay_distinct_when_a_suffixed_slug_is_already_a_name():
    ids = site.entry_ids([{"name": n} for n in ("a b", "a b 2", "a-b")])
    assert len(set(ids.values())) == 3, ids
    assert ids == site.entry_ids([{"name": n} for n in ("a-b", "a b 2", "a b")])  # input order does not matter


def test_criteria_section_comes_from_rubric():
    page = render([entry()])
    help_html = criteria_html(page)
    for verdict, (meaning, action) in VERDICT_INFO.items():
        assert f"badge v-{verdict}" in help_html and esc(meaning) in help_html and esc(action) in help_html
    for c in CRITERIA:
        for key in ("question", "yes", "no", "unknown"):
            if key == "yes" and c.get("yes_items"):
                assert esc(c["yes_lead"]) in help_html and all(esc(item) in help_html for item in c["yes_items"])
            elif c["id"] == "fit" and key == "yes":
                assert esc(site.READER_FIT_YES) in help_html  # the rubric's own wording points agents to CONTEXT.md
            else:
                assert esc(c[key]) in help_html
    for _, _, sentence in RULES:
        assert esc(sentence) in help_html
    for word in ["관련도", "설치 필요", "공통", "AI 판정", "사람 판정", "확인한 지 오래됨"]:
        assert word in help_html
    assert re.search(r'<a class="help-link" href="#criteria">.*판정 기준 보기</a>', page)


def test_criteria_lists_verdicts_in_order():
    help_html = between(criteria_html(), '<dl class="terms legend">', "</dl>")
    positions = [help_html.index(f'<span class="badge v-{v}">{v}</span>') for v in VERDICT_INFO]
    assert positions == sorted(positions)


def test_criteria_numbers_questions_and_shows_conditions():
    help_html = criteria_html()
    for number, c in enumerate(CRITERIA, start=1):
        assert f"{number}. {esc(c['question'])}" in help_html
    for number, verdict, sentence in RULES:
        row = re.search(rf"<li[^>]*>.*?{re.escape(esc(RULE_CONDITIONS[number]))}.*?</li>", help_html).group(0)
        assert row.index(esc(RULE_CONDITIONS[number])) < row.index(f"badge v-{verdict}") < row.index(esc(sentence))
        assert f"규칙 {number}" in row
    assert "처음 맞는 것" in help_html


def test_why_shows_condition_numbers_and_bold_non_yes():
    criteria = dict(GOOD, source="모름", proof="모름")
    item = item_html(render([entry("가", "연구", criteria=criteria, rule=7, rule_text=RULES[6][2])]), "가")
    why = between(item, '<details class="why">', "</details>")
    assert "규칙 7" in why and RULE_CONDITIONS[7] in why and RULES[6][2] in why
    for number, c in enumerate(CRITERIA, start=1):
        assert f"{number}. {esc(c['question'])}" in why
    assert why.count("<dd><strong>모름</strong></dd>") == 2 and why.count("<dd>예</dd>") == 4
    assert "<strong>예</strong>" not in why


def test_card_detail_shows_rule_and_one_liner_line():
    shown = first_card(render([], [week(cards=[card()])]))
    assert RULE_CONDITIONS[9] in shown and "규칙 9" in shown
    assert '<p class="one-liner">한 줄</p>' in shown


@pytest.fixture
def repo(tmp_path):
    shutil.copy(ROOT / "radar.yaml", tmp_path / "radar.yaml")
    shutil.copytree(ROOT / "data", tmp_path / "data")
    shutil.copytree(ROOT / "issues", tmp_path / "issues")
    return tmp_path


def test_site_command(repo, capsys):
    assert main(["--root", str(repo), "site"], now=NOW) == 0
    out = capsys.readouterr().out
    count = len(__import__("ax_radar.render", fromlist=["x"]).load_radar(repo / "radar.yaml"))
    weeks = len([path for path in (repo / "issues").iterdir() if path.is_dir()])
    assert out == f"화면 생성: site/index.html (판정 {count}건, 주간 브리핑 {weeks}개)\n"
    first = (repo / "site" / "index.html").read_bytes()
    assert b"\r\n" not in first
    assert main(["--root", str(repo), "site"], now=NOW) == 0
    assert (repo / "site" / "index.html").read_bytes() == first


def test_build_site_on_real_repo():
    from ax_radar.cli import Context
    page, verdicts, issues = build_site(Context(root=ROOT, now=NOW, fetch=None))
    check_structure(page)
    assert verdicts > 0 and issues >= 1
    assert len(rows(section(page, "overview"))) <= 5


def test_overview_steps_link_to_their_sections():
    page = render([entry()], [week("2026-W50", [card()])])
    steps = between(page, '<ol class="steps">', "</ol>")
    assert '<a href="#week">소개 카드를 읽는다</a>' in steps and '<a href="#radar">써도 되는지 판정을 본다</a>' in steps
    assert re.search(r"<[a-z]+[^>]*\bdata-step\b[^>]*>내 직군을 고른다<", steps) and "<a" not in steps.split("</li>")[0]
    style = collect(page).code["style"]
    assert re.search(r"\.steps a[^{]*\{[^}]*color: #ffffff", style) and contrast("#ffffff", tokens(style, False)["hero-c"]) >= 4.5


def test_crowded_caption_counts_only_the_five_verdicts():
    assert "자리가 모자라" not in render([entry("가", "기타"), entry("나")])


def test_dots_are_all_in_by_two_seconds():
    page = render([human(f"{v}{i:02d}", v) for v in VERDICTS for i in range(site.scope_capacity(VERDICTS.index(v)))])
    delays = [float(d) for d in re.findall(r"animation-delay:(\d+\.\d\d)s", page)]
    assert len(delays) == sum(site.scope_capacity(r) for r in range(5))
    assert max(delays) + site.BLIP_TIME <= 2.0
    style = collect(page).code["style"]
    assert f"blip {round(site.BLIP_TIME * 1000)}ms" in style and f"sweep {site.SWEEP_TIME}s" in style


TRIAL = {"needs": ["Python 3.11"], "setup": ["pip install x"], "check": "x --version", "prompt": "x로 파일을 정리해 줘"}
VERIFIED = {"verified": "2026-12-01", "verified_on": "Windows 11", "verified_result": "x 1.0 설치됨"}


def try_buttons(page):
    return [(a, o) for a, o in panels(page, "data-trial") if o.startswith("<button")]


def trial_card(title="도구", trial=None, **extra):
    return card(title, **{"file": f"{title}.md", "trial": dict(TRIAL if trial is None else trial), **extra})


def folded(page):
    return [outer for _, attrs, outer in Elements(page).ordered()
            if attrs.get("class") == "trial" and outer.startswith("<details")]


def test_try_button_only_on_tryable_verdicts_with_a_trial():
    study = trial_card("연구", criteria={**GOOD, "source": "모름"}, verdict="연구")
    cards = [trial_card("채택", verdict="채택"), trial_card("시범"), study,
             trial_card("참고", verdict="참고"), trial_card("보류", verdict="보류"), card("없음", file="n.md", verdict="채택")]
    page = render([], [week("2026-W50", cards)])
    shown = card_details(page)
    ids = [a["data-trial"] for a, _ in try_buttons("".join(shown.values()))]
    assert ids == ["c-2026-W50-채택", "c-2026-W50-시범", "c-2026-W50-연구"]
    assert all(a["data-trial"] in shown[a["data-trial"]] for a, _ in try_buttons("".join(shown.values())))
    assert all("바로 써 보기" in o and "control" in a["class"].split() for a, o in try_buttons(page))
    assert len(folded(page)) == 3
    assert all("data-trial" not in shown[f"c-2026-W50-{name}"] for name in ("참고", "보류", "n"))
    assert all("details class=\"trial\"" not in shown[f"c-2026-W50-{name}"] for name in ("참고", "보류", "n"))
    marked = {a["href"] for a, o in rows(section(page, "week")) if 'class="row-try"' in o}
    assert marked == {"#item/c-2026-W50-채택", "#item/c-2026-W50-시범", "#item/c-2026-W50-연구"}


def test_person_verdict_decides_whether_the_card_has_a_try_button():
    page = render([human("도구", "보류")], [week("2026-W50", [trial_card("도구")])])
    assert not try_buttons(page)
    page = render([human("도구", "채택")], [week("2026-W50", [trial_card("도구", verdict="참고")])])
    assert len(try_buttons(first_card(page))) == 1


def test_folded_trial_has_three_steps_and_reads_without_script():
    page = render([], [week("2026-W50", [trial_card("도구")])])
    (fold,) = folded(page)
    for text in ["미리 해 본 결과", "내 PC에 설치하고 점검하기", "써 보기 예시", "아직 설치해 검증하지 않았다"]:
        assert text in fold
    assert fold.index("미리 해 본 결과") < fold.index("내 PC에 설치하고 점검하기") < fold.index("써 보기 예시")
    assert fold.count("data-copy") == 2
    assert not re.search(r'<details class="trial"[^>]*\bhidden\b', fold)
    verified = render([], [week("2026-W50", [trial_card("도구", trial={**TRIAL, **VERIFIED})])])
    (fold,) = folded(verified)
    for text in ["2026-12-01", "Windows 11", "x 1.0 설치됨"]:
        assert text in fold
    assert "아직 설치해 검증하지 않았다" not in fold


def test_drawer_shows_setup_and_check_commands_as_visible_code_blocks():
    page = render([], [week("2026-W50", [trial_card("도구")])])
    (detail,) = [outer for _, attrs, outer in Elements(page).ordered()
                 if "detail" in attrs.get("class", "").split() and outer.startswith("<article")]
    (fold,) = folded(page)
    outside = detail.replace(fold, "")
    assert 'class="code"' in outside and "data-copy" not in outside.split("설치와 확인 명령")[1].split("</section>")[0]
    assert "설치와 확인 명령" in outside
    assert esc(TRIAL["setup"][0]) in outside and 'class="copy"' in outside
    assert "설치와 확인 명령" not in fold and detail.count("설치와 확인 명령") == 1  # shown once, not again in the fold


def test_anchor_refuses_a_non_http_url():
    assert site._anchor("가", "javascript:alert(1)") == "가"
    assert 'href="https://x.example/"' in site._anchor("가", "https://x.example/")


def test_modifier_clicks_do_not_count_toward_drawer_depth():
    script = collect(full_page()).code["script"]
    click = script.split('document.addEventListener("click"', 1)[1].split("});", 1)[0]
    for key in ("ctrlKey", "metaKey", "shiftKey", "altKey"):
        assert key in click


def test_try_instruction_is_the_agent_prompt_escaped():
    done = trial_card("도구", trial={**TRIAL, "prompt": 'x로 "a<b>" 정리해 줘'})
    page = render([], [week("2026-W50", [done])])
    (fold,) = folded(page)
    pres = re.findall(r"<pre>(.*?)</pre>", fold, re.S)
    assert pres[0] == esc(agent_prompt(done, "시범", []))
    assert pres[1] == esc(done["trial"]["prompt"]) and "<b>" not in fold


def test_study_card_lists_the_unknown_questions_in_its_instruction():
    study = trial_card("연구", criteria={**GOOD, "source": "모름", "clean": "모름"}, verdict="연구")
    page = render([], [week("2026-W50", [study])])
    (fold,) = folded(page)
    asked = [f"질문 {n}({CRITERIA[n - 1]['question']})" for n in (3 + 1, 4 + 1)]
    assert pres_of(fold)[0] == esc(agent_prompt(study, "연구", asked))
    assert "남은 것" in fold and all(esc(q) in fold for q in asked)


def pres_of(fold):
    return re.findall(r"<pre>(.*?)</pre>", fold, re.S)


def test_try_popup_is_one_dialog_filled_by_the_script():
    page = render([], [week("2026-W50", [trial_card("도구")])])
    dialogs = [(a, o) for _, a, o in Elements(page).ordered() if a.get("id") == "trial"]
    assert len(dialogs) == 1 and dialogs[0][1].startswith("<dialog") and "open" not in dialogs[0][0]
    assert "close-trial" in dialogs[0][1] and "닫기" in dialogs[0][1]
    script = collect(page).code["script"]
    for name in ["navigator.clipboard.writeText", "data-trial", "data-copy", "cloneNode(true)", "showModal", "selectNodeContents"]:
        assert name in script, name
    assert "innerHTML" not in script
    assert 'id="trial"' not in render([], [week("2026-W50", [card()])])


def test_verdict_entry_gets_the_try_button_of_the_card_with_the_same_name():
    cards = [trial_card("Tool", file="tool.md")]
    page = render([entry("tool", "시범"), entry("다른", "시범")], [week("2026-W50", cards)])
    (button,) = try_buttons(item_html(page, "tool"))
    assert button[0]["data-trial"] == "c-2026-W50-tool" and "바로 써 보기" in button[1]
    assert 'href="#item/c-2026-W50-tool"' in item_html(page, "tool")      # and a way to its card
    assert "data-trial" not in item_html(page, "다른")
    marked = [row_name(o) for a, o in rows(section(page, "radar")) if 'class="row-try"' in o]
    assert marked == ["tool"]
    plain = render([entry("tool", "참고")], [week("2026-W50", [trial_card("Tool", verdict="참고")])])
    assert not try_buttons(plain)


def test_card_text_is_split_into_labelled_blocks():
    body = "## 무엇인가\n\n설명\n\n## 써 보려면\n\n- 하나\n- 둘"
    page = render([], [week("2026-W50", [card("가", body=body)])])
    shown = first_card(page)
    blocks = re.findall(r'<section class="block[^"]*">(.*?)</section>', shown, re.S)
    assert len(blocks) == 2 and blocks[0].startswith("<h4>이런 일을 해 준다</h4>") and "<li>둘</li>" in blocks[1]
    assert "max-width: var(--measure)" in collect(page).code["style"]


def test_month_row_marks_the_try_of_its_own_card():
    page = render([], [week("2026-W50", [trial_card("도구"), card("없는 것", file="n.md")])])
    months = section(page, "months")
    assert [a["href"] for a, o in rows(months) if 'class="row-try"' in o] == ["#item/c-2026-W50-도구"]


def test_criteria_is_titled_blocks_each_a_list():
    help_html = criteria_html()
    titles = ["판정이란", "여섯 질문", "규칙 순서", "판정별 뜻"]
    positions = [help_html.index(f"<h3>{t}</h3>") for t in titles]
    assert positions == sorted(positions)
    blocks = re.findall(r'<section class="block">(.*?)</section>', help_html, re.S)
    assert len(blocks) >= 4 and all(re.search(r"<(ul|ol|dl)\b", b) for b in blocks)


def test_trial_commands_are_a_copyable_code_block():
    page = render([], [week("2026-W50", [trial_card("도구")])])
    (fold,) = folded(page)
    block = ('<div class="code"><pre><code>pip install x\nx --version</code></pre>'
             '<button type="button" class="copy" hidden>복사</button></div>')
    assert page.count(block) == 1 and block not in fold  # in the card body once, not again in the fold
    assert fold.count("data-copy") == 2
    style, script = collect(page).code["style"], collect(page).code["script"]
    assert ".copy" in style and "복사됨" in script and page.count("<script>") == 1


def test_card_text_links_open_in_a_new_tab():
    body = "## 출처\n\n공식 문서는 https://x.example/doc 이다. `x --help`도 본다."
    shown = first_card(render([], [week(cards=[card("가", body=body)])]))
    assert '<a href="https://x.example/doc" target="_blank" rel="noopener noreferrer">' in shown
    assert "<code>x --help</code>" in shown


# --- v0.6: no review request, the radar keeps sweeping, skill badge ---


def test_the_review_request_section_is_gone():
    page = render([entry()], [week("2026-W50", [card()])])
    assert "검토 요청" not in page and 'id="request"' not in page and "도구 이름과 주소를" not in page
    assert ".request" not in collect(page).code["style"]


def test_the_sweep_loops_and_stays_off_for_reduced_motion():
    style = collect(render()).code["style"]
    rule = re.search(r"@media \(prefers-reduced-motion: no-preference\) \{(.*?)\n\}", style, re.S).group(1)
    assert re.search(r"\.sweep \{ animation: sweep [^;]*\binfinite;", rule)
    assert ".sweep { animation" not in style.replace(rule, "")


BADGE = "스킬로 바로 사용"


def skilled(title="스킬 도구", kind="skills", skills=3, url="https://github.com/own/repo", **extra):
    return card(title, url=url, file=f"{title}.md", evidence={"repo": {"kind": kind, "skills": skills}}, **extra)


def test_skill_badge_on_row_and_drawer_of_the_card_and_its_verdict_entry():
    page = render([entry("스킬 도구")], [week("2026-W50", [skilled()])])
    assert BADGE in section(page, "week") and BADGE in section(page, "overview") and BADGE in section(page, "radar")
    assert BADGE in first_card(page) and BADGE in item_html(page, "스킬 도구")
    assert "SKILL.md 폴더 3개" in first_card(page)
    page = render([entry("스킬 도구")], [week("2026-W50", [skilled()])])
    (row,) = [o for a, o in rows(section(page, "week"))]
    assert 'class="row-skill"' in row


@pytest.mark.parametrize("evidence", [None, {}, {"repo": {"kind": "none", "skills": 0}}, {"repo": "skills"},
                                      {"repo": {"kind": ["skills"]}}, {"repo": {"kind": "other"}}, "text"])
def test_no_skill_badge_without_skill_evidence(evidence):
    extra = {} if evidence is None else {"evidence": evidence}
    page = render([entry("도구")], [week("2026-W50", [card("도구", **extra)])])
    assert BADGE not in page and "row-skill" not in page.split("</style>")[1]


def test_install_block_by_kind():
    market = first_card(render([], [week("2026-W50", [skilled(kind="marketplace")])]))
    assert "/plugin marketplace add own/repo" in market
    plugin = first_card(render([], [week("2026-W50", [skilled(kind="plugin")])]))
    assert 'href="https://github.com/own/repo#readme"' in plugin and "marketplace add" not in plugin
    skills = first_card(render([], [week("2026-W50", [skilled(kind="skills")])]))
    assert "git clone https://github.com/own/repo" in skills and "~/.claude/skills/" in skills


def test_skill_install_block_needs_a_github_address_but_the_badge_stays():
    page = first_card(render([], [week("2026-W50", [skilled(url="https://x.example/a")])]))
    assert BADGE in page and "git clone" not in page and "marketplace add" not in page


def test_skill_evidence_is_escaped_and_the_owner_is_checked():
    page = first_card(render([], [week("2026-W50", [skilled(kind="marketplace", skills="<b>x</b>",
                                                            url="https://github.com/a<b>/r")])]))
    assert "<b>x" not in page and "marketplace add" not in page


def test_load_issues_attaches_evidence_and_survives_bad_files(tmp_path):
    cards = tmp_path / "issues" / "2026-W50" / "cards"
    evidence = tmp_path / "issues" / "2026-W50" / "evidence"
    cards.mkdir(parents=True)
    evidence.mkdir()
    source = ROOT / "issues"
    sample = next(source.glob("*/cards/*.md"))
    for name in ("a", "b", "c"):
        shutil.copy(sample, cards / f"{name}.md")
    (evidence / "a.yaml").write_text("repo:\n  kind: skills\n  skills: 2\n", encoding="utf-8")
    (evidence / "b.yaml").write_text("repo: [unclosed\n", encoding="utf-8")
    found = {c["file"]: c["evidence"] for c in load_issues(tmp_path, [], [])[0]["cards"]}
    assert found == {"a.md": {"repo": {"kind": "skills", "skills": 2}}, "b.md": {}, "c.md": {}}


# -- v0.6.1: card detail for readers who are not developers, and the safety summary --------------

NEW_BODY = ("## 이런 일을 해 준다\n\n- 색인을 만든다.\n  예: 폴더에서 돌리면 → 색인이 생긴다.\n\n"
            "## 이런 분께\n\n- **SW:** 영향 범위를 묻는다.\n\n"
            "## 써 보면 이렇게\n\n입력: 함수 하나를 골라 묻는다.\n결과: 호출 위치가 파일별로 나온다.\n\n"
            "## 쓰기 전에 알아 둘 것\n\n- 통계를 끈다.\n\n"
            "## 시작하는 법\n\n설치가 필요하다.\n\n1. 설치한다.\n2. 연결한다.\n\n"
            "## 자주 묻는 질문\n\n- **코드가 밖으로 나가나?** 내 PC에 둔다.\n\n"
            "## 판정과 근거\n\n- 지금 쓸 수 있는 물건인가: 예. 근거 글.\n\n"
            "## 출처\n\n- [저장소](https://github.com/own/repo) (2026-12-12)\n")
OLD_BODY = ("머리 글이다.\n\n## 무엇인가\n\n옛 설명이다.\n\n## 업무 적용 분야\n\n옛 분야다.\n\n## 써 보려면\n\n옛 방법이다.\n\n"
            "## 판정과 근거\n\n- 옛 근거다.\n\n## 주의\n\n옛 주의다.\n\n## 따로 붙인 절\n\n덧붙인 글이다.\n\n"
            "## 출처\n\n- 옛 출처다.\n")
CLEAN_EVIDENCE = {
    "repo": {"license": "MIT", "last_commit": "2026-12-01", "kind": "none", "skills": 0, "archived": "아니오",
             "advisories": "없음", "advisories_open": 0},
    "scan": {"applies": "아니오"},
    "deps": {"applies": "예", "vulns": 3, "high": 1, "critical": 0, "runtime_critical": 0},
    "net": {"checked": "예", "telemetry": [], "model_hosts": [], "model_sdks": [], "hosts": [], "opt_out": [],
            "signals": 0, "truncated": "아니오"},
}
FLAGGED_EVIDENCE = {**CLEAN_EVIDENCE, "repo": {**CLEAN_EVIDENCE["repo"], "kind": "skills", "skills": 2},
                    "scan": {"applies": "예", "tool": "SkillSpector", "recommendation": "DO_NOT_INSTALL",
                             "code_critical": 2, "code_high": 1, "complete": "예", "coverage": 100.0}}


def fold(detail, title):
    """The folded part of a card detail whose summary is this title."""
    (found,) = [outer for _, attrs, outer in Elements(detail).ordered()
                if outer.startswith("<details") and f"<summary>{title}</summary>" in outer]
    return found


def test_card_sections_keep_new_and_old_names_together():
    assert [name for name, _ in site.CARD_SECTIONS] == ["이런 일을 해 준다", "이런 분께", "써 보면 이렇게",
                                                       "쓰기 전에 알아 둘 것", "시작하는 법", "자주 묻는 질문",
                                                       "판정과 근거", "출처"]
    old = dict(site.CARD_SECTIONS)
    assert old["이런 일을 해 준다"] == ("무엇인가",) and old["이런 분께"] == ("업무 적용 분야",)
    assert old["쓰기 전에 알아 둘 것"] == ("주의",) and old["시작하는 법"] == ("써 보려면",)


def test_card_detail_follows_the_reading_order():
    shown = first_card(render([], [week("2026-W50", [card("가", url="https://github.com/own/repo", body=NEW_BODY,
                                                          evidence=CLEAN_EVIDENCE)])]))
    order = ["<h4>이런 일을 해 준다</h4>", "<h4>이런 분께</h4>", "<h4>써 보면 이렇게</h4>", "<h4>쓰기 전에 알아 둘 것</h4>",
             "<h4>안전한가</h4>", "<h4>시작하는 법</h4>", "<h4>자주 묻는 질문</h4>", "<summary>판정과 근거</summary>",
             "<summary>출처</summary>"]
    positions = [shown.index(text) for text in order]
    assert positions == sorted(positions)
    for title in ("판정과 근거", "출처"):
        part = fold(shown, title)
        assert not re.match(r"<details[^>]*\bopen\b", part), title
    grounds = fold(shown, "판정과 근거")
    assert "판정 이유" in grounds and "카드 근거" in grounds and "근거 글." in grounds and "왜 이 판정인가" in grounds
    assert "2026-12-10" in grounds                                          # the date the card was checked
    assert 'href="https://github.com/own/repo"' in fold(shown, "출처")
    assert '<span class="more">예: 폴더에서 돌리면 → 색인이 생긴다.</span>' in shown
    assert "<strong>SW:</strong>" in shown and "<ol>" in shown
    assert '<dl class="example">' in shown and "<dt>입력</dt>" in shown and "<dt>결과</dt>" in shown


def test_safety_section_is_built_from_the_evidence():
    page = render([], [week("2026-W50", [card("가", url="https://github.com/own/repo", body=NEW_BODY,
                                              scan="미검사", evidence=FLAGGED_EVIDENCE)])])
    shown = first_card(page)
    head = between(shown, '<header class="detail-head">', "</header>")
    assert "status s-read" in head and "사람이 읽어야 함" in head          # the small signal next to the verdict
    safety_part = between(shown, '<section class="safety', "</section>")
    assert "사람이 읽어야 함" in safety_part and "보안 검사" in safety_part
    rows_part = fold(safety_part, "점검 항목 보기")
    for name in ("저장소 상태", "보안 검사", "의존성", "외부 전송"):
        assert name in rows_part
    assert not re.match(r"<details[^>]*\bopen\b", rows_part)
    assert rows_part.index("보안 검사") < rows_part.index("저장소 상태")      # what needs a reader comes first
    assert "미검사" not in shown


def test_clean_evidence_reads_as_no_problem_and_skill_scan_as_not_applicable():
    shown = first_card(render([], [week("2026-W50", [card("가", url="https://github.com/own/repo",
                                                          evidence=CLEAN_EVIDENCE)])]))
    assert "status s-ok" in shown and "문제 없음" in shown and "스킬 폴더가 없다" in shown and "미검사" not in shown


def test_unchecked_word_only_without_evidence():
    bare = first_card(render([], [week("2026-W50", [card("가", url="https://x.example/c", scan="미검사")])]))
    assert "미검사" in bare and "GitHub 저장소가 아니라 자동 점검 대상이 아니다" in bare and "status s-none" in bare
    github = first_card(render([], [week("2026-W50", [card("가", url="https://github.com/own/repo", scan="미검사")])]))
    assert "아직 자동 점검을 하지 않았다" in github and "status s-unknown" in github
    other = first_card(render([], [week("2026-W50", [card("가", url="https://x.example/c", scan="통과")])]))
    assert "미검사" not in other
    checked = first_card(render([], [week("2026-W50", [card("가", url="https://github.com/own/repo", scan="미검사",
                                                            evidence=CLEAN_EVIDENCE)])]))
    assert "미검사" not in checked


def test_card_with_only_old_section_names_shows_everything():
    shown = first_card(render([], [week("2026-W50", [card("가", body=OLD_BODY)])]))
    for text in ["머리 글이다.", "옛 설명이다.", "옛 분야다.", "옛 방법이다.", "옛 근거다.", "옛 주의다.", "덧붙인 글이다.",
                 "옛 출처다.", "<h4>따로 붙인 절</h4>", "<h4>이런 일을 해 준다</h4>", "<h4>쓰기 전에 알아 둘 것</h4>"]:
        assert text in shown, text
    assert shown.index("옛 주의다.") < shown.index("옛 방법이다.")        # the new order, not the file's
    assert "옛 근거다." in fold(shown, "판정과 근거") and "옛 출처다." in fold(shown, "출처")


def test_status_colours_and_text_style_are_shared_names():
    style = collect(render([entry()])).code["style"]
    light, dark = tokens(style, dark=False), tokens(style, dark=True)
    for t in (light, dark):
        for state in ("ok", "read", "unknown", "na"):
            assert contrast(t[f"status-{state}-ink"], t[f"status-{state}-bg"]) >= 4.5, state
            assert contrast(t[f"status-{state}-ink"], t["surface"]) >= 4.5, state
    for name in ("--measure", "--leading", "--text-title", "--text-subtitle", "--text-body", "--text-aux"):
        assert f"{name}:" in style, name
    for selector in (".prose", ".status", ".s-ok", ".s-read", ".s-unknown", ".s-na", ".t-aux"):
        assert selector in style, selector


def test_trial_still_works_with_the_new_layout():
    page = render([entry("Tool")], [week("2026-W50", [trial_card("Tool", body=NEW_BODY)])])
    shown = first_card(page)
    assert "바로 써 보기" in shown and try_buttons(page)
    assert shown.index("<h4>시작하는 법</h4>") < shown.index('<details class="trial">') < shown.index(
        "<summary>판정과 근거</summary>")


# -- v0.6.2 Task 1: fixed addresses, criteria tab, card detail text shape --------------------------


def test_entry_ids_follow_the_slug_rule():
    ids = site.entry_ids([{"name": "Graphify"}, {"name": "MCP 공식 참조 서버 v2.7.0 (git, fetch, time)"},
                          {"name": "!!!"}, {"name": "???"}, {"name": "a b"}, {"name": "a-b"}, {"name": "Z__z"}])
    assert ids["Graphify"] == "r-graphify"
    assert ids["MCP 공식 참조 서버 v2.7.0 (git, fetch, time)"] == "r-mcp-공식-참조-서버-v2-7-0-git-fetch-time"
    assert ids["!!!"] == "r-entry" and ids["???"] == "r-entry-2"
    assert ids["a b"] == "r-a-b" and ids["a-b"] == "r-a-b-2"
    assert ids["Z__z"] == "r-z-z"


def test_a_name_keeps_its_address_when_the_verdict_changes():
    before = render([entry("가", "시범"), entry("나", "채택"), entry("다", "보류")])
    after = render([entry("가", "보류"), entry("나", "시범"), entry("다", "채택")])
    def hrefs(page):
        return {row_name(outer): attrs["href"] for attrs, outer in rows(page, "verdict")}
    assert hrefs(before) == hrefs(after) == {"가": "#item/r-가", "나": "#item/r-나", "다": "#item/r-다"}
    assert not re.search(r"item/v\d", before) and not re.search(r'id="v\d', before)


def test_every_place_of_an_entry_uses_the_same_address():
    entries = [entry("Tool"), entry("Other", "채택")]
    page = render(entries, [week("2026-W50", [trial_card("Tool", body=NEW_BODY)])])
    blips = re.findall(r'<a class="blip [^"]*" href="(#item/[^"]+)"', page)
    assert sorted(blips) == sorted(attrs["href"] for attrs, _ in rows(section(page, "radar")))
    assert set(details(page)) >= {"r-tool", "r-other"}
    detail = details(page)["r-tool"]
    assert re.search(r'<a class="control" href="#item/c-2026-W50-[^"]+">소개 카드 보기</a>', detail)
    assert 'aria-labelledby="r-tool-title"' in detail and 'id="r-tool-title"' in detail


def test_criteria_rule_rows_have_one_shape_and_the_badge_cannot_shrink():
    page = render([entry()])
    help_html = criteria_html(page)
    rules = re.findall(r'<li class="rule">.*?</li>', between(help_html, '<ol class="rules">', "</ol>"), re.S)
    assert len(rules) == len(RULES)
    shapes = {re.sub(r"v-\S+?\"", 'v-x"', re.sub(r">[^<]*<", "><", rule)) for rule in rules}
    assert len(shapes) == 1
    for number, verdict, sentence in RULES:
        rule = rules[number - 1]
        assert rule.index("rule-when") < rule.index("rule-badge") < rule.index("rule-then")
        assert rule.count('class="badge') == 1
    style = collect(page).code["style"]
    blocks = " ".join(re.findall(r"\.rules \.badge[^{]*\{([^}]*)\}", style))
    assert "flex-shrink: 0" in blocks and "white-space: nowrap" in blocks


def test_criteria_question_five_lists_its_three_conditions_and_names_no_file():
    help_html = criteria_html()
    assert "CONTEXT.md" not in text_of(help_html)
    start = help_html.index("5. ")
    block = help_html[start:help_html.index("</div>", start)]
    assert block.count("<li>") == 3 + 3                     # the three answers, three of them inside 예 as a list
    yes_list = between(block, '<ul class="yes-items">', "</ul>")
    assert yes_list.count("<li>") == 3
    assert "최근 1년 안에 갱신" in yes_list and "고쳐지지 않은 보안 문제" in yes_list and "보안 검사 결과" in yes_list


def test_verdict_meanings_and_words_share_one_definition_list_shape():
    help_html = criteria_html()
    assert help_html.count('<dl class="terms') == 2
    for name in ("legend", "words"):
        part = between(help_html, f'<dl class="terms {name}">', "</dl>")
        assert part.count("<dt>") == part.count("<dd>") >= 4
        assert re.fullmatch(r"(?s)<dl[^>]*>\s*(<dt>.*?</dt>\s*<dd>.*?</dd>\s*)+</dl>", part)
    assert "<dt>관련도</dt>" in help_html and 'class="do"' in help_html


def test_row_summary_shows_two_lines_on_every_width():
    style = collect(render([entry()])).code["style"]
    base = re.search(r"\n\.row-line \{([^}]*)\}", style).group(1)
    assert "-webkit-line-clamp: 2" in base and "white-space: nowrap" not in base


GROUND_BODY = ("## 판정과 근거\n\n"
               "- 지금 쓸 수 있는 물건인가: 예. v1.6.7이 나와 있다. https://github.com/own/repo/releases/tag/v1.6.7\n"
               "- 업무에 쓸 곳이 있는가: 예. SW 직군에 댈 수 있다.\n"
               "- 사내 자료를 밖으로 보내지 않고 쓸 수 있는가: 예. 내 PC에서 돈다. (https://github.com/own/repo#telemetry)\n"
               "- 출처와 이용 조건이 확인되는가: 예. MIT이다.\n"
               "- 알려진 결격 사유가 없는가: 모름. 보안 검사 결과가 없다.\n"
               "- 사내에서 써 보고 효과를 확인했는가: 모름. 아직 써 보지 않았다.\n\n"
               "## 출처\n\n- [저장소](https://github.com/own/repo) (2026-12-12)\n")


def test_why_shows_each_question_once_with_its_grounds_and_short_source_links():
    criteria = dict(GOOD, clean="모름")
    shown = first_card(render([], [week("2026-W50", [card("가", body=GROUND_BODY, criteria=criteria)])]))
    grounds = fold(shown, "판정과 근거")
    for c in CRITERIA:
        assert grounds.count(esc(c["question"])) == 1, c["question"]
    assert "<strong>모름</strong>" in grounds and "v1.6.7이 나와 있다." in grounds
    assert ">https://" not in grounds and grounds.count(">출처</a>") == 2
    assert 'href="https://github.com/own/repo/releases/tag/v1.6.7"' in grounds
    assert "규칙 9" in grounds                                   # the rule line stays


def test_why_keeps_the_card_text_it_cannot_split():
    shown = first_card(render([], [week("2026-W50", [card("가", body=OLD_BODY)])]))
    assert "옛 근거다." in fold(shown, "판정과 근거") and "6. " in fold(shown, "판정과 근거")


NET_EVIDENCE = {**CLEAN_EVIDENCE, "net": {**CLEAN_EVIDENCE["net"], "signals": 3, "tags": [
    "AI.Library.GenerativeAI", "CloudServices.Code.CI.Microsoft.Azure", "OS.Network.Connection.Http"]}}


def test_safety_sentence_has_no_tag_names_and_the_tags_sit_in_a_fold():
    shown = first_card(render([], [week("2026-W50", [card("가", url="https://github.com/own/repo", body=NEW_BODY,
                                                          evidence=NET_EVIDENCE)])]))
    rows_part = fold(between(shown, '<section class="safety', "</section>"), "점검 항목 보기")
    (tags,) = re.findall(r'<details class="fold check-tags">.*?</details>', rows_part, re.S)
    assert "<summary>분석기가 찾은 표시 3개 보기</summary>" in tags
    assert not re.match(r"<details[^>]*\bopen\b", tags)
    for name in ("AI.Library.GenerativeAI", "CloudServices.Code.CI.Microsoft.Azure", "OS.Network.Connection.Http"):
        assert name in tags
    outside = rows_part.replace(tags, "")
    assert "AI.Library." not in outside and "CloudServices." not in outside and "OS.Network." not in outside


def warn_block(count):
    items = "\n".join(f"- 알아 둘 것 {n}." for n in range(1, count + 1))
    body = f"## 쓰기 전에 알아 둘 것\n\n{items}\n\n## 시작하는 법\n\n설치한다.\n"
    shown = first_card(render([], [week("2026-W50", [card("가", body=body)])]))
    return between(shown, '<section class="block block-warn">', "</section>")


def test_long_cautions_show_four_and_fold_the_rest():
    six = warn_block(6)
    folded = fold(six, "더 보기(2개)")
    assert folded.count("<li>") == 2 and "알아 둘 것 5." in folded and "알아 둘 것 6." in folded
    assert six.replace(folded, "").count("<li>") == 4 and not re.match(r"<details[^>]*\bopen\b", folded)
    assert "<details" not in warn_block(5) and warn_block(5).count("<li>") == 5


def test_card_skill_forbids_commands_inside_start_sentences():
    text = (ROOT / "skills" / "radar-card" / "SKILL.md").read_text(encoding="utf-8")
    assert "시작하는 법의 문장 안에 명령을 넣지 않는다. 명령은 명령 상자에만 둔다." in text
