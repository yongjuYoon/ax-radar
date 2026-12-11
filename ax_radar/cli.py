"""Command line entry point. Each subcommand is a `(args, ctx) -> int` handler set via `set_defaults(run=...)`."""
import argparse
import sys
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from ax_radar.collect import collect, fetch_url, load_sources
from ax_radar.render import load_radar, render_radar
from ax_radar.store import append_jsonl, read_jsonl, utc_stamp, write_text


@dataclass
class Context:
    root: Path
    now: datetime
    fetch: Callable[[str, dict[str, str]], bytes]


def _collect(args, ctx: Context) -> int:
    config = load_sources(ctx.root / "sources.yaml")
    items_path = ctx.root / "data" / "items.jsonl"
    known_ids = {item["id"] for item in read_jsonl(items_path)}
    result = collect(config, known_ids, ctx.now, ctx.fetch)
    append_jsonl(items_path, result.items)
    append_jsonl(ctx.root / "data" / "runs.jsonl", [{
        "ts": utc_stamp(ctx.now), "cmd": "collect", "sources": len(config.sources),
        "failed": [name for name, _ in result.failed], "fetched": result.fetched, "new": len(result.items)}])
    for name, reason in result.failed:
        print(f"실패: {name}: {reason}", file=sys.stderr)
    print(f"수집: 소스 {len(config.sources)}개 중 실패 {len(result.failed)}개, "
          f"가져온 항목 {result.fetched}건, 새 항목 {len(result.items)}건")
    return 1 if len(result.failed) == len(config.sources) else 0


def _render(args, ctx: Context) -> int:
    entries = load_radar(ctx.root / "radar.yaml")
    write_text(ctx.root / "RADAR.md", render_radar(entries, ctx.now.date()))
    print(f"판정표 생성: RADAR.md ({len(entries)}건)")
    return 0


def main(argv=None, *, now=None, fetch=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure:
            reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(prog="ax-radar", description="공개 소스의 AI 도구와 사례를 모아 주간 카드와 판정표로 만든다.")
    parser.add_argument("--root", type=Path, default=Path("."), help="저장소 루트 (기본: 현재 폴더)")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("collect", help="소스에서 새 항목을 모은다").set_defaults(run=_collect)
    commands.add_parser("render", help="radar.yaml로 RADAR.md를 만든다").set_defaults(run=_render)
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
