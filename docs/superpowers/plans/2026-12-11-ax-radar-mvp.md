# AX 레이더 MVP Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 공개 소스의 AI 도구와 사례를 매일 모으고, 에이전트가 만든 분류 결과를 검증해 저장하고, 주간 이슈와 판정표를 Markdown으로 만드는 `ax-radar` CLI와 그 주변(스킬, 문서, 자동화)을 만든다.

**Architecture:** 네트워크와 시계를 주입받는 결정적 파이썬 CLI다. 상태는 저장소 안의 JSONL, YAML, Markdown 파일뿐이다. 요약, 분류, 카드 작성 같은 언어 작업은 CLI 밖에서 코딩 에이전트가 `skills/`의 스킬로 수행하고, CLI는 그 결과를 검증해서 받는다.

**Tech Stack:** Python 3.11+, feedparser, PyYAML, pytest, GitHub Actions

**Spec:** `docs/superpowers/specs/2026-12-11-ax-radar-design.md`

## Global Constraints

- Python 3.11 이상. 런타임 의존성은 `feedparser`, `PyYAML` 둘뿐이다. 테스트는 `pytest`. 다른 의존성을 추가하지 않는다.
- 테스트는 네트워크와 실제 시계를 쓰지 않는다. 네트워크는 `fetch`, 시각은 `now`로 주입한다.
- 모든 파일 읽기와 쓰기는 `encoding="utf-8"`로 한다. 쓰기는 `newline="\n"`을 준다.
- 사람이 읽는 출력과 문서는 한국어 평서문("한다"체)으로 짧게 쓴다. 이모지를 쓰지 않는다. 식별자, 주석, 커밋 메시지는 영어로 쓴다.
- 명령은 여러 번 실행해도 결과가 같아야 한다. 같은 항목과 같은 분류를 두 번 저장하지 않는다.
- 오류 메시지는 `{n}번 ({이름}): {필드}: {설명}` 꼴로 쓴다. CLI는 오류를 한 줄씩 `오류: ` 접두사를 붙여 stderr에 쓰고 1을 반환한다.
- 비밀값(토큰, 키)을 저장소에 남기지 않는다. `GITHUB_TOKEN`은 `api.github.com` 요청에만 붙인다.
- 공개 저장소다. 소속, 내부 정보, 개인 이메일을 코드와 문서에 넣지 않는다.
- 계획에 없는 명령, 옵션, 모듈을 만들지 않는다(YAGNI).
- 다음 파일은 계획과 함께 고정된 입력이다. 읽고 검증만 하고 고치지 않는다. 테스트와 어긋나면 멈추고 보고한다: `pyproject.toml`, `.gitignore`, `.gitattributes`, `sources.yaml`, `radar.yaml`, `CONTEXT.md`, `skills/radar-card/card-template.md`, `.github/workflows/ci.yml`, `.github/workflows/collect.yml`, `tests/helpers.py`, `tests/fixtures/*`.
- 테스트는 저장소 루트에서 `python -m pytest -q`로 돌린다(`pyproject.toml`이 `pythonpath = [".", "tests"]`를 준다. 패키지를 설치하지 않아도 된다).

## Review Focus

스펙이 함의하지만 놓치기 쉬운 입력과 실패 양상이다. 각 줄을 고정하는 테스트를 괄호 안에 적었다.

1. 날짜가 없거나 HTML이 섞인 피드 항목 → 항목은 저장되고 `published`는 null, 요약은 태그 없이 300자 이내다. (Task 1: `test_clean_text_strips_html_and_truncates`, `test_parse_feed_rss_keeps_undated_and_skips_linkless`)
2. 소스 하나가 죽었거나 피드 대신 HTML 오류 페이지를 돌려줌 → 그 소스만 실패로 보고되고 나머지는 수집된다. (Task 1: `test_collect_reports_a_failed_source_and_keeps_going`, `test_collect_reports_html_error_page_as_failure`)
3. `GITHUB_TOKEN`이 설정된 환경 → 토큰은 `api.github.com` 요청에만 붙는다. (Task 1: `test_collect_sends_github_token_only_to_github_api`)
4. 분류 파일의 일부 기록만 잘못됨 → 파일 전체를 거부하고 아무것도 쓰지 않는다. (Task 3: `test_triage_apply_rejects_the_whole_file_on_one_error`)
5. Windows(cp949) 콘솔이나 리다이렉트에서 한글과 이모지가 든 내용을 출력 → 죽지 않고 UTF-8로 온전히 나온다. (Task 1: `test_output_is_utf8_on_a_cp949_stream`, Task 3: `test_inbox_command_writes_utf8_file`)

---

## File Structure

| 파일 | 책임 | 만드는 Task |
| --- | --- | --- |
| `ax_radar/__init__.py`, `ax_radar/__main__.py` | 패키지 표시, `python -m ax_radar` 진입점 | 1 |
| `ax_radar/store.py` | URL 정규화, 항목 id, JSONL 읽기와 덧붙이기, 텍스트 쓰기, UTC 시각 문자열 | 1 (2에서 `write_text` 추가) |
| `ax_radar/collect.py` | 소스 설정 읽기, 가져오기, 피드와 GitHub 응답 해석, 거름과 중복 제거 | 1 |
| `ax_radar/cli.py` | argparse 연결, 오류를 종료 코드로 바꾸기 | 1 (2, 3에서 명령 추가) |
| `ax_radar/vocab.py` | 판정, 종류, 직군 값 목록 | 2 |
| `ax_radar/render.py` | Markdown 셀과 링크 이스케이프, `radar.yaml` 검증, `RADAR.md` 만들기 | 2 |
| `ax_radar/triage.py` | 받은 항목 고르기, 분류 기록 검증 | 3 |
| `ax_radar/issue.py` | 주차 계산, 후보 고르기, 카드 머리말 읽기, 주간 README 만들기 | 3 |
| `skills/radar-triage/SKILL.md`, `skills/radar-card/SKILL.md` | 에이전트가 따르는 주간 작업 절차 | 4 |
| `AGENTS.md`, `CLAUDE.md`, `README.md` | 에이전트 안내, 사람용 안내 | 4 |
| `RADAR.md` | `render`가 만든 판정표(생성물) | 2 |

## 이미 있는 고정 입력

진행자가 계획과 함께 넣어 둔 파일이다. Task는 이 파일을 쓰기만 한다.

- `tests/helpers.py`: `ROOT`, `FIXTURES`, `NOW`(2026-12-11 09:00 KST, UTC로 2026-12-11T00:00:00Z, ISO 주차 2026-W50), `fixture(name) -> bytes`, `fake_fetch(routes)`.
- `tests/fixtures/sample_rss.xml`(항목 5개: 정상, 키워드 없음, 오래됨, 날짜 없음, 링크 없음), `sample_atom.xml`(항목 2개), `github_search.json`(저장소 2개), `github_releases.json`(릴리스 3개, 하나는 프리릴리스).
- `sources.yaml`(소스 26개), `radar.yaml`(판정 12건), `CONTEXT.md`, `skills/radar-card/card-template.md`, 워크플로 2개, `pyproject.toml`, `.gitignore`, `.gitattributes`.

---

### Task 1: 저장과 수집

**Files:**
- Create: `ax_radar/__init__.py`, `ax_radar/__main__.py`, `ax_radar/store.py`, `ax_radar/collect.py`, `ax_radar/cli.py`
- Test: `tests/test_store.py`, `tests/test_collect.py`

**Interfaces:**
- Consumes: `tests/helpers.py`의 `NOW`, `ROOT`, `fake_fetch`, `fixture`. 고정 입력 `sources.yaml`, `tests/fixtures/*`.
- Produces:
  - `ax_radar.store`: `normalize_url(url: str) -> str`, `item_id(url: str) -> str`, `read_jsonl(path: Path) -> list[dict]`, `append_jsonl(path: Path, records: list[dict]) -> None`, `utc_stamp(now: datetime) -> str`
  - `ax_radar.collect`: `Source`, `Config`, `CollectResult`, `load_sources(path: Path) -> Config`, `clean_text(raw: str, limit: int = 300) -> str`, `matches_keywords(text: str, keywords: Iterable[str]) -> bool`, `parse_feed(content: bytes) -> list[dict]`, `parse_github_search(content: bytes) -> list[dict]`, `parse_github_releases(content: bytes, repo: str) -> list[dict]`, `github_search_url(query: str, cutoff: date) -> str`, `fetch_url(url: str, headers: dict[str, str] | None = None, timeout: float = 20.0) -> bytes`, `collect(config: Config, known_ids: set[str], now: datetime, fetch: Callable[[str, dict[str, str]], bytes] = fetch_url) -> CollectResult`
  - `ax_radar.cli`: `Context`(필드 `root: Path`, `now: datetime`, `fetch`), `main(argv: list[str] | None = None, *, now: datetime | None = None, fetch=None) -> int`. 하위 명령 처리 함수는 `(args, ctx) -> int` 꼴이고 `set_defaults(run=...)`로 건다.

