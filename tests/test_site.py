import re
import shutil
from datetime import date, timedelta
from html.parser import HTMLParser

import pytest

from ax_radar import site
from ax_radar.cli import build_site, main
from ax_radar.issue import week_candidates
from ax_radar.site import link, load_issues, md_to_html, render_site
from ax_radar.store import read_jsonl
from ax_radar.vocab import TAGS
from helpers import NOW, ROOT

TODAY = date(2026, 12, 11)
ALLOWED_TAGS = set("html head meta title style body h1 h2 h3 h4 p nav button section table thead tbody tr th td "
                   "details summary ul li a code span script".split())
ALLOWED_ATTRS = set("lang charset http-equiv content name type data-filter data-tags id class href rel target".split())
BANNED_WORDS = ["fetch", "XMLHttpRequest", "sendBeacon", "WebSocket", "EventSource", "import", "url(", "http", "//",
                "location", "window.open", "document.cookie", "Storage"]


class Collector(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags, self.attrs, self.anchors, self.code = [], [], [], {"style": "", "script": ""}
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


def check_structure(page):
    collector = Collector()
    collector.feed(page)
    assert set(collector.tags) <= ALLOWED_TAGS
    assert set(collector.attrs) <= ALLOWED_ATTRS
    for anchor in collector.anchors:
        assert anchor["href"].startswith(("http://", "https://"))
        assert anchor["rel"] == "noreferrer noopener" and anchor["target"] == "_blank"
    for body in collector.code.values():
        for word in BANNED_WORDS:
            assert word not in body, word
    return collector


def entry(name="도구", verdict="시범", tags=("SW",), checked=TODAY, **extra):
    return {"name": name, "url": "https://x.example/t", "what": "무엇", "verdict": verdict, "reason": "근거",
            "tags": list(tags), "checked": checked, "issue": "", **extra}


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
    items = read_jsonl(ROOT / "data" / "items.jsonl")
    triage = read_jsonl(ROOT / "data" / "triage.jsonl")
    issues = load_issues(tmp_path, items, triage)
    assert [i["week"] for i in issues] == ["2026-W50", "2026-W49"]
    assert issues[0]["candidates"] == week_candidates(items, triage, "2026-W50", 10)
    assert issues[0]["cards"] == []


def malicious_input():
    entries = [entry(name="n", verdict="<img src=https://x.example/a.png>", reason='"><script>alert(1)</script>',
                     url='https://x.example/?q="onmouseover="alert(1)')]
    card = {"file": "c.md", "title": "</summary><iframe src=https://x.example>", "one_liner": "<b>x</b>",
            "tags": ["SW"], "verdict": "", "status": "잠정", "url": "javascript:alert(1)", "scan": "<svg>",
            "checked": "2026-01-01", "body": "<script>x</script>\n\n![a](https://x.example/a.png)"}
    cand = {"id": "a" * 12, "relevance": 4, "title": "![a](https://x.example/a.png)", "url": "javascript:alert(1)",
            "kind": "도구", "tags": ["SW"], "summary_ko": "<img src=x>", "reason": "r", "installable": True}
    return entries, [{"week": "2026-W50", "cards": [card], "candidates": [cand]}]


def test_render_site_is_safe_with_hostile_input():
    entries, issues = malicious_input()
    page = render_site(entries, issues, TODAY)
    check_structure(page)
    assert "<img" not in page and "<iframe" not in page and 'onmouseover="' not in page.replace("&quot;", "")
    assert "<svg" not in page


def test_render_site_layout():
    page = render_site([entry(tags=("스태프", "공통"))], [], TODAY)
    assert page.startswith('<!DOCTYPE html>\n<html lang="ko">') and page.endswith("\n") and "\r" not in page
    assert f'<meta http-equiv="Content-Security-Policy" content="{site.CSP}">' in page
    assert '<meta name="referrer" content="no-referrer">' in page
    assert '<tr data-tags="스태프 공통">' in page
    assert page.count("data-filter=") == 1 + len(TAGS)
    assert '<button type="button" data-filter="전체">전체</button>' in page
    collector = check_structure(page)
    assert collector.tags.count("script") == 1 and collector.tags.count("style") == 1


def test_render_site_date_and_issue_cells_do_not_wrap():
    page = render_site([entry(checked=TODAY)], [], TODAY)
    assert '<td class="nowrap">2026-12-11</td>' in page
    assert re.search(r'<td class="nowrap">[^<]*</td></tr>', page)
    assert ".nowrap { white-space: nowrap; }" in page
    check_structure(page)


def test_render_site_empty():
    page = render_site([], [], TODAY)
    for text in ("아직 판정이 없다.", "아직 호가 없다.", "만든 날 2026-12-11"):
        assert text in page


def test_render_site_stale_marker():
    assert " (재확인 필요)" in render_site([entry(checked=TODAY - timedelta(days=181))], [], TODAY)
    assert " (재확인 필요)" not in render_site([entry(checked=TODAY - timedelta(days=180))], [], TODAY)


def test_render_site_verdict_order_and_sorting():
    page = render_site([entry("b", "참고"), entry("B2", "채택"), entry("a", "채택")], [], TODAY)
    assert page.index("채택 (2)") < page.index("참고 (1)") and "보류" not in page.split('<section id="radar">')[1]
    assert page.index(">a</a>") < page.index(">B2</a>")


def test_render_site_cards_and_candidates():
    _, issues = malicious_input()
    issues[0]["cards"][0].update(title="카드", url="https://x.example/c", verdict="시범", status="확정")
    issues[0]["candidates"][0].update(title="후보", url="https://x.example/k")
    page = render_site([], issues, TODAY)
    assert '<details class="card" data-tags="SW">' in page
    assert "<summary>카드" in page and "시범" in page and "(잠정)" not in page
    assert "검사: &lt;svg&gt;" in page and "확인일: 2026-01-01" in page
    assert ">예</td>" in page


def test_render_site_deterministic():
    entries, issues = malicious_input()
    assert render_site(entries, issues, TODAY) == render_site(entries, issues, TODAY)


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
    assert out == f"화면 생성: site/index.html (판정 {count}건, 호 1개)\n"
    first = (repo / "site" / "index.html").read_bytes()
    assert b"\r\n" not in first
    assert main(["--root", str(repo), "site"], now=NOW) == 0
    assert (repo / "site" / "index.html").read_bytes() == first


def test_build_site_on_real_repo():
    from ax_radar.cli import Context
    page, verdicts, issues = build_site(Context(root=ROOT, now=NOW, fetch=None))
    check_structure(page)
    assert verdicts > 0 and issues >= 1
