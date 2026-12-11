import io
import sys
from datetime import date
from urllib.parse import parse_qs, urlsplit

import pytest

from ax_radar.cli import main
from ax_radar.collect import (Config, Source, clean_text, collect, github_search_url, load_sources,
                              matches_keywords, parse_feed, parse_github_releases, parse_github_search)
from ax_radar.store import item_id, read_jsonl
from helpers import NOW, ROOT, fake_fetch, fixture

KW = ("agent", "mcp", "rag")
BLOG = Source(name="Blog", type="feed", url="https://blog.example.com/rss")
NOTES = Source(name="Notes", type="feed", url="https://notes.example.com/atom", filter=False)
SEARCH = Source(name="Search", type="github_search", query="topic:agent-skills stars:>30", filter=False)
RELEASES = Source(name="Tool", type="github_releases", repo="example/tool", filter=False)
ROUTES = {
    BLOG.url: fixture("sample_rss.xml"),
    NOTES.url: fixture("sample_atom.xml"),
    "https://api.github.com/search/repositories?": fixture("github_search.json"),
    "https://api.github.com/repos/example/tool/releases?per_page=10": fixture("github_releases.json"),
}


def config(*sources, keywords=KW):
    return Config(max_age_days=14, keywords=tuple(keywords), sources=tuple(sources))


def titles(result):
    return [item["title"] for item in result.items]


def test_clean_text_strips_html_and_truncates():
    assert clean_text("<p>How <b>agent</b> skills &amp; tools help.</p>") == "How agent skills & tools help."
    long = clean_text("a" * 400)
    assert len(long) == 300 and long.endswith("…")


@pytest.mark.parametrize("text, keywords, expected", [
    ("New RAG pipeline", KW, True),
    ("Agentic workflows", KW, True),
    ("제조 로봇 에이전트", ("에이전트",), True),
    ("Revenue storage leverage.", KW, False),
])
def test_matches_keywords_at_word_start_only(text, keywords, expected):
    assert matches_keywords(text, keywords) is expected


def test_parse_feed_rss_keeps_undated_and_skips_linkless():
    entries = parse_feed(fixture("sample_rss.xml"))
    assert [e["title"] for e in entries] == [
        "New agent skills for factories", "Quarterly earnings", "Old agent post", "Undated MCP note"]
    assert entries[0] == {
        "title": "New agent skills for factories",
        "url": "https://blog.example.com/posts/agent-skills/?utm_source=rss#top",
        "published": "2026-12-10",
        "summary": "How agent skills & tools help.",
    }
    assert entries[3]["published"] is None


def test_parse_feed_atom_uses_updated_and_content():
    entries = parse_feed(fixture("sample_atom.xml"))
    assert len(entries) == 2
    assert entries[0] == {"title": "Planner notes", "url": "https://notes.example.com/2026/planner",
                          "published": "2026-12-09", "summary": "Adds a planner."}


@pytest.mark.parametrize("payload", [b"<html>not a feed", b"<html><body>hi</body></html>", b'{"message": "x"}'])
def test_parse_feed_rejects_non_feed(payload):
    with pytest.raises(ValueError):
        parse_feed(payload)


def test_parse_feed_accepts_empty_feed():
    assert parse_feed(b'<?xml version="1.0"?><rss version="2.0"><channel><title>t</title></channel></rss>') == []


def test_parse_github_search():
    assert parse_github_search(fixture("github_search.json")) == [
        {"title": "example/agent-kit", "url": "https://github.com/example/agent-kit",
         "published": "2026-12-05", "summary": "Skills for coding agents (★512)"},
        {"title": "example/no-desc", "url": "https://github.com/example/no-desc",
         "published": "2026-12-08", "summary": "(★80)"},
    ]


def test_parse_github_releases_skips_prereleases():
    assert parse_github_releases(fixture("github_releases.json"), "example/tool") == [
        {"title": "example/tool 2.0.0", "url": "https://github.com/example/tool/releases/tag/v2.0.0",
         "published": "2026-12-09", "summary": "## What's new - Adds a planner"},
        {"title": "example/tool v1.9.0", "url": "https://github.com/example/tool/releases/tag/v1.9.0",
         "published": "2026-12-02", "summary": ""},
    ]


@pytest.mark.parametrize("parse", [parse_github_search, lambda body: parse_github_releases(body, "example/tool")])
def test_github_parsers_reject_error_payload(parse):
    with pytest.raises(ValueError):
        parse(b'{"message": "API rate limit exceeded"}')


def test_github_search_url_adds_created_cutoff():
    url = github_search_url("topic:agent-skills stars:>30", date(2026, 11, 27))
    assert url.startswith("https://api.github.com/search/repositories?")
    assert parse_qs(urlsplit(url).query) == {
        "q": ["topic:agent-skills stars:>30 created:>2026-11-27"], "sort": ["stars"], "order": ["desc"], "per_page": ["30"]}