- [ ] **Step 1: `tests/test_store.py`를 쓴다**

```python
import hashlib

import pytest

from ax_radar.store import append_jsonl, item_id, normalize_url, read_jsonl, utc_stamp
from helpers import NOW


@pytest.mark.parametrize("raw, expected", [
    ("HTTPS://Blog.Example.com/Posts/A/?utm_source=x&id=7&utm_medium=y#frag", "https://blog.example.com/Posts/A?id=7"),
    ("https://example.com/", "https://example.com"),
    ("https://example.com/a?b=1&a=2", "https://example.com/a?b=1&a=2"),
])
def test_normalize_url(raw, expected):
    assert normalize_url(raw) == expected


def test_item_id_is_stable_12_hex():
    assert item_id("https://example.com/a/") == item_id("https://example.com/a#x")
    assert item_id("https://example.com/a") == hashlib.sha1(b"https://example.com/a").hexdigest()[:12]


def test_utc_stamp_converts_to_utc():
    assert utc_stamp(NOW) == "2026-12-11T00:00:00Z"


def test_jsonl_roundtrip_appends_and_keeps_korean(tmp_path):
    path = tmp_path / "data" / "items.jsonl"
    assert read_jsonl(path) == []
    append_jsonl(path, [{"id": "1", "title": "제조 로봇"}])
    append_jsonl(path, [{"id": "2"}])
    assert read_jsonl(path) == [{"id": "1", "title": "제조 로봇"}, {"id": "2"}]
    assert "제조 로봇" in path.read_text(encoding="utf-8")


def test_append_jsonl_with_nothing_creates_no_file(tmp_path):
    append_jsonl(tmp_path / "x.jsonl", [])
    assert not (tmp_path / "x.jsonl").exists()


def test_read_jsonl_names_the_broken_line(tmp_path):
    path = tmp_path / "x.jsonl"
    path.write_text('{"id": "1"}\nnot json\n', encoding="utf-8")
    with pytest.raises(ValueError, match="x.jsonl:2"):
        read_jsonl(path)
```

- [ ] **Step 2: `tests/test_collect.py`를 쓴다**

```python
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
```

- [ ] **Step 3: 테스트가 실패하는지 확인한다**

Run: `python -m pytest tests/test_store.py tests/test_collect.py -q`
Expected: FAIL, `ModuleNotFoundError: No module named 'ax_radar'`

- [ ] **Step 4: `ax_radar/__init__.py`, `ax_radar/__main__.py`, `ax_radar/store.py`를 만든다**

- `__init__.py`: 한 줄 docstring만 둔다.
- `__main__.py`: `from ax_radar.cli import main` 뒤 `raise SystemExit(main())`.
- `normalize_url`: `urlsplit`으로 나눈다. scheme과 netloc은 소문자로, path는 끝의 `/`를 뗀다. query는 `&`로 쪼개 빈 조각과 키가 `utm_`로 시작하는 조각(대소문자 무시)을 버리고 원문 그대로 다시 잇는다. fragment는 버린다.
- `item_id`: `hashlib.sha1(normalize_url(url).encode("utf-8")).hexdigest()[:12]`.
- `read_jsonl`: 파일이 없으면 `[]`. 빈 줄은 건너뛴다. JSON이 아닌 줄은 `ValueError(f"{path}:{줄번호}: JSON을 읽을 수 없음")`.
- `append_jsonl`: 빈 목록이면 아무것도 하지 않는다. 부모 폴더를 만들고 `"a"` 모드로 한 줄에 하나씩 `json.dumps(record, ensure_ascii=False)`를 쓴다.
- `utc_stamp`: `now.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")`.

- [ ] **Step 5: `ax_radar/collect.py`를 만든다**

상수: `MAX_PER_SOURCE = 30`, `SUMMARY_MAX = 300`, `TITLE_MAX = 200`, `RELEASES_PER_PAGE = 10`, `SOURCE_TYPES = ("feed", "github_releases", "github_search")`.

```python
@dataclass(frozen=True)
class Source:
    name: str
    type: str
    url: str | None = None
    query: str | None = None
    repo: str | None = None
    filter: bool = True


@dataclass(frozen=True)
class Config:
    max_age_days: int
    keywords: tuple[str, ...]
    sources: tuple[Source, ...]


@dataclass
class CollectResult:
    items: list[dict]
    fetched: int
    failed: list[tuple[str, str]]
```

- `clean_text`: 태그(`<[^>]*>`)를 공백으로 바꾸고, `html.unescape`를 하고, 공백 연속을 한 칸으로 줄이고 양끝을 뗀다. `limit`보다 길면 `limit - 1`자에서 자르고 `…`를 붙인다.
- `matches_keywords`: 키워드마다 `re.search(r"(?<![A-Za-z])" + re.escape(keyword), text, re.IGNORECASE)`. 하나라도 맞으면 True.
- `parse_feed`: `feedparser.parse(content)`. `version`이 비어 있으면 `ValueError("피드 형식이 아님")`. 앞에서 `MAX_PER_SOURCE`개까지 본다. `title`이나 `link`가 없는 항목은 건너뛴다. `published`는 `published_parsed`, 없으면 `updated_parsed`를 `YYYY-MM-DD`로, 둘 다 없으면 None. `summary`는 `summary`, 없으면 첫 `content`의 `value`를 `clean_text`에 넣는다. `title`은 `clean_text(title, TITLE_MAX)`. 돌려주는 키는 `title`, `url`, `published`, `summary`.
- `parse_github_search`: JSON 객체에 `items` 목록이 없으면 `ValueError("검색 응답에 items가 없음")`. 저장소마다 `title`은 `full_name`, `url`은 `html_url`, `published`는 `created_at` 앞 10자(없으면 None), `summary`는 `clean_text(f"{description or ''} (★{stargazers_count})")`.
- `parse_github_releases`: JSON이 목록이 아니면 `ValueError("릴리스 응답이 목록이 아님")`. `draft`나 `prerelease`가 참이면 건너뛴다. `title`은 `f"{repo} {name or tag_name}"`, `url`은 `html_url`, `published`는 `published_at` 앞 10자(없으면 None), `summary`는 `clean_text(body or "")`.
- `github_search_url`: `"https://api.github.com/search/repositories?" + urlencode({"q": f"{query} created:>{cutoff.isoformat()}", "sort": "stars", "order": "desc", "per_page": MAX_PER_SOURCE})`.
- `fetch_url`: `urllib.request.Request`에 `User-Agent: ax-radar/0.1`과 받은 헤더를 넣고 `urlopen(request, timeout=timeout)`의 본문을 돌려준다. 테스트하지 않는 얇은 함수다.
- `load_sources`: `yaml.safe_load`. 문제를 모두 모아 줄바꿈으로 이은 `ValueError` 하나로 던진다. 규칙:
  - 최상위가 매핑이 아니면 `sources.yaml: 최상위는 매핑이어야 함`.
  - `max_age_days`: 1 이상의 정수(bool 제외), 기본 14. 아니면 `max_age_days: 1 이상의 정수여야 함`.
  - `keywords`: 비어 있지 않은 문자열의 목록, 기본 빈 목록. 아니면 `keywords: 문자열 목록이어야 함`.
  - `sources`: 비어 있지 않은 목록. 아니면 `sources: 하나 이상 있어야 함`.
  - 소스마다(1부터 센다. 이름이 없으면 `이름 없음`): `name: 비어 있음`, `name: 이름이 중복됨`, `type: feed, github_releases, github_search 중 하나여야 함`, feed는 `url: http:// 또는 https://로 시작해야 함`, github_releases는 `repo: owner/name 형식이어야 함`(`^[\w.-]+/[\w.-]+$`), github_search는 `query: 비어 있음`, `filter: true 또는 false여야 함`, `알 수 없는 키: <키>`. type이 틀리면 type별 필드는 검사하지 않는다.
- `collect`: 기준일은 `now.date() - timedelta(days=config.max_age_days)`. 소스를 차례로 돈다.
  - feed는 `fetch(source.url, {})`와 `parse_feed`.
  - github_search는 `fetch(github_search_url(source.query, 기준일), 헤더)`와 `parse_github_search`.
  - github_releases는 `fetch(f"https://api.github.com/repos/{source.repo}/releases?per_page={RELEASES_PER_PAGE}", 헤더)`와 `parse_github_releases(본문, source.repo)`.
  - GitHub 헤더는 `{"Accept": "application/vnd.github+json"}`이고, 환경 변수 `GITHUB_TOKEN`이 있으면 `Authorization: Bearer <값>`을 더한다. feed에는 이 헤더를 주지 않는다.
  - 가져오기나 해석에서 난 `Exception`은 `failed`에 `(source.name, f"{type(e).__name__}: {e}")`로 남기고 다음 소스로 간다.
  - 해석된 항목마다 `fetched`를 1 올린다. `published`가 있고 기준일보다 앞이면 버린다. `source.filter`가 참이고 키워드가 하나라도 있는데 `title + " " + summary`가 맞지 않으면 버린다. `item_id(url)`이 `known_ids`에 있거나 이번 실행에서 이미 나왔으면 버린다. 남은 것은 `{"id", "source", "title", "url": normalize_url(url), "published", "summary", "collected_at": utc_stamp(now)}`로 담는다.

