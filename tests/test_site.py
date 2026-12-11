import html
import re
import shutil
from datetime import date, timedelta
from html.parser import HTMLParser

import pytest

from ax_radar import site
from ax_radar.cli import build_site, main
from ax_radar.issue import week_candidates
from ax_radar.rubric import CRITERIA, RULE_CONDITIONS, RULES, VERDICT_INFO
from ax_radar.site import link, load_issues, md_to_html, render_site
from ax_radar.store import read_jsonl
from helpers import NOW, ROOT

TODAY = date(2026, 12, 11)
ALLOWED_TAGS = set("html head meta title style body h1 h2 h3 h4 p nav button section ul li a code span script "
                   "details summary dialog input header footer main ol dl dt dd strong label div".split())
ALLOWED_ATTRS = set("lang charset http-equiv content name type data-tags id class href rel target "
                    "data-filter-tag data-filter-verdict data-kind data-verdict hidden for open aria-label "
                    "placeholder aria-pressed role".split())
BANNED_WORDS = ["fetch", "XMLHttpRequest", "sendBeacon", "WebSocket", "EventSource", "import", "url(", "http", "//",
                "location", "window.open", "document.cookie", "Storage",
                "innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval("]
VOID = {"meta", "input", "br", "img", "hr", "link"}
GOOD = {"usable": "예", "fit": "예", "data": "예", "source": "예", "clean": "예", "proof": "모름"}
EMPTY_NOTE = '<p class="empty" hidden>고른 조건에 맞는 것이 없다. 직군이나 판정을 전체로 바꿔 본다.</p>'


class Collector(HTMLParser):
    """Tags, attributes, links, inline code and visible text of a page."""

    def __init__(self):
        super().__init__()
        self.tags, self.attrs, self.anchors, self.code = [], [], [], {"style": "", "script": ""}
        self.text = []
        self.open = None

    def handle_starttag(self, tag, attrs):
        self.tags.append(tag)
        self.attrs += [name for name, _ in attrs]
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
    for anchor in collector.anchors:
        assert anchor["href"].startswith(("http://", "https://"))
        assert anchor["rel"] == "noreferrer noopener" and anchor["target"] == "_blank"
    for body in collector.code.values():
        for word in BANNED_WORDS:
            assert word not in body, word
    assert not Elements(page, strict=True).stack
    return collector


def esc(text):
    return html.escape(text)


def text_of(page):
    return " ".join(collect(page).text)


def between(page, start, end):
    first = page.index(start)
    return page[first:page.index(end, first) + len(end)]


def items(page, kind=None):
    return [(attrs, outer) for _, attrs, outer in Elements(page).ordered()
            if "item" in attrs.get("class", "").split() and (kind is None or attrs.get("data-kind") == kind)]


def item_html(page, name):
    matches = [outer for attrs, outer in items(page, "verdict") if f">{esc(name)}</a>" in outer]
    assert len(matches) == 1, name
    return matches[0]


def first_item(page, kind):
    return items(page, kind)[0][1]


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
    return entry(name, verdict, criteria={}, judged_by="사람", rule=None, rule_text="", **extra)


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


def render(entries=(), issues=(), contact=""):
    page = render_site(list(entries), list(issues), TODAY, contact)
    check_structure(page)
    return page


# v0.2 safety machinery


def test_link():
    assert link("a<b", "https://x.example/?a=1&b=2") == (
        '<a href="https://x.example/?a=1&amp;b=2" rel="noreferrer noopener" target="_blank">a&lt;b</a>')
    assert link("이름", "javascript:alert(1)") == "이름"
    assert link("a", "") == "a"


def test_md_to_html_blocks():
    assert md_to_html("## 제목\n\n문단 한\n줄\n\n- 가\n- 나") == (
        "<h4>제목</h4>\n<p>문단 한 줄</p>\n<ul>\n<li>가</li>\n<li>나</li>\n</ul>")


def test_md_to_html_inline():
    assert md_to_html("`a<b` 와 [글](https://x.example/p)") == (
        '<p><code>a&lt;b</code> 와 <a href="https://x.example/p" rel="noreferrer noopener" target="_blank">글</a></p>')


