"""Load sources.yaml, fetch each source and turn entries into new items."""
import gzip
import html
import io
import json
import os
import re
import urllib.request
from calendar import timegm
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlencode, urlsplit

import feedparser
import yaml

from ax_radar.store import item_id, normalize_url, utc_stamp

MAX_PER_SOURCE = 30
SUMMARY_MAX = 300
TITLE_MAX = 200
RELEASES_PER_PAGE = 10
SOURCE_TYPES = ("feed", "github_releases", "github_search")
NETWORK_ENV = "AX_RADAR_ALLOW_NETWORK"
NETWORK_OFF = "외부 접속이 꺼져 있음: 공개 자료를 읽으려면 AX_RADAR_ALLOW_NETWORK=1로 켠다"


def network_allowed() -> bool:
    return os.environ.get(NETWORK_ENV) == "1"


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


def clean_text(raw: str, limit: int = 300) -> str:
    text = html.unescape(re.sub(r"<[^>]*>", " ", raw))
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > limit:
        text = text[: limit - 1] + "…"
    return text


def matches_keywords(text: str, keywords: Iterable[str]) -> bool:
    return any(re.search(r"(?<![A-Za-z])" + re.escape(keyword), text, re.IGNORECASE) for keyword in keywords)


def _day(parsed) -> str | None:
    if not parsed:
        return None
    return datetime.fromtimestamp(timegm(parsed), timezone.utc).strftime("%Y-%m-%d")


def parse_feed(content: bytes) -> list[dict]:
    feed = feedparser.parse(io.BytesIO(content))
    if not feed.version:
        raise ValueError("피드 형식이 아님")
    entries = []
    for entry in feed.entries[:MAX_PER_SOURCE]:
        title, link = entry.get("title"), entry.get("link")
        if not title or not link:
            continue
        summary = entry.get("summary")
        if not summary and entry.get("content"):
            summary = entry["content"][0].get("value")
        entries.append({
            "title": clean_text(title, TITLE_MAX),
            "url": link,
            "published": _day(entry.get("published_parsed") or entry.get("updated_parsed")),
            "summary": clean_text(summary or "", SUMMARY_MAX),
        })
    return entries


def parse_github_search(content: bytes) -> list[dict]:
    data = json.loads(content)
    if not isinstance(data, dict) or not isinstance(data.get("items"), list):
        raise ValueError("검색 응답에 items가 없음")
    return [{
        "title": repo["full_name"],
        "url": repo["html_url"],
        "published": (repo.get("created_at") or "")[:10] or None,
        "summary": clean_text(f"{repo.get('description') or ''} (★{repo.get('stargazers_count')})"),
    } for repo in data["items"]]


def parse_github_releases(content: bytes, repo: str) -> list[dict]:
    data = json.loads(content)
    if not isinstance(data, list):
        raise ValueError("릴리스 응답이 목록이 아님")
    return [{
        "title": f"{repo} {release.get('name') or release['tag_name']}",
        "url": release["html_url"],
        "published": (release.get("published_at") or "")[:10] or None,
        "summary": clean_text(release.get("body") or ""),
    } for release in data if not (release.get("draft") or release.get("prerelease"))]


def github_search_url(query: str, cutoff: date) -> str:
    return "https://api.github.com/search/repositories?" + urlencode({
        "q": f"{query} created:>{cutoff.isoformat()}", "sort": "stars", "order": "desc", "per_page": MAX_PER_SOURCE})