- [ ] **Step 6: `ax_radar/cli.py`를 만든다**

뒤 Task가 같은 틀에 명령을 더하므로 틀을 고정한다.

```python
@dataclass
class Context:
    root: Path
    now: datetime
    fetch: Callable[[str, dict[str, str]], bytes]


def main(argv=None, *, now=None, fetch=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure:
            reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(prog="ax-radar", description="공개 소스의 AI 도구와 사례를 모아 주간 카드와 판정표로 만든다.")
    parser.add_argument("--root", type=Path, default=Path("."), help="저장소 루트 (기본: 현재 폴더)")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("collect", help="소스에서 새 항목을 모은다").set_defaults(run=_collect)
    args = parser.parse_args(argv)
    ctx = Context(root=args.root, now=now or datetime.now().astimezone(), fetch=fetch or fetch_url)
    try:
        return args.run(args, ctx)
    except FileNotFoundError as error:
        print(f"오류: 파일을 찾을 수 없음: {error.filename}", file=sys.stderr)
    except ValueError as error:
        for line in str(error).splitlines():
            print(f"오류: {line}", file=sys.stderr)
    return 1
```

`_collect(args, ctx)`: `load_sources(ctx.root / "sources.yaml")`, `data/items.jsonl`의 id 집합으로 `collect`를 부르고, 새 항목을 `data/items.jsonl`에, 실행 기록 `{"ts": utc_stamp(ctx.now), "cmd": "collect", "sources": 소스 수, "failed": [실패한 소스 이름], "fetched": 건수, "new": 건수}`를 `data/runs.jsonl`에 덧붙인다. 실패마다 stderr에 `실패: {이름}: {오류}`, stdout에 `수집: 소스 {n}개 중 실패 {f}개, 가져온 항목 {fetched}건, 새 항목 {new}건`을 쓴다. 모든 소스가 실패했으면 1, 아니면 0을 돌려준다.

- [ ] **Step 7: 테스트가 통과하는지 확인한다**

Run: `python -m pytest -q`
Expected: PASS (경고 없음)

- [ ] **Step 8: 커밋한다**

```bash
git add ax_radar tests/test_store.py tests/test_collect.py
git commit -m "feat: collect public sources into data/items.jsonl"
```

---

### Task 2: 판정표

**Files:**
- Create: `ax_radar/vocab.py`, `ax_radar/render.py`, `RADAR.md`(생성물)
- Modify: `ax_radar/store.py`(`write_text` 추가), `ax_radar/cli.py`(`render` 명령 추가)
- Test: `tests/test_render.py`

**Interfaces:**
- Consumes: Task 1의 `ax_radar.cli.main`, `Context`, 처리 함수 틀 `(args, ctx) -> int`. 고정 입력 `radar.yaml`.
- Produces:
  - `ax_radar.vocab`: `VERDICTS = ("채택", "시범", "연구", "참고", "보류")`, `KINDS = ("도구", "스킬", "사례", "기능", "연구")`, `TAGS = ("기구", "공정", "설비", "로봇", "SW", "공통")`
  - `ax_radar.store`: `write_text(path: Path, text: str) -> None`(부모 폴더를 만들고 UTF-8, LF로 쓴다)
  - `ax_radar.render`: `STALE_DAYS = 180`, `md_cell(value: object) -> str`, `md_link(text: str, url: str) -> str`, `load_radar(path: Path) -> list[dict]`, `render_radar(entries: list[dict], today: date) -> str`

- [ ] **Step 1: `tests/test_render.py`를 쓴다**

```python
from datetime import date

import pytest

from ax_radar.cli import main
from ax_radar.render import load_radar, md_cell, md_link, render_radar
from helpers import NOW, ROOT

HEADER = [
    "# AX 레이더 판정표",
    "",
    "{summary}",
    "",
    "판정 기준: 채택(바로 쓴다) · 시범(작게 써 본다) · 연구(더 알아본다) · 참고(알고만 있는다) · 보류(지금은 쓰지 않는다)",
    "",
    "`radar.yaml`에서 만든 파일이다. 직접 고치지 않는다.",
]
TABLE_HEAD = ["| 이름 | 무엇인가 | 직군 | 근거 | 확인일 | 이슈 |", "| --- | --- | --- | --- | --- | --- |"]
ENTRIES = [
    {"name": "beta", "url": "https://example.com/b", "what": "둘째", "verdict": "보류", "reason": "외부 전송",
     "tags": ["SW"], "checked": date(2026, 5, 1), "issue": ""},
    {"name": "Alpha", "url": "https://example.com/a", "what": "첫째 | 설명", "verdict": "채택", "reason": "줄\n바꿈",
     "tags": ["SW", "공통"], "checked": date(2026, 12, 1), "issue": "0호"},
    {"name": "alpha2", "url": "https://example.com/a2", "what": "셋째", "verdict": "채택", "reason": "근거",
     "tags": ["설비"], "checked": date(2026, 6, 14), "issue": "0호"},
]

GOOD_RADAR = """\
- name: Alpha
  url: https://example.com/a
  what: 첫째
  verdict: 채택
  reason: 근거
  tags: [SW, 공통]
  checked: 2026-12-01
  issue: 0호
- name: beta
  url: https://example.com/b
  what: 둘째
  verdict: 보류
  reason: 외부 전송
  tags: [SW]
  checked: "2026-05-01"
"""

BAD_RADAR = """\
- name: Alpha
  url: https://example.com/a
  what: 첫째
  verdict: 최고
  reason: 근거
  tags: [SW]
  checked: 2026-12-01
- name: alpha
  url: ftp://example.com/b
  what: 둘째
  verdict: 보류
  tags: [SW, 마케팅]
  checked: 12월 1일
  owner: me
"""


def page(summary, *sections):
    lines = [line.replace("{summary}", summary) for line in HEADER]
    for section in sections:
        lines += ["", *section]
    return "\n".join(lines) + "\n"


def write(tmp_path, text):
    path = tmp_path / "radar.yaml"
    path.write_text(text, encoding="utf-8")
    return path


def test_md_cell_escapes_pipes_and_newlines():
    assert md_cell("a|b\r\nc\nd") == "a\\|b c d"
    assert md_cell("  x ") == "x"
    assert md_cell(5) == "5"


def test_md_link_escapes_brackets_and_url_characters():
    assert md_link("[RFC] plan", "https://example.com/a (b)|c") == "[\\[RFC\\] plan](https://example.com/a%20%28b%29%7Cc)"


def test_render_radar_groups_sorts_and_flags_stale():
    expected = page(
        "전체 3건 · 채택 2 · 보류 1",
        ["## 채택 (2)", "", *TABLE_HEAD,
         "| [Alpha](https://example.com/a) | 첫째 \\| 설명 | SW, 공통 | 줄 바꿈 | 2026-12-01 | 0호 |",
         "| [alpha2](https://example.com/a2) | 셋째 | 설비 | 근거 | 2026-06-14 | 0호 |"],
        ["## 보류 (1)", "", *TABLE_HEAD,
         "| [beta](https://example.com/b) | 둘째 | SW | 외부 전송 | 2026-05-01 (재확인 필요) |  |"],
    )
    assert render_radar(ENTRIES, date(2026, 12, 11)) == expected


def test_render_radar_without_entries():
    assert render_radar([], date(2026, 12, 11)) == page("전체 0건")


def test_load_radar_normalises_dates_and_defaults(tmp_path):
    entries = load_radar(write(tmp_path, GOOD_RADAR))
    assert [e["checked"] for e in entries] == [date(2026, 12, 1), date(2026, 5, 1)]
    assert [e["issue"] for e in entries] == ["0호", ""]


def test_load_radar_reports_every_problem(tmp_path):
    with pytest.raises(ValueError) as error:
        load_radar(write(tmp_path, BAD_RADAR))
    message = str(error.value)
    for expected in ["1번 (Alpha): verdict:", "2번 (alpha): name: 이름이 중복됨", "2번 (alpha): url:",
                     "2번 (alpha): reason:", "2번 (alpha): tags:", "2번 (alpha): checked:",
                     "2번 (alpha): 알 수 없는 키: owner"]:
        assert expected in message


def test_load_radar_rejects_a_mapping(tmp_path):
    with pytest.raises(ValueError):
        load_radar(write(tmp_path, "entries: []\n"))


def test_seed_radar_file_loads():
    assert len(load_radar(ROOT / "radar.yaml")) >= 1


def test_committed_radar_md_lists_every_entry():
    text = (ROOT / "RADAR.md").read_text(encoding="utf-8")
    assert all(f"[{md_cell(entry['name'])}]" in text for entry in load_radar(ROOT / "radar.yaml"))


def test_render_command_writes_radar_md(tmp_path, capsys):
    write(tmp_path, GOOD_RADAR)
    assert main(["--root", str(tmp_path), "render"], now=NOW) == 0
    assert capsys.readouterr().out == "판정표 생성: RADAR.md (2건)\n"
    expected = render_radar(load_radar(tmp_path / "radar.yaml"), NOW.date())
    assert (tmp_path / "RADAR.md").read_text(encoding="utf-8") == expected


def test_render_command_rejects_bad_file_and_writes_nothing(tmp_path, capsys):
    write(tmp_path, BAD_RADAR)
    assert main(["--root", str(tmp_path), "render"], now=NOW) == 1
    assert capsys.readouterr().err.startswith("오류: 1번 (Alpha): verdict:")
    assert not (tmp_path / "RADAR.md").exists()
```