def test_md_to_html_url_ampersand_escaped_once():
    assert 'href="https://x.example/?a=1&amp;b=2"' in md_to_html("[글](https://x.example/?a=1&b=2)")


@pytest.mark.parametrize("text", ["![x](https://x.example/i.png)", "[글](javascript:alert(1))",
                                  "<script>alert(1)</script>", "<img src=x onerror=alert(1)>"])
def test_md_to_html_blocks_dangerous_markup(text):
    out = md_to_html(text)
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
    assert "<svg" not in page


def test_render_site_head_and_single_script():
    page = render([entry(tags=("스태프", "공통"))])
    assert page.startswith('<!DOCTYPE html>\n<html lang="ko">') and page.endswith("\n") and "\r" not in page
    assert f'<meta http-equiv="Content-Security-Policy" content="{site.CSP}">' in page
    assert '<meta name="referrer" content="no-referrer">' in page
    assert 'data-tags="스태프 공통"' in page
    collector = collect(page)
    assert collector.tags.count("script") == 1 and collector.tags.count("style") == 1


def test_render_site_empty():
    page = render()
    for text in ("아직 판정이 없다.", "아직 주간 브리핑이 없다.", "화면 갱신 2026-12-11"):
        assert text in page


def test_render_site_stale_marker():
    assert "확인한 지 오래됨" in item_html(render([entry(checked=TODAY - timedelta(days=181))]), "도구")
    assert "확인한 지 오래됨" not in item_html(render([entry(checked=TODAY - timedelta(days=180))]), "도구")


def test_render_site_deterministic():
    entries, issues = malicious_input()
    assert render(entries, issues) == render(entries, issues)


# v0.3 contract


def test_help_dialog_comes_from_rubric():
    page = render([entry()])
    help_html = between(page, '<dialog id="help"', "</dialog>")
    for verdict, (meaning, action) in VERDICT_INFO.items():
        assert f"badge-{verdict}" in help_html and esc(meaning) in help_html and esc(action) in help_html
    for c in CRITERIA:
        for key in ("question", "yes", "no", "unknown"):
            assert esc(c[key]) in help_html
    for _, _, sentence in RULES:
        assert esc(sentence) in help_html
    for word in ["관련도", "설치 필요", "공통", "AI 판정", "사람 판정", "확인한 지 오래됨"]:
        assert word in help_html
    assert '<button type="button" id="open-help">판정 기준 보기</button>' in page
    assert '<button type="button" id="close-help">닫기</button>' in help_html
    assert 'aria-label="' in help_html.split(">", 1)[0]


def test_help_dialog_lists_verdicts_in_order():
    help_html = between(render(), '<dialog id="help"', "</dialog>")
    positions = [help_html.index(f'<span class="badge badge-{v}">{v}</span>') for v in VERDICT_INFO]
    assert positions == sorted(positions)


def test_filters_and_counts():
    page = render([entry("가", tags=("SW",)), entry("나", tags=("공통",)), entry("다", "보류")])
    assert tag_buttons(page) == ["전체", "기구", "공정", "설비", "로봇", "SW", "스태프", "마케팅"]
    assert verdict_buttons(page) == ["전체 3", "채택 0", "시범 2", "연구 0", "참고 0", "보류 1"]
    assert '<input type="search" id="q"' in page and '<label for="q"' in page
    assert '<p id="count">판정 목록 3건 가운데 3건이 보인다</p>' in page
    assert page.count('class="empty"') >= 2 and page.count(EMPTY_NOTE) == page.count('class="empty"')
    assert 'aria-pressed="true"' in page
    assert "아직 채택 판정을 받은 것이 없다." in page and 'class="group group-채택"' in page


def test_every_empty_note_sits_beside_its_items():
    page = render([entry("가"), entry("다", "보류")], [week(cards=[card()], candidates=[candidate()])])
    found = Elements(page).ordered()

    def parent(start):
        around = [(s, len(outer)) for s, _, outer in found if s < start < s + len(outer)]
        return min(around, key=lambda pair: pair[1])[0]

    notes = [start for start, attrs, _ in found if attrs.get("class") == "empty"]
    item_parents = {parent(start) for start, attrs, _ in found if "item" in attrs.get("class", "").split()}
    assert len(notes) == 4  # two verdict groups, cards, news
    for note in notes:
        assert parent(note) in item_parents