class _SameHostRedirect(urllib.request.HTTPRedirectHandler):
    """Follow redirects but never send Authorization to a different host."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        new = super().redirect_request(req, fp, code, msg, headers, newurl)
        if new is not None and urlsplit(new.full_url).netloc != urlsplit(req.full_url).netloc:
            new.headers.pop("Authorization", None)
        return new


def _decode_body(body: bytes, content_encoding: str | None) -> bytes:
    """Some servers send gzip even when the request did not ask for it."""
    if (content_encoding or "").strip().lower() == "gzip":
        return gzip.decompress(body)
    return body


def fetch_url(url: str, headers: dict[str, str] | None = None, timeout: float = 20.0) -> bytes:
    if not network_allowed():
        raise PermissionError(NETWORK_OFF)
    request = urllib.request.Request(url, headers={"User-Agent": "ax-radar/0.1", **(headers or {})})
    with urllib.request.build_opener(_SameHostRedirect).open(request, timeout=timeout) as response:
        return _decode_body(response.read(), response.headers.get("Content-Encoding"))


def _source_problems(index: int, raw, seen: set[str]) -> list[str]:
    if not isinstance(raw, dict):
        return [f"{index}번 (이름 없음): 항목은 매핑이어야 함"]
    name = raw.get("name")
    label = f"{index}번 ({name if isinstance(name, str) and name.strip() else '이름 없음'})"
    problems = []
    if not isinstance(name, str) or not name.strip():
        problems.append(f"{label}: name: 비어 있음")
    elif name in seen:
        problems.append(f"{label}: name: 이름이 중복됨")
    else:
        seen.add(name)
    kind = raw.get("type")
    allowed = {"name", "type", "filter"}
    if kind not in SOURCE_TYPES:
        problems.append(f"{label}: type: {', '.join(SOURCE_TYPES)} 중 하나여야 함")
    elif kind == "feed":
        allowed.add("url")
        url = raw.get("url")
        if not isinstance(url, str) or not url.startswith(("http://", "https://")):
            problems.append(f"{label}: url: http:// 또는 https://로 시작해야 함")
    elif kind == "github_releases":
        allowed.add("repo")
        repo = raw.get("repo")
        if not isinstance(repo, str) or not re.match(r"^[\w.-]+/[\w.-]+$", repo):
            problems.append(f"{label}: repo: owner/name 형식이어야 함")
    else:
        allowed.add("query")
        query = raw.get("query")
        if not isinstance(query, str) or not query.strip():
            problems.append(f"{label}: query: 비어 있음")
    if "filter" in raw and not isinstance(raw["filter"], bool):
        problems.append(f"{label}: filter: true 또는 false여야 함")
    for key in raw:
        if key not in allowed:
            problems.append(f"{label}: 알 수 없는 키: {key}")
    return problems


def load_sources(path: Path) -> Config:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("sources.yaml: 최상위는 매핑이어야 함")
    problems = []
    max_age = data.get("max_age_days", 14)
    if isinstance(max_age, bool) or not isinstance(max_age, int) or max_age < 1:
        problems.append("max_age_days: 1 이상의 정수여야 함")
    keywords = data.get("keywords", [])
    if not isinstance(keywords, list) or not all(isinstance(k, str) and k.strip() for k in keywords):
        problems.append("keywords: 문자열 목록이어야 함")
    raw_sources = data.get("sources")
    if not isinstance(raw_sources, list) or not raw_sources:
        problems.append("sources: 하나 이상 있어야 함")
        raw_sources = []
    seen: set[str] = set()
    for index, raw in enumerate(raw_sources, start=1):
        problems.extend(_source_problems(index, raw, seen))
    if problems:
        raise ValueError("\n".join(problems))
    return Config(
        max_age_days=max_age,
        keywords=tuple(keywords),
        sources=tuple(Source(**raw) for raw in raw_sources),
    )


def _github_headers() -> dict[str, str]:
    headers = {"Accept": "application/vnd.github+json"}
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def _fetch_entries(source: Source, cutoff: date, fetch: Callable[[str, dict[str, str]], bytes]) -> list[dict]:
    if source.type == "feed":
        return parse_feed(fetch(source.url, {}))
    if source.type == "github_search":
        return parse_github_search(fetch(github_search_url(source.query, cutoff), _github_headers()))
    url = f"https://api.github.com/repos/{source.repo}/releases?per_page={RELEASES_PER_PAGE}"
    return parse_github_releases(fetch(url, _github_headers()), source.repo)


def collect(config: Config, known_ids: set[str], now: datetime,
            fetch: Callable[[str, dict[str, str]], bytes] = fetch_url) -> CollectResult:
    if fetch is fetch_url and not network_allowed():
        raise PermissionError(NETWORK_OFF)
    cutoff = now.date() - timedelta(days=config.max_age_days)
    seen = set(known_ids)
    result = CollectResult(items=[], fetched=0, failed=[])
    for source in config.sources:
        try:
            entries = _fetch_entries(source, cutoff, fetch)
        except Exception as error:
            result.failed.append((source.name, f"{type(error).__name__}: {error}"))
            continue
        for entry in entries:
            result.fetched += 1
            if entry["published"] and date.fromisoformat(entry["published"]) < cutoff:
                continue
            if source.filter and config.keywords and not matches_keywords(
                    entry["title"] + " " + entry["summary"], config.keywords):
                continue
            identifier = item_id(entry["url"])
            if identifier in seen:
                continue
            seen.add(identifier)
            result.items.append({
                "id": identifier,
                "source": source.name,
                "title": entry["title"],
                "url": normalize_url(entry["url"]),
                "published": entry["published"],
                "summary": entry["summary"],
                "collected_at": utc_stamp(now),
            })
    return result