- [ ] **Step 2: 테스트가 실패하는지 확인한다**

Run: `python -m pytest tests/test_render.py -q`
Expected: FAIL, `ModuleNotFoundError: No module named 'ax_radar.render'`

- [ ] **Step 3: `ax_radar/vocab.py`를 만들고 `ax_radar/store.py`에 `write_text`를 더한다**

`vocab.py`는 Interfaces에 적은 세 튜플만 둔다. `write_text`는 부모 폴더를 만들고 `path.write_text(text, encoding="utf-8", newline="\n")`.

- [ ] **Step 4: `ax_radar/render.py`를 만든다**

- `md_cell`: `str(value)`에서 `|`를 `\|`로, 줄바꿈(`\r\n`, `\n`, `\r`)을 공백 한 칸으로 바꾸고 양끝을 뗀다.
- `md_link`: 글자는 `md_cell` 뒤 `[`와 `]` 앞에 `\`를 붙인다. 주소는 공백을 `%20`, `(`를 `%28`, `)`를 `%29`, `|`를 `%7C`로 바꾼다. `[글자](주소)`를 돌려준다.
- `load_radar`: `yaml.safe_load`. 최상위가 목록이 아니면 `ValueError("radar.yaml: 최상위는 목록이어야 함")`. 문제를 모두 모아 줄바꿈으로 이은 `ValueError` 하나로 던진다. 항목마다(1부터, 이름이 없으면 `이름 없음`) 다음 순서로 본다.
  - `name: 비어 있음`, `name: 이름이 중복됨`(대소문자 무시)
  - `url: http:// 또는 https://로 시작해야 함`
  - `what: 비어 있음`
  - `verdict: 채택, 시범, 연구, 참고, 보류 중 하나여야 함`
  - `reason: 비어 있음`
  - `tags: 기구, 공정, 설비, 로봇, SW, 공통 중에서 하나 이상 골라야 함`
  - `checked: YYYY-MM-DD 날짜여야 함`(`date`나 ISO 문자열을 받아 `date`로 바꾼다)
  - `issue`: 없으면 `""`, 있으면 `str`로 바꾼다
  - `알 수 없는 키: <키>`
- `render_radar`: 줄을 `\n`으로 잇고 끝에 `\n` 하나를 붙인다.
  - 머리: `# AX 레이더 판정표`, 빈 줄, 요약 줄, 빈 줄, 판정 기준 줄, 빈 줄, 안내 줄(테스트의 `HEADER`와 같다).
  - 요약 줄: `전체 {N}건` 뒤에 건수가 1 이상인 판정마다 ` · {판정} {건수}`를 `VERDICTS` 순서로 붙인다.
  - 판정마다(`VERDICTS` 순서, 건수가 0이면 건너뛴다) 빈 줄, `## {판정} ({건수})`, 빈 줄, 표 머리 두 줄, 이름의 `casefold()` 순으로 행.
  - 행: `"| " + " | ".join(칸들) + " |"`. 칸은 `md_link(name, url)`, `md_cell(what)`, `md_cell(", ".join(tags))`, `md_cell(reason)`, 확인일, `md_cell(issue)`.
  - 확인일: `checked.isoformat()`. `(today - checked).days > STALE_DAYS`이면 뒤에 ` (재확인 필요)`를 붙인다.

- [ ] **Step 5: `ax_radar/cli.py`에 `render` 명령을 더한다**

`commands.add_parser("render", help="radar.yaml로 RADAR.md를 만든다").set_defaults(run=_render)`. `_render`: `load_radar(ctx.root / "radar.yaml")`, `write_text(ctx.root / "RADAR.md", render_radar(entries, ctx.now.date()))`, stdout에 `판정표 생성: RADAR.md ({N}건)`, 0 반환.

- [ ] **Step 6: 시드 판정표를 만든다**

Run: `python -m ax_radar render`
Expected: `판정표 생성: RADAR.md (12건)`

- [ ] **Step 7: 테스트가 통과하는지 확인한다**

Run: `python -m pytest -q`
Expected: PASS (경고 없음)

- [ ] **Step 8: 커밋한다**

```bash
git add ax_radar tests/test_render.py RADAR.md
git commit -m "feat: render radar.yaml into RADAR.md"
```

---

### Task 3: 분류와 주간 이슈

**Files:**
- Create: `ax_radar/triage.py`, `ax_radar/issue.py`
- Modify: `ax_radar/cli.py`(`inbox`, `triage-apply`, `issue` 명령 추가)
- Test: `tests/test_triage.py`, `tests/test_issue.py`

**Interfaces:**
- Consumes: `ax_radar.store`의 `read_jsonl`, `append_jsonl`, `write_text`, `utc_stamp`. `ax_radar.vocab`의 `KINDS`, `TAGS`. `ax_radar.render`의 `md_cell`, `md_link`. `ax_radar.cli`의 `main`, `Context`.
- Produces:
  - `ax_radar.triage`: `inbox(items: list[dict], triaged_ids: set[str], limit: int) -> list[dict]`, `validate_triage(records: object, known_ids: set[str], triaged_ids: set[str]) -> list[str]`
  - `ax_radar.issue`: `MIN_RELEVANCE = 3`, `iso_week(day: date) -> str`, `week_range(week: str) -> tuple[date, date]`, `week_candidates(items: list[dict], triage: list[dict], week: str, top: int) -> list[dict]`, `read_cards(cards_dir: Path) -> list[dict]`, `render_issue(week: str, candidates: list[dict], cards: list[dict]) -> str`

- [ ] **Step 1: `tests/test_triage.py`를 쓴다**