def test_verdict_item_shows_everything_a_reader_needs():
    page = render([entry("가", install="필요", week="2026-W50"),
                   human("나", checked=TODAY - timedelta(days=200))])
    item = item_html(page, "가")
    for text in ["badge-시범", "설치 필요", "AI 판정", "2026년 50주차", "왜 이 판정인가", RULES[8][2], "근거", "무엇"]:
        assert text in item
    for c in CRITERIA:
        assert esc(c["question"]) in item
    assert item.count("<dd>예</dd>") == 5 and item.count("<dd><strong>모름</strong></dd>") == 1
    other = item_html(page, "나")
    assert "사람 판정" in other and "사람이 정한 판정이다." in other and "확인한 지 오래됨" in other
    assert "초기 목록" in other
    assert 'data-kind="verdict"' in item and 'data-verdict="시범"' in item and 'data-tags="SW"' in item


def test_install_wording():
    page = render([entry("가", install="필요"), entry("나", install="불필요"), entry("다")])
    assert "설치 필요" in item_html(page, "가") and "설치 없이 사용" in item_html(page, "나")
    assert "설치" not in item_html(page, "다")


def test_verdicts_are_ordered_and_named():
    page = render([entry("b", "참고"), entry("B2", "채택"), entry("a", "채택"), entry("z", "보류"),
                   entry("m", "시범")])
    radar = between(page, '<section id="radar"', "</section>")
    found = [(attrs["data-verdict"], re.search(r">([^<]+)</a>", outer).group(1)) for attrs, outer in items(radar)]
    assert found == [("채택", "a"), ("채택", "B2"), ("시범", "m"), ("참고", "b"), ("보류", "z")]


def test_week_section_and_news_blocks():
    page = render([], [week(cards=[card()], candidates=[candidate()])])
    section = between(page, 'id="weeks"', 'id="request"')
    for text in ["2026년 50주차", "12.7 ~ 12.13", "소개 카드", "눈여겨볼 소식"]:
        assert text in section
    news = first_item(section, "news")
    for text in ["요약", "우리와의 관련", "관련도 4/5", "설치 없이 사용", "요약 글", "관련 글", "도구", "공정"]:
        assert text in news
    assert "data-verdict" not in news and "<table" not in page
    assert 'data-tags="공정 설비"' in news


def test_week_without_cards_says_so_in_plain_text():
    page = render([], [week(candidates=[candidate()])])
    section = between(page, 'id="weeks"', 'id="request"')
    assert "아직 소개 카드가 없다." in section and section.count('class="empty"') == 1


def test_only_latest_week_is_open():
    page = render([], [week("2026-W50", candidates=[candidate()]), week("2026-W49", candidates=[candidate()])])
    assert page.count('<details class="week" open>') == 1 and page.count('<details class="week">') == 1
    assert page.index('<details class="week" open>') < page.index('<details class="week">')
    assert page.index("2026년 50주차") < page.index("2026년 49주차")


def test_card_shows_install_time_and_human_override():
    page = render([human("가", "보류")], [week(cards=[card("가", time="10분")])])
    section = between(page, 'id="weeks"', 'id="request"')
    shown = first_item(section, "card")
    assert "약 10분" in shown and "badge-보류" in shown and "사람 판정" in shown and "설치 없이 사용" in shown
    assert 'data-kind="card"' in shown and 'data-verdict="보류"' in shown


def test_card_without_override_shows_computed_verdict():
    page = render([], [week(cards=[card("가", scan="통과", body="## 써 보기\n\n- 하나")])])
    shown = first_item(page, "card")
    assert "badge-시범" in shown and "AI 판정" in shown and "약 " not in shown
    for text in ["https://x.example/c", "통과", "2026-12-10", "카드 근거", "<h4>써 보기</h4>"]:
        assert text in shown


def test_contact_is_text_only():
    page = render(contact='<b>홍</b> "메신저"')
    assert "&lt;b&gt;홍&lt;/b&gt; &quot;메신저&quot;" in page and "<b>" not in page
    assert "도구 이름과 주소를 운영자에게 보낸다" in render()