def test_collect_filters_by_age_and_keywords_and_normalises():
    result = collect(config(BLOG), set(), NOW, fake_fetch(ROUTES))
    assert titles(result) == ["New agent skills for factories", "Undated MCP note"]
    assert (result.fetched, result.failed) == (4, [])
    assert result.items[0] == {
        "id": item_id("https://blog.example.com/posts/agent-skills"),
        "source": "Blog",
        "title": "New agent skills for factories",
        "url": "https://blog.example.com/posts/agent-skills",
        "published": "2026-12-10",
        "summary": "How agent skills & tools help.",
        "collected_at": "2026-12-11T00:00:00Z",
    }


def test_collect_skips_known_ids_and_repeats_within_a_run():
    known = {item_id("https://blog.example.com/posts/agent-skills")}
    mirror = Source(name="Mirror", type="feed", url="https://mirror.example.com/rss")
    fetch = fake_fetch({**ROUTES, mirror.url: fixture("sample_rss.xml")})
    result = collect(config(BLOG, mirror), known, NOW, fetch)
    assert [(i["source"], i["title"]) for i in result.items] == [("Blog", "Undated MCP note")]
    assert result.fetched == 8


def test_collect_empty_keywords_disable_the_filter():
    result = collect(config(BLOG, keywords=()), set(), NOW, fake_fetch(ROUTES))
    assert titles(result) == ["New agent skills for factories", "Quarterly earnings", "Undated MCP note"]


def test_collect_reports_a_failed_source_and_keeps_going():
    routes = {**ROUTES, BLOG.url: TimeoutError("timed out")}
    result = collect(config(BLOG, NOTES), set(), NOW, fake_fetch(routes))
    assert result.failed == [("Blog", "TimeoutError: timed out")]
    assert titles(result) == ["Planner notes", "Small fixes"]


def test_collect_reports_html_error_page_as_failure():
    routes = {**ROUTES, BLOG.url: b"<html><body>Service unavailable</body></html>"}
    result = collect(config(BLOG, NOTES), set(), NOW, fake_fetch(routes))
    assert [name for name, _ in result.failed] == ["Blog"]
    assert len(result.items) == 2


def test_collect_github_sources_use_api_urls():
    fetch = fake_fetch(ROUTES)
    result = collect(config(SEARCH, RELEASES), set(), NOW, fetch)
    assert titles(result) == ["example/agent-kit", "example/no-desc", "example/tool 2.0.0", "example/tool v1.9.0"]
    urls = [url for url, _ in fetch.calls]
    assert urls == [github_search_url(SEARCH.query, date(2026, 11, 27)),
                    "https://api.github.com/repos/example/tool/releases?per_page=10"]


def test_collect_sends_github_token_only_to_github_api(monkeypatch):
    monkeypatch.setenv("GITHUB_TOKEN", "t0ken")
    fetch = fake_fetch(ROUTES)
    collect(config(BLOG, SEARCH, RELEASES), set(), NOW, fetch)
    assert len(fetch.calls) == 3
    for url, headers in fetch.calls:
        if url.startswith("https://api.github.com/"):
            assert headers["Authorization"] == "Bearer t0ken"
            assert headers["Accept"] == "application/vnd.github+json"
        else:
            assert "Authorization" not in headers


def test_collect_without_token_sends_no_authorization(monkeypatch):
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    fetch = fake_fetch(ROUTES)
    collect(config(SEARCH), set(), NOW, fetch)
    assert "Authorization" not in fetch.calls[0][1]


GOOD_SOURCES = """\
max_age_days: 7
keywords: [agent, 제조]
sources:
  - name: Blog
    type: feed
    url: https://blog.example.com/rss
  - name: Tool
    type: github_releases
    repo: example/tool
    filter: false
  - name: Search
    type: github_search
    query: "topic:agent-skills stars:>30"
    filter: false
"""

BAD_SOURCES = """\
max_age_days: 0
keywords: agent
sources:
  - name: Blog
    type: feed
    url: ftp://blog.example.com/rss
  - name: Blog
    type: rss
  - name: Tool
    type: github_releases
    repo: not-a-repo
  - name: Search
    type: github_search
    filter: "no"
"""


def write_yaml(tmp_path, text):
    path = tmp_path / "sources.yaml"
    path.write_text(text, encoding="utf-8")
    return path


def test_load_sources_valid(tmp_path):
    cfg = load_sources(write_yaml(tmp_path, GOOD_SOURCES))
    assert (cfg.max_age_days, cfg.keywords) == (7, ("agent", "제조"))
    assert cfg.sources == (
        Source(name="Blog", type="feed", url="https://blog.example.com/rss"),
        Source(name="Tool", type="github_releases", repo="example/tool", filter=False),
        Source(name="Search", type="github_search", query="topic:agent-skills stars:>30", filter=False),
    )


def test_load_sources_defaults(tmp_path):
    cfg = load_sources(write_yaml(tmp_path, "sources:\n  - {name: Blog, type: feed, url: 'https://blog.example.com/rss'}\n"))
    assert (cfg.max_age_days, cfg.keywords, cfg.sources[0].filter) == (14, (), True)