```python
import json

import pytest

from ax_radar.cli import main
from ax_radar.store import append_jsonl, read_jsonl
from ax_radar.triage import inbox, validate_triage
from helpers import NOW

A, B, C = "a" * 12, "b" * 12, "c" * 12


def item(letter, title, published="2026-12-10"):
    return {"id": letter * 12, "source": "Blog", "title": title, "url": f"https://example.com/{letter}",
            "published": published, "summary": f"summary {letter}", "collected_at": "2026-12-10T00:00:00Z"}


ITEMS = [item("a", "Agent skills"), item("b", "MCP note 🚀", None), item("c", "Third")]
KNOWN = {A, B, C}


def rec(**change):
    base = {"id": A, "summary_ko": "에이전트 스킬 묶음", "kind": "스킬", "tags": ["SW"], "relevance": 4,
            "reason": "SW 직군이 바로 써 볼 수 있음", "installable": True}
    base.update(change)
    return base


def seed(root, triaged=()):
    append_jsonl(root / "data" / "items.jsonl", ITEMS)
    append_jsonl(root / "data" / "triage.jsonl", [{**rec(id=i), "triaged_at": "2026-12-10"} for i in triaged])


def apply(root, records, capsys):
    path = root / "triage.json"
    path.write_text(json.dumps(records, ensure_ascii=False), encoding="utf-8")
    code = main(["--root", str(root), "triage-apply", str(path)], now=NOW)
    return code, capsys.readouterr()


def test_inbox_skips_triaged_keeps_order_and_limits():
    assert inbox(ITEMS, {A}, 1) == [{"id": B, "source": "Blog", "title": "MCP note 🚀",
                                    "url": "https://example.com/b", "published": None, "summary": "summary b"}]
    assert [i["id"] for i in inbox(ITEMS, set(), 50)] == [A, B, C]


def test_validate_accepts_good_records():
    assert validate_triage([rec(), rec(id=B, model="haiku")], KNOWN, set()) == []


@pytest.mark.parametrize("change, expected", [
    ({"id": "z" * 12}, "1번 (zzzzzzzzzzzz): id: 알 수 없는 id"),
    ({"kind": "뉴스"}, "1번 (aaaaaaaaaaaa): kind:"),
    ({"tags": []}, "1번 (aaaaaaaaaaaa): tags:"),
    ({"tags": ["SW", "마케팅"]}, "1번 (aaaaaaaaaaaa): tags:"),
    ({"relevance": 6}, "1번 (aaaaaaaaaaaa): relevance:"),
    ({"relevance": True}, "1번 (aaaaaaaaaaaa): relevance:"),
    ({"relevance": 3.5}, "1번 (aaaaaaaaaaaa): relevance:"),
    ({"summary_ko": " "}, "1번 (aaaaaaaaaaaa): summary_ko:"),
    ({"summary_ko": "가" * 201}, "1번 (aaaaaaaaaaaa): summary_ko:"),
    ({"reason": ""}, "1번 (aaaaaaaaaaaa): reason:"),
    ({"installable": "yes"}, "1번 (aaaaaaaaaaaa): installable:"),
    ({"model": 3}, "1번 (aaaaaaaaaaaa): model:"),
    ({"extra": 1}, "1번 (aaaaaaaaaaaa): 알 수 없는 키: extra"),
])
def test_validate_rejects_one_bad_value(change, expected):
    errors = validate_triage([rec(**change)], KNOWN, set())
    assert len(errors) == 1 and errors[0].startswith(expected)


def test_validate_rejects_missing_key():
    record = rec()
    del record["reason"]
    assert validate_triage([record], KNOWN, set()) == ["1번 (aaaaaaaaaaaa): reason: 비어 있음"]


def test_validate_rejects_triaged_and_repeated_ids():
    assert validate_triage([rec()], KNOWN, {A}) == ["1번 (aaaaaaaaaaaa): id: 이미 분류된 id"]
    assert validate_triage([rec(), rec()], KNOWN, set()) == ["2번 (aaaaaaaaaaaa): id: 파일 안에서 중복됨"]


def test_validate_rejects_wrong_shapes():
    assert validate_triage({"id": A}, KNOWN, set()) == ["분류 파일은 JSON 배열이어야 함"]
    assert validate_triage(["x"], KNOWN, set()) == ["1번 (id 없음): 객체가 아님"]
    assert validate_triage([{}], KNOWN, set())[0] == "1번 (id 없음): id: 비어 있음"


def test_inbox_command_prints_untriaged_json(tmp_path, capsys):
    seed(tmp_path, triaged=[A])
    assert main(["--root", str(tmp_path), "inbox", "--limit", "5"], now=NOW) == 0
    assert [i["id"] for i in json.loads(capsys.readouterr().out)] == [B, C]


def test_inbox_command_writes_utf8_file(tmp_path, capsys):
    seed(tmp_path)
    out = tmp_path / "inbox.json"
    assert main(["--root", str(tmp_path), "inbox", "--out", str(out)], now=NOW) == 0
    assert capsys.readouterr().out == f"받은 항목 3건: {out}\n"
    assert json.loads(out.read_text(encoding="utf-8"))[1]["title"] == "MCP note 🚀"


def test_triage_apply_stores_records_with_date_and_logs_run(tmp_path, capsys):
    seed(tmp_path)
    code, captured = apply(tmp_path, [rec(), rec(id=B, model="haiku")], capsys)
    assert (code, captured.out) == (0, "분류 저장: 2건\n")
    stored = read_jsonl(tmp_path / "data" / "triage.jsonl")
    assert stored[0] == {**rec(), "triaged_at": "2026-12-11"}
    assert stored[1]["model"] == "haiku"
    assert read_jsonl(tmp_path / "data" / "runs.jsonl")[-1] == {
        "ts": "2026-12-11T00:00:00Z", "cmd": "triage-apply", "applied": 2}


def test_triage_apply_rejects_the_whole_file_on_one_error(tmp_path, capsys):
    seed(tmp_path)
    code, captured = apply(tmp_path, [rec(), rec(id=B, relevance=9)], capsys)
    assert code == 1
    assert captured.err.startswith("오류: 2번 (bbbbbbbbbbbb): relevance:")
    assert not (tmp_path / "data" / "triage.jsonl").exists()
    assert not (tmp_path / "data" / "runs.jsonl").exists()


def test_triage_apply_twice_is_rejected(tmp_path, capsys):
    seed(tmp_path)
    assert apply(tmp_path, [rec()], capsys)[0] == 0
    code, captured = apply(tmp_path, [rec()], capsys)
    assert code == 1 and "이미 분류된 id" in captured.err
    assert len(read_jsonl(tmp_path / "data" / "triage.jsonl")) == 1


def test_triage_apply_reports_unreadable_json(tmp_path, capsys):
    seed(tmp_path)
    path = tmp_path / "triage.json"
    path.write_text("not json", encoding="utf-8")
    assert main(["--root", str(tmp_path), "triage-apply", str(path)], now=NOW) == 1
    assert capsys.readouterr().err.startswith("오류: JSON을 읽을 수 없음")
```

- [ ] **Step 2: `tests/test_issue.py`를 쓴다**