def test_hostile_text_is_escaped_everywhere():
    bad = "<script>alert(1)</script>\"'>"
    page = render([entry(reason=bad, what=bad, tags=("SW",))],
                  [week(cards=[card(time=bad, reason=bad, one_liner=bad)],
                        candidates=[candidate(title=bad, summary_ko=bad, reason=bad)])], contact=bad)
    assert "<script>alert" not in page and page.count("<script>") == 1
    assert "\"'>" not in page.split("<script>")[0].replace("&quot;&#x27;&gt;", "")


def test_no_old_words_and_no_generated_tells():
    page = render([entry(), human(checked=TODAY - timedelta(days=400))],
                  [week(cards=[card()], candidates=[candidate()])])
    visible = text_of(page)
    for word in ["잠정", "확정", "이슈", "만든 날", "재확인 필요", "판정표", "후보", "→", " · "]:
        assert word not in visible, word
    assert not re.search(r"\d호|첫 호|[^가-힣]호[^가-힣환]", visible)
    assert "화면 갱신 2026-12-11" in visible and "처음이라면" in visible


def test_style_uses_design_tokens():
    style = collect(render()).code["style"]
    for token in ["#f5f6f8", "#ffffff", "#191919", "#666666", "#c2c2c2", "#e7e7e7", "#257de0", "#f47230",
                  "#1b5fb0", "prefers-color-scheme: dark", "#121212", "#efefef", "#9c9c9c", "#474747", "#303030",
                  "#338ced", "#e76624", "#7db4f5", "word-break: keep-all", "prefers-reduced-motion",
                  "Malgun Gothic", "Apple SD Gothic Neo", "Noto Sans KR", "line-height: 1.65", ":focus-visible"]:
        assert token in style, token
    for banned in ["gradient", "box-shadow", "text-transform", "monospace", "@import", "@font-face"]:
        assert banned not in style, banned


def test_script_contract():
    script = collect(render()).code["script"]
    for name in ["data-filter-tag", "data-filter-verdict", "showModal", "textContent", "hidden", "toLowerCase",
                 "공통", "aria-pressed", "close()"]:
        assert name in script, name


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
    assert out == f"화면 생성: site/index.html (판정 {count}건, 주간 브리핑 1개)\n"
    first = (repo / "site" / "index.html").read_bytes()
    assert b"\r\n" not in first
    assert main(["--root", str(repo), "site"], now=NOW) == 0
    assert (repo / "site" / "index.html").read_bytes() == first


def test_site_and_serve_accept_contact(repo, capsys, monkeypatch):
    assert main(["--root", str(repo), "site", "--contact", "AX 담당"], now=NOW) == 0
    assert "도구 이름과 주소를 AX 담당에게 보낸다" in (repo / "site" / "index.html").read_text(encoding="utf-8")
    built = {}

    def fake_server(host, port, build):
        built["page"] = build()
        raise OSError("stop")

    monkeypatch.setattr("ax_radar.cli.make_server", fake_server)
    assert main(["--root", str(repo), "serve", "--port", "0", "--contact", "AX 담당"], now=NOW) == 1
    assert "도구 이름과 주소를 AX 담당에게 보낸다" in built["page"]


def test_build_site_on_real_repo():
    from ax_radar.cli import Context
    page, verdicts, issues = build_site(Context(root=ROOT, now=NOW, fetch=None))
    check_structure(page)
    assert verdicts > 0 and issues >= 1


def test_help_dialog_numbers_questions_and_shows_conditions():
    help_html = between(render(), '<dialog id="help"', "</dialog>")
    for number, c in enumerate(CRITERIA, start=1):
        assert f"{number}. {esc(c['question'])}" in help_html
    for number, verdict, sentence in RULES:
        row = re.search(rf"<li>.*?{re.escape(esc(RULE_CONDITIONS[number]))}.*?</li>", help_html).group(0)
        assert row.index(esc(RULE_CONDITIONS[number])) < row.index(f"badge-{verdict}") < row.index(esc(sentence))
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
    shown = first_item(render([], [week(cards=[card()])]), "card")
    assert RULE_CONDITIONS[9] in shown and "규칙 9" in shown
    assert '<span class="one-liner">한 줄</span>' in shown
