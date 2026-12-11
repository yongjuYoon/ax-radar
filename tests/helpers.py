"""Shared values for tests. No network, no real clock."""
import ast
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = Path(__file__).resolve().parent / "fixtures"
KST = timezone(timedelta(hours=9))
# 2026-12-11 09:00 KST == 2026-12-11T00:00:00Z, ISO week 2026-W50
NOW = datetime(2026, 12, 11, 9, 0, tzinfo=KST)


def fixture(name: str) -> bytes:
    return (FIXTURES / name).read_bytes()


def fake_fetch(routes: dict):
    """Return a fetch(url, headers) that serves `routes` by URL prefix.

    A value that is an Exception instance is raised instead of returned.
    Every call is recorded in `fetch.calls` as (url, headers).
    """
    calls = []

    def fetch(url, headers):
        calls.append((url, dict(headers)))
        for prefix, payload in routes.items():
            if url.startswith(prefix):
                if isinstance(payload, Exception):
                    raise payload
                return payload
        raise AssertionError(f"unexpected URL: {url}")

    fetch.calls = calls
    return fetch


def python_files(directory: Path) -> list[Path]:
    return sorted(Path(directory).rglob("*.py"))


def imports_of(path: Path) -> set[str]:
    """Module names a file imports. `from a.b import c` yields `a.b`; relative imports start with a dot."""
    names: set[str] = set()
    for node in ast.walk(ast.parse(Path(path).read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            names.add("." * node.level + (node.module or ""))
    return names