```python
from datetime import date

import pytest

from ax_radar.cli import main
from ax_radar.issue import iso_week, read_cards, render_issue, week_candidates, week_range
from ax_radar.store import append_jsonl
from helpers import NOW


def item(letter, title, published):
    return {"id": letter * 12, "source": "Blog", "title": title, "url": f"https://example.com/{letter}",
            "published": published, "summary": "s", "collected_at": "2026-12-10T00:00:00Z"}


def triage(letter, relevance, triaged_at):
    return {"id": letter * 12, "summary_ko": f"요약 {letter}", "kind": "도구", "tags": ["공통"],
            "relevance": relevance, "reason": "근거", "installable": False, "triaged_at": triaged_at}


ITEMS = [item("a", "Alpha", "2026-12-10"), item("b", "Beta", None), item("c", "Gamma", "2026-12-09"),
         item("d", "Delta", "2026-12-01"), item("e", "Epsilon", "2026-12-08")]
TRIAGE = [
    triage("a", 4, "2026-12-11"),
    triage("b", 5, "2026-12-07"),  # Monday of W50, undated item
    triage("c", 5, "2026-12-13"),  # Sunday of W50
    triage("d", 5, "2026-12-06"),  # previous week
    triage("e", 2, "2026-12-11"),  # below MIN_RELEVANCE
]
CARD = """\
---
title: {title}
url: https://example.com/tool
one_liner: 문서를 지식 그래프로 만든다
tags: [설비, SW]
verdict: 시범
status: 잠정
---

## 무엇인가

본문
"""
ISSUE_HEAD = ["# AX 레이더 2026-W50", "", "기간: 2026-12-07 ~ 2026-12-13", "", "## 이번 주 카드", ""]
CANDIDATE_INTRO = ["", "## 후보", "",
                   "그 주에 분류한 항목 가운데 관련도 3 이상을 높은 순으로 보여 준다. 여기서 3~5건을 골라 카드를 쓴다.", ""]


def letters(candidates):
    return [candidate["id"][0] for candidate in candidates]


def seed(root):
    append_jsonl(root / "data" / "items.jsonl", ITEMS)
    append_jsonl(root / "data" / "triage.jsonl", TRIAGE)


def test_iso_week_and_range():
    assert iso_week(date(2026, 12, 11)) == "2026-W50"
    assert iso_week(date(2027, 1, 1)) == "2026-W53"
    assert week_range("2026-W50") == (date(2026, 12, 7), date(2026, 12, 13))


@pytest.mark.parametrize("week", ["2026-50", "2026-W54", "W50"])
def test_week_range_rejects_bad_weeks(week):
    with pytest.raises(ValueError, match="주차 형식이 잘못됨"):
        week_range(week)


def test_week_candidates_filters_sorts_and_limits():
    assert letters(week_candidates(ITEMS, TRIAGE, "2026-W50", 10)) == ["c", "b", "a"]
    assert letters(week_candidates(ITEMS, TRIAGE, "2026-W50", 2)) == ["c", "b"]
    first = week_candidates(ITEMS, TRIAGE, "2026-W50", 1)[0]
    assert (first["title"], first["url"], first["summary_ko"], first["relevance"]) == (
        "Gamma", "https://example.com/c", "요약 c", 5)


def test_week_candidates_ignores_triage_without_item():
    assert week_candidates([], TRIAGE, "2026-W50", 10) == []


def test_read_cards_sorted_with_defaults(tmp_path):
    (tmp_path / "b-tool.md").write_text(CARD.format(title="B tool"), encoding="utf-8")
    (tmp_path / "a-tool.md").write_text("---\ntitle: A tool\n---\n", encoding="utf-8")
    (tmp_path / "notes.txt").write_text("not a card", encoding="utf-8")
    assert read_cards(tmp_path) == [
        {"file": "a-tool.md", "title": "A tool", "one_liner": "", "tags": [], "verdict": "", "status": "잠정"},
        {"file": "b-tool.md", "title": "B tool", "one_liner": "문서를 지식 그래프로 만든다",
         "tags": ["설비", "SW"], "verdict": "시범", "status": "잠정"},
    ]


def test_read_cards_missing_dir_is_empty(tmp_path):
    assert read_cards(tmp_path / "cards") == []


@pytest.mark.parametrize("text", [
    "no front matter", "---\ntitle: [unclosed\n---\n", "---\nurl: https://example.com\n---\n", "---\ntitle: X\n"])
def test_read_cards_names_the_broken_file(tmp_path, text):
    (tmp_path / "broken.md").write_text(text, encoding="utf-8")
    with pytest.raises(ValueError, match="broken.md"):
        read_cards(tmp_path)


def test_render_issue_with_cards_and_candidates():
    cards = [
        {"file": "graphify.md", "title": "Graphify", "one_liner": "문서를 지식 그래프로 만든다",
         "tags": ["설비", "SW"], "verdict": "시범", "status": "잠정"},
        {"file": "kev.md", "title": "Kev", "one_liner": "", "tags": [], "verdict": "", "status": "확정"},
    ]
    candidate = {**item("b", "Beta [new]", None), **triage("b", 5, "2026-12-07"),
                 "summary_ko": "요약 | 하나", "installable": True}
    expected = "\n".join([
        *ISSUE_HEAD,
        "| 카드 | 한 줄 | 직군 | 판정 |",
        "| --- | --- | --- | --- |",
        "| [Graphify](cards/graphify.md) | 문서를 지식 그래프로 만든다 | 설비, SW | 시범 (잠정) |",
        "| [Kev](cards/kev.md) |  |  | 미정 |",
        *CANDIDATE_INTRO,
        "| 관련도 | 제목 | 종류 | 직군 | 요약 | 근거 | 설치형 | id |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
        "| 5 | [Beta \\[new\\]](https://example.com/b) | 도구 | 공통 | 요약 \\| 하나 | 근거 | 예 | `bbbbbbbbbbbb` |",
    ]) + "\n"
    assert render_issue("2026-W50", [candidate], cards) == expected


def test_render_issue_empty():
    expected = "\n".join([*ISSUE_HEAD, "아직 카드가 없다.", *CANDIDATE_INTRO, "관련도 3 이상인 항목이 없다."]) + "\n"
    assert render_issue("2026-W50", [], []) == expected


def test_issue_command_writes_readme_and_is_repeatable(tmp_path, capsys):
    seed(tmp_path)
    cards = tmp_path / "issues" / "2026-W50" / "cards"
    cards.mkdir(parents=True)
    (cards / "b-tool.md").write_text(CARD.format(title="B tool"), encoding="utf-8")
    assert main(["--root", str(tmp_path), "issue"], now=NOW) == 0
    assert capsys.readouterr().out == "이슈 생성: issues/2026-W50/README.md (후보 3건, 카드 1건)\n"
    readme = tmp_path / "issues" / "2026-W50" / "README.md"
    first = readme.read_text(encoding="utf-8")
    assert first == render_issue("2026-W50", week_candidates(ITEMS, TRIAGE, "2026-W50", 10), read_cards(cards))
    assert main(["--root", str(tmp_path), "issue"], now=NOW) == 0
    assert readme.read_text(encoding="utf-8") == first


def test_issue_command_takes_week_and_top(tmp_path, capsys):
    seed(tmp_path)
    assert main(["--root", str(tmp_path), "issue", "--week", "2026-W49", "--top", "1"], now=NOW) == 0
    assert capsys.readouterr().out == "이슈 생성: issues/2026-W49/README.md (후보 1건, 카드 0건)\n"


def test_issue_command_rejects_bad_week(tmp_path, capsys):
    seed(tmp_path)
    assert main(["--root", str(tmp_path), "issue", "--week", "2026-50"], now=NOW) == 1
    assert capsys.readouterr().err.startswith("오류: 주차 형식이 잘못됨")
```

- [ ] **Step 3: 테스트가 실패하는지 확인한다**

Run: `python -m pytest tests/test_triage.py tests/test_issue.py -q`
Expected: FAIL, `ModuleNotFoundError: No module named 'ax_radar.triage'`

- [ ] **Step 4: `ax_radar/triage.py`를 만든다**

- `inbox`: `triaged_ids`에 없는 항목을 파일 순서대로 앞에서 `limit`개. 키는 `id`, `source`, `title`, `url`, `published`, `summary`만 남긴다.
- `validate_triage`: 문제 문자열의 목록을 돌려준다. 빈 목록이면 통과다.
  - 목록이 아니면 `["분류 파일은 JSON 배열이어야 함"]`.
  - 기록마다(1부터) 접두사는 `{i}번 ({id})`이고 id가 문자열이 아니거나 없으면 `{i}번 (id 없음)`이다. 객체가 아니면 `객체가 아님` 하나만 남긴다.
  - 다음 순서로 본다. 한 필드에는 문제를 하나만 남긴다.
    - `id`: `비어 있음`, `알 수 없는 id`(`known_ids`에 없음), `이미 분류된 id`(`triaged_ids`에 있음), `파일 안에서 중복됨`(앞 기록에 같은 id)
    - `summary_ko`: `비어 있음`(없음, 문자열 아님, 공백뿐), `200자를 넘음`
    - `kind`: `도구, 스킬, 사례, 기능, 연구 중 하나여야 함`
    - `tags`: `기구, 공정, 설비, 로봇, SW, 공통 중에서 하나 이상 골라야 함`(목록 아님, 빈 목록, 허용되지 않은 값)
    - `relevance`: `0~5 정수여야 함`(bool과 실수는 거부)
    - `reason`: `비어 있음`, `200자를 넘음`
    - `installable`: `true 또는 false여야 함`
    - `model`(선택): `문자열이어야 함`
    - 그 밖의 키마다 `알 수 없는 키: <키>`(필드 이름 없이 접두사 바로 뒤에 쓴다)

- [ ] **Step 5: `ax_radar/issue.py`를 만든다**

- `iso_week`: `day.isocalendar()`로 `f"{year}-W{week:02d}"`.
- `week_range`: `^\d{4}-W\d{2}$`에 맞지 않거나 `date.fromisocalendar`가 실패하면 `ValueError(f"주차 형식이 잘못됨: {week} (예: 2026-W50)")`. 월요일과 일요일을 돌려준다.
- `week_candidates`: `triaged_at`이 그 주 안이고 `relevance >= MIN_RELEVANCE`인 분류 기록을 같은 id의 항목과 합친다(`{**항목, **분류}`). 항목이 없는 기록은 버린다. 정렬은 관련도 내림차순, 그다음 `published` 내림차순(None은 맨 뒤), 그다음 `title`. 앞에서 `top`개.
- `read_cards`: 폴더가 없으면 `[]`. `*.md`를 파일 이름순으로 읽는다. `splitlines()`의 첫 줄이 `---`이고 뒤에 `---`만 있는 줄이 또 있어야 한다. 그 사이를 `yaml.safe_load`해서 매핑이고 `title`이 비어 있지 않은 문자열이어야 한다. `tags`는 목록이어야 한다. 어긋나면 `ValueError(f"{파일 이름}: 머리말을 읽을 수 없음")`. 돌려주는 키는 `file`, `title`, `one_liner`(기본 `""`), `tags`(기본 `[]`), `verdict`(기본 `""`), `status`(기본 `"잠정"`).
- `render_issue`: 테스트의 기대 문자열과 같은 모양으로 만든다. 줄을 `\n`으로 잇고 끝에 `\n` 하나.
  - 카드 행: `md_link(title, "cards/" + file)`, `md_cell(one_liner)`, `md_cell(", ".join(tags))`, 판정 칸. 판정 칸은 `verdict`가 비면 `미정`이고, `status`가 `확정`이 아니면 뒤에 ` (잠정)`을 붙인다. 단 `verdict`가 비어 있으면 붙이지 않는다.
  - 후보 행: `relevance`, `md_link(title, url)`, `kind`, `", ".join(tags)`, `summary_ko`, `reason`, `예`나 `아니오`, 백틱으로 감싼 `id`. 글자 칸은 `md_cell`을 거친다.

- [ ] **Step 6: `ax_radar/cli.py`에 명령 셋을 더한다**