def test_load_sources_reports_every_problem(tmp_path):
    with pytest.raises(ValueError) as error:
        load_sources(write_yaml(tmp_path, BAD_SOURCES))
    message = str(error.value)
    for expected in ["max_age_days:", "keywords:", "1번 (Blog): url:", "2번 (Blog): name: 이름이 중복됨",
                     "2번 (Blog): type:", "3번 (Tool): repo:", "4번 (Search): query:", "4번 (Search): filter:"]:
        assert expected in message


def test_seed_sources_file_loads():
    cfg = load_sources(ROOT / "sources.yaml")
    assert len(cfg.sources) >= 20 and cfg.keywords


def write_sources(root, name="Blog"):
    (root / "sources.yaml").write_text(
        f"keywords: [agent, mcp, rag]\nsources:\n  - name: {name}\n    type: feed\n    url: {BLOG.url}\n",
        encoding="utf-8")


def test_collect_command_stores_new_items_once(tmp_path, capsys):
    write_sources(tmp_path)
    args = ["--root", str(tmp_path), "collect"]
    assert main(args, now=NOW, fetch=fake_fetch(ROUTES)) == 0
    assert capsys.readouterr().out == "수집: 소스 1개 중 실패 0개, 가져온 항목 4건, 새 항목 2건\n"
    assert main(args, now=NOW, fetch=fake_fetch(ROUTES)) == 0
    assert len(read_jsonl(tmp_path / "data" / "items.jsonl")) == 2
    assert read_jsonl(tmp_path / "data" / "runs.jsonl")[-1] == {
        "ts": "2026-12-11T00:00:00Z", "cmd": "collect", "sources": 1, "failed": [], "fetched": 4, "new": 0}


def test_collect_command_exits_1_when_every_source_fails(tmp_path, capsys):
    write_sources(tmp_path)
    fetch = fake_fetch({"https://": TimeoutError("timed out")})
    code = main(["--root", str(tmp_path), "collect"], now=NOW, fetch=fetch)
    captured = capsys.readouterr()
    assert code == 1
    assert captured.err == "실패: Blog: TimeoutError: timed out\n"
    assert captured.out == "수집: 소스 1개 중 실패 1개, 가져온 항목 0건, 새 항목 0건\n"
    assert read_jsonl(tmp_path / "data" / "runs.jsonl")[-1]["failed"] == ["Blog"]


def test_collect_command_reports_missing_config(tmp_path, capsys):
    assert main(["--root", str(tmp_path), "collect"], now=NOW, fetch=fake_fetch({})) == 1
    assert capsys.readouterr().err.startswith("오류: 파일을 찾을 수 없음: ")


def test_output_is_utf8_on_a_cp949_stream(tmp_path, monkeypatch):
    write_sources(tmp_path, name="Blog 🚀")
    out, err = io.BytesIO(), io.BytesIO()
    monkeypatch.setattr(sys, "stdout", io.TextIOWrapper(out, encoding="cp949"))
    monkeypatch.setattr(sys, "stderr", io.TextIOWrapper(err, encoding="cp949"))
    fetch = fake_fetch({"https://": TimeoutError("timed out")})
    code = main(["--root", str(tmp_path), "collect"], now=NOW, fetch=fetch)
    sys.stdout.flush()
    sys.stderr.flush()
    assert code == 1
    assert "실패: Blog 🚀: TimeoutError: timed out" in err.getvalue().decode("utf-8")
    assert "수집: 소스 1개 중 실패 1개" in out.getvalue().decode("utf-8")


def test_collect_reports_malformed_yaml_as_one_line_error(tmp_path, capsys):
    (tmp_path / "sources.yaml").write_text("sources: [unclosed\n", encoding="utf-8")
    assert main(["--root", str(tmp_path), "collect"], now=NOW, fetch=fake_fetch({})) == 1
    err = capsys.readouterr().err
    assert err.startswith("오류: YAML을 읽을 수 없음")
    assert len(err.splitlines()) == 1


def test_redirect_drops_authorization_only_across_hosts():
    from urllib.request import Request
    from ax_radar.collect import _SameHostRedirect
    handler = _SameHostRedirect()
    original = Request("https://api.github.com/x", headers={"Authorization": "Bearer t"})
    other = handler.redirect_request(original, None, 302, "Found", {}, "https://evil.example.com/y")
    same = handler.redirect_request(original, None, 302, "Found", {}, "https://api.github.com/z")
    assert not other.has_header("Authorization")
    assert same.has_header("Authorization")


def test_decode_body_unpacks_gzip_only_when_the_server_says_so():
    import gzip
    from ax_radar.collect import _decode_body
    packed = gzip.compress(b"<rss/>")
    assert _decode_body(packed, "gzip") == b"<rss/>"
    assert _decode_body(packed, "GZIP") == b"<rss/>"
    assert _decode_body(b"<rss/>", None) == b"<rss/>"