- `inbox [--limit N] [--out FILE]`(`--limit` 기본 50): `data/items.jsonl`과 `data/triage.jsonl`을 읽어 `inbox(...)`를 `json.dumps(..., ensure_ascii=False, indent=2)`로 만든다. `--out`이 있으면 `write_text(Path(FILE), 본문 + "\n")`을 하고 stdout에 `받은 항목 {N}건: {FILE}`, 없으면 본문을 stdout에 쓴다.
- `triage-apply FILE`: FILE을 UTF-8로 읽어 `json.loads`. 실패하면 `ValueError(f"JSON을 읽을 수 없음: {FILE}")`. `validate_triage(기록, 항목 id 집합, 분류된 id 집합)`의 문제가 있으면 줄바꿈으로 이은 `ValueError`로 던진다(아무것도 쓰지 않는다). 없으면 기록마다 `triaged_at`을 `ctx.now.date().isoformat()`으로 더해 `data/triage.jsonl`에 덧붙이고, 실행 기록 `{"ts": utc_stamp(ctx.now), "cmd": "triage-apply", "applied": N}`을 `data/runs.jsonl`에 덧붙이고, stdout에 `분류 저장: {N}건`.
- `issue [--week YYYY-Www] [--top N]`(`--top` 기본 10, `--week` 기본 `iso_week(ctx.now.date())`): `week_candidates`와 `read_cards(ctx.root / "issues" / week / "cards")`로 `render_issue`를 만들어 `issues/{week}/README.md`에 쓴다. stdout에 `이슈 생성: issues/{week}/README.md (후보 {N}건, 카드 {M}건)`.

- [ ] **Step 7: 테스트가 통과하는지 확인한다**

Run: `python -m pytest -q`
Expected: PASS (경고 없음)

- [ ] **Step 8: 커밋한다**

```bash
git add ax_radar tests/test_triage.py tests/test_issue.py
git commit -m "feat: triage inbox, apply and weekly issue"
```

---

### Task 4: 스킬, 문서, 자동화

**Files:**
- Create: `skills/radar-triage/SKILL.md`, `skills/radar-card/SKILL.md`, `AGENTS.md`, `CLAUDE.md`, `README.md`
- Test: `tests/test_repo_files.py`

**Interfaces:**
- Consumes: 앞 Task의 명령 다섯(`collect`, `inbox`, `triage-apply`, `issue`, `render`)과 그 출력 문구. `ax_radar.issue.read_cards`. 고정 입력 `CONTEXT.md`, `skills/radar-card/card-template.md`, 워크플로 2개, `sources.yaml`, `radar.yaml`.
- Produces: 없음(마지막 Task).

- [ ] **Step 1: `tests/test_repo_files.py`를 쓴다**

```python
import shutil

import pytest
import yaml

from ax_radar.issue import read_cards
from helpers import ROOT

SKILLS = ["radar-triage", "radar-card"]
COMMANDS = ["ax-radar collect", "ax-radar inbox", "ax-radar triage-apply", "ax-radar issue", "ax-radar render"]


def front_matter(path):
    text = path.read_text(encoding="utf-8")
    assert text.startswith("---\n")
    return yaml.safe_load(text.split("---\n")[1]), text


@pytest.mark.parametrize("name", SKILLS)
def test_skill_front_matter(name):
    meta, text = front_matter(ROOT / "skills" / name / "SKILL.md")
    assert set(meta) == {"name", "description"}
    assert meta["name"] == name
    assert meta["description"].startswith("Use when") and len(meta["description"]) <= 1024
    assert "CONTEXT.md" in text


def test_triage_skill_names_its_commands_and_values():
    text = (ROOT / "skills" / "radar-triage" / "SKILL.md").read_text(encoding="utf-8")
    for expected in ["ax-radar inbox", "ax-radar triage-apply", "ax-radar issue", "summary_ko", "installable",
                     "도구", "스킬", "사례", "기능", "연구", "기구", "공정", "설비", "로봇", "SW", "공통"]:
        assert expected in text


def test_card_skill_names_template_scan_and_status():
    text = (ROOT / "skills" / "radar-card" / "SKILL.md").read_text(encoding="utf-8")
    for expected in ["card-template.md", "skillspector scan", "--no-llm", "미검사", "잠정", "ax-radar issue", "radar.yaml"]:
        assert expected in text


def test_card_template_is_a_readable_card(tmp_path):
    template = ROOT / "skills" / "radar-card" / "card-template.md"
    shutil.copy(template, tmp_path / "example.md")
    assert read_cards(tmp_path)[0]["status"] == "잠정"
    text = template.read_text(encoding="utf-8")
    positions = [text.index(heading) for heading in
                 ["## 무엇인가", "## 우리 일의 어디에", "## 써 보려면", "## 판정과 근거", "## 주의", "## 출처"]]
    assert positions == sorted(positions)


def test_docs_cover_every_command_and_both_skills():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    agents = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
    for command in COMMANDS:
        assert command in readme
    for name in SKILLS:
        assert f"skills/{name}/SKILL.md" in agents
    assert (ROOT / "CLAUDE.md").read_text(encoding="utf-8").strip() == "@AGENTS.md"


def test_workflows_parse_with_expected_triggers():
    def load(name):
        workflow = yaml.safe_load((ROOT / ".github" / "workflows" / name).read_text(encoding="utf-8"))
        return workflow, workflow[True]  # PyYAML reads the key `on` as boolean True

    ci, ci_on = load("ci.yml")
    assert set(ci_on) == {"push", "pull_request"} and ci["permissions"] == {"contents": "read"}
    collect, collect_on = load("collect.yml")
    assert collect_on["schedule"] == [{"cron": "17 21 * * *"}] and "workflow_dispatch" in collect_on
    assert collect["permissions"] == {"contents": "write"}
```

- [ ] **Step 2: 테스트가 실패하는지 확인한다**

Run: `python -m pytest tests/test_repo_files.py -q`
Expected: 스킬과 문서 테스트 5개가 FAIL(파일 없음). 카드 양식 테스트와 워크플로 테스트 2개는 고정 입력을 지키는 테스트라 처음부터 PASS다.

- [ ] **Step 3: `skills/radar-triage/SKILL.md`를 쓴다**

머리말은 그대로 쓴다.

```markdown
---
name: radar-triage
description: Use when the AX radar inbox has untriaged items that need Korean summaries, job tags and relevance scores before the weekly issue is built.
---
```

본문은 한국어로 쓰고 다음을 담는다. 문장은 구현자가 쓴다.

- 개요: 받은 항목에 요약, 종류, 직군, 관련도를 붙인다. 판정(채택, 시범 등)은 하지 않는다.
- 순서:
  1. `CONTEXT.md`를 읽는다.
  2. `ax-radar inbox --limit 50 --out inbox.json`. 0건이면 끝낸다.
  3. 항목마다 기록을 만들어 `triage.json`(JSON 배열)에 쓴다.
  4. `ax-radar triage-apply triage.json`. 오류가 나오면 그 기록을 고쳐 파일 전체를 다시 적용한다(하나라도 틀리면 전체가 거부된다).
  5. 받은 항목이 0건이 될 때까지 2~4를 되풀이한다.
  6. `ax-radar issue`를 돌리고 후보 수를 알린다.
- 기록 형식 표: `id`(inbox의 값 그대로), `summary_ko`(한국어 한두 문장, 200자 이내), `kind`(도구, 스킬, 사례, 기능, 연구), `tags`(기구, 공정, 설비, 로봇, SW, 공통에서 하나 이상), `relevance`(0~5 정수), `reason`(관련도의 근거, 200자 이내), `installable`(설치하거나 실행하는 것이면 true), `model`(선택, 분류에 쓴 모델 이름).
- 관련도 기준 표: 5 이번 달 안에 써 볼 수 있고 효과를 잴 방법이 보인다 / 4 쓸 수 있으나 준비(보안 검토, 데이터, 환경)가 필요하다 / 3 방향은 맞지만 당장 쓸 곳이 분명하지 않다 / 2 알아 두면 좋은 동향 / 1 관련이 약하다 / 0 무관하거나 광고, 채용, 실적 발표.
- 규칙: 제목과 요약만으로 판단하고, 관련도 4 이상으로 보이는데 정보가 모자랄 때만 원문을 연다(토큰을 아낀다). 과장 문구를 옮기지 않는다. 자체 보고 수치는 "자체 보고"라고 적는다. 별 수는 부풀릴 수 있으므로 별 수만으로 관련도를 올리지 않고, 새로 생긴 저장소는 `reason`에 "신생 저장소"라고 적는다. `data/*.jsonl`을 직접 고치지 않는다. 내부 정보를 쓰지 않는다.
- 모델: 분류는 가벼운 모델로 충분하다.
- 흔한 실수: 허용되지 않은 `kind`나 `tags` 값, 이미 분류한 id를 다시 넣음, 요약을 영어로 씀, 200자를 넘김.
- 완성 예시: inbox 항목 하나와 그에 대한 기록 하나(JSON).

- [ ] **Step 4: `skills/radar-card/SKILL.md`를 쓴다**

머리말은 그대로 쓴다.

```markdown
---
name: radar-card
description: Use when a candidate from the weekly AX radar issue has been picked and needs a one-page Korean card, or an existing card needs revising.
---
```

본문은 한국어로 쓰고 다음을 담는다.

- 개요: 사람이 고른 후보 하나를 한 장짜리 카드로 쓴다. 판정은 잠정이고 확정은 사람이 한다.
- 순서:
  1. `CONTEXT.md`와 `issues/<주차>/README.md`의 후보 표에서 대상을 확인한다. 사람이 고르지 않은 후보는 쓰지 않는다.
  2. 1차 출처(공식 저장소, 공식 문서, 공식 블로그)를 읽는다. 기사나 2차 자료만으로 쓰지 않는다.
  3. `skills/radar-card/card-template.md`를 `issues/<주차>/cards/<slug>.md`로 복사해 채운다. slug는 영문 소문자, 숫자, 하이픈만 쓴다.
  4. 설치형이면 검사한다. SkillSpector가 깔려 있으면 `skillspector scan <저장소 주소나 경로> --no-llm --format json`을 돌려 `scan`에 권고와 점수를 `SAFE (12점)`처럼 적는다. 깔려 있지 않으면 `미검사`로 둔다. 이 검사는 의존성 이름을 OSV.dev에 조회하므로 외부 전송이 막힌 환경에서는 돌리지 않고 `미검사`로 둔다.
  5. `ax-radar issue --week <주차>`로 목록을 다시 만든다.
  6. 사람이 읽고 고친 뒤 `status: 확정`으로 바꾸고 `radar.yaml`에 올린다. 이 단계는 사람이 한다. 에이전트는 사람이 시킬 때만 `radar.yaml`을 고친다.
- 쓰는 규칙: 본문은 한글 600자 안팎으로 한 장을 넘기지 않는다. 원문을 옮기지 않고 풀어 쓴다. 수치에는 누가 쟀는지 적는다. 확인하지 못한 것은 "확인 필요"로 적는다. 도구를 설치하거나 실행하지 않는다(검사만 한다). 내부 정보를 쓰지 않는다. 머리말의 `status`는 `잠정`으로 둔다.
- 모델: 카드 문안은 상위 모델로 쓴다.
- 흔한 실수: 공식 설명을 그대로 옮김, 자체 보고 수치를 사실처럼 씀, `status`를 `확정`으로 바꿈, 파일 이름에 한글이나 공백을 씀.
- 완성 예시: SkillSpector 카드 한 장. 써도 되는 사실은 다음뿐이다: 스킬과 MCP 서버를 검사하는 NVIDIA의 공개 스캐너다. 라이선스는 Apache-2.0이다. `--no-llm`은 정적 분석만 돌린다. 결과는 0~100 점수와 권고(SAFE, CAUTION, DO_NOT_INSTALL)로 나온다. 의존성 취약점은 OSV.dev에 조회한다. 저장소는 https://github.com/NVIDIA/SkillSpector 이다.

- [ ] **Step 5: `AGENTS.md`와 `CLAUDE.md`를 쓴다**

`CLAUDE.md`는 한 줄 `@AGENTS.md`다. `AGENTS.md`는 한국어로 40줄 안팎이고 다음을 담는다.

- 이 저장소가 하는 일 두 문장.
- 주간 작업: 분류는 `skills/radar-triage/SKILL.md`, 카드는 `skills/radar-card/SKILL.md`를 읽고 따른다. 먼저 `CONTEXT.md`를 읽는다.
- 명령: `pip install -e ".[dev]"`, `python -m pytest -q`, `ax-radar` 명령 다섯 개와 한 줄 설명.
- 규칙: `data/*.jsonl`은 명령으로만 바꾼다. `RADAR.md`와 `issues/*/README.md`는 생성물이므로 `radar.yaml`과 카드를 고친 뒤 다시 만든다. `radar.yaml`은 사람이 시킬 때만 고친다. 테스트는 네트워크를 쓰지 않는다. 비밀값과 내부 정보를 넣지 않는다. 사람이 읽는 글은 한국어, 식별자와 커밋 메시지는 영어.

- [ ] **Step 6: `README.md`를 쓴다**

한국어로 쓴다. 차례와 담을 내용은 다음과 같다. 문장은 구현자가 쓴다.

1. 제목 `AX 레이더`와 두세 문장 소개: 공개 소스의 AI 도구와 사례를 매일 모으고, 에이전트가 분류하고, 사람이 판정해 주간 카드와 판정표로 남긴다.
2. 흐름: mermaid `flowchart LR` 하나. 마디는 수집(매일, 코드) → 분류(주 1회, 에이전트) → 후보 → 카드(에이전트 초안, 사람 편집) → 판정(사람) → 판정표.
3. 빠른 시작: Python 3.11 이상, `pip install -e ".[dev]"`, `ax-radar collect`, 에이전트에게 "skills/radar-triage/SKILL.md를 따라 이번 주 항목을 분류해 줘"라고 시키기, `ax-radar issue`, 카드 쓰기, `radar.yaml` 고치고 `ax-radar render`.
4. 명령 표: `ax-radar collect`, `ax-radar inbox`, `ax-radar triage-apply`, `ax-radar issue`, `ax-radar render`와 하는 일, 주요 옵션(`--root`, `--limit`, `--out`, `--week`, `--top`).
5. 주간 운영 표: 매일 수집(자동), 주 1회 분류와 후보(에이전트), 카드 3~5건(에이전트 초안과 사람 편집), 판정과 판정표(사람), 월 1회 시연(사람). 판정표의 현재 상태는 `RADAR.md`를 가리킨다.
6. 파일 구조: 설계 문서의 구조 그림을 옮긴다.
7. 설정: `sources.yaml`(type 셋, `filter`, `keywords`, `max_age_days`), `radar.yaml`(필드와 값 목록), `CONTEXT.md`, 값 목록을 바꾸려면 `ax_radar/vocab.py`.
8. 자동 수집: `.github/workflows/collect.yml`이 매일 21:17 UTC(06:17 KST)에 돌고 `data/`를 커밋한다. Actions 탭에서 수동 실행도 된다. 실패한 소스는 `data/runs.jsonl`의 `failed`에 남는다. 처음 며칠은 이 기록을 보고 죽은 소스를 정리한다.
9. 소스 확인 상태: 2026-12-11에 공식 블로그 피드 15개의 접속과 형식, GitHub 검색 4개의 결과를 확인했다. arXiv 질의와 GitHub 릴리스 6개는 만든 환경에서 접속을 확인하지 못했고 첫 수집으로 확인한다.
10. 스킬을 에이전트에 연결하기: 스킬은 `skills/`에 있고 `AGENTS.md`가 가리킨다. 쓰는 도구가 스킬 폴더를 자동으로 찾게 하려면 그 도구의 스킬 위치에 두 폴더를 복사한다(위치는 도구마다 다르므로 각 도구의 문서를 확인한다).
11. 주의: 공개 소스만 모은다. 원문은 300자 이내 발췌와 링크만 남긴다. 별 수는 부풀릴 수 있으므로 새 저장소는 검사와 판정을 거친 뒤에만 쓴다. 판정은 사람이 한다. `radar.yaml`의 12건은 0호 초안이다.
12. 하지 않는 것: 웹 화면, LLM API 직접 호출, 메신저 발송, 개인 단위 계측, 자동 설치.
13. 만든 방법: aidlc.sh 추천기에서 고른 Superpowers 워크플로(설계 → 계획 → 서브에이전트 구현 → 리뷰)로 만들었다. 설계는 `docs/superpowers/specs/2026-12-11-ax-radar-design.md`, 계획은 `docs/superpowers/plans/2026-12-11-ax-radar-mvp.md`.

- [ ] **Step 7: 테스트가 통과하는지 확인한다**

Run: `python -m pytest -q`
Expected: PASS (경고 없음)

- [ ] **Step 8: 커밋한다**

```bash
git add skills AGENTS.md CLAUDE.md README.md tests/test_repo_files.py
git commit -m "docs: add skills, agent guide and README"
```

---

## Self-Review 기록

1. 스펙 대응: 목표 1은 Task 1, 목표 5는 Task 2, 목표 2~4는 Task 3, 목표 6은 Task 4와 고정 입력, 목표 7과 8은 고정 입력(워크플로, 시드)과 이를 지키는 테스트(`test_seed_sources_file_loads`, `test_seed_radar_file_loads`, `test_workflows_parse_with_expected_triggers`).
2. 이름 일치: `Context`, `main(argv, *, now, fetch)`, `write_text`, `utc_stamp`, `md_cell`, `md_link`, `read_cards`는 만드는 Task와 쓰는 Task에서 같은 이름과 시그니처다.
3. 검토 중점 다섯 줄은 모두 테스트 이름이 붙어 있다.
4. 계획에 구현 본문은 `cli.main`의 틀 하나뿐이다. 뒤 Task가 같은 틀에 명령을 더하기 때문에 고정했다.
5. 계획에 없는 것: 푸시, 첫 실제 수집, 릴리스. 진행자가 마지막에 한다.
