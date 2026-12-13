"""Command line entry point. Each subcommand is a `(args, ctx) -> int` handler set via `set_defaults(run=...)`."""
import argparse
import json
import os
import re
import sys
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import date, datetime
from pathlib import Path

import yaml

from ax_radar import admin
from ax_radar.collect import collect, fetch_url, load_sources
from ax_radar.egress import check_egress
from ax_radar.issue import iso_week, read_cards, render_digest, render_issue, week_candidates, week_range
from ax_radar.render import check_entries, human_verdicts, load_radar, render_radar
from ax_radar.rubric import CRITERIA_IDS
from ax_radar.serve import make_server
from ax_radar.site import load_issues, render_site
from ax_radar.store import append_jsonl, read_jsonl, utc_stamp, write_text
from ax_radar.triage import inbox, validate_triage


RADAR_HEADER = """\
# AX 레이더 판정 목록
#
# `ax-radar judge`가 쓰는 파일이다. 고친 뒤 `ax-radar render`로 RADAR.md를 다시 만든다.
# criteria: 여섯 질문의 답(예 | 아니오 | 모름). 질문과 규칙은 ax_radar/rubric.py에 있다.
# verdict:  criteria에서 계산된 값(채택 | 시범 | 연구 | 참고 | 보류).
# judged_by: AI | 사람. 사람이 판정을 바꾸면 사람으로 적는다. 그 항목은 judge가 덮어쓰지 않는다.
# tags:    기구 | 공정 | 설비 | 로봇 | SW | 스태프 | 마케팅 | 공통
# checked: 내용을 마지막으로 확인한 날. 180일이 지나면 "확인한 지 오래됨"이 붙는다.
# week:    소개한 카드의 주차(예: 2026-W50). 없으면 초기 목록이다.
"""


class KoreanHelpFormatter(argparse.HelpFormatter):
    def add_usage(self, usage, actions, groups, prefix=None):
        super().add_usage(usage, actions, groups, "사용법: " if prefix is None else prefix)


ERROR_TEXT = (
    (re.compile(r"invalid choice: (.*?) \(choose from (.*)\)"), r"잘못된 선택: \1 (고를 수 있는 것: \2)"),
    (re.compile(r"invalid int value: (.*)"), r"정수 값이 잘못됨: \1"),
    (re.compile(r"invalid (\w+) value: (.*)"), r"\1 값이 잘못됨: \2"),
    (re.compile(r"ignored explicit argument (.*)"), r"받지 않는 값: \1"),
    (re.compile(r"expected at least one argument"), "값이 하나 이상 필요함"),
    (re.compile(r"the following arguments are required: (.*)"), r"다음 인자가 필요함: \1"),
    (re.compile(r"unrecognized arguments: (.*)"), r"알 수 없는 인자: \1"),
    (re.compile(r"expected one argument"), "값이 하나 필요함"),
    (re.compile(r"ambiguous option: (.*?) could match (.*)"), r"옵션이 모호함: \1 (후보: \2)"),
    (re.compile(r"argument (.*?): not allowed with argument (.*)"), r"인자 \1은(는) \2와 함께 쓸 수 없음"),
    (re.compile(r"^argument "), "인자 "),
)


def korean_error(message: str) -> str:
    for pattern, replacement in ERROR_TEXT:
        message = pattern.sub(replacement, message)
    return message


class KoreanParser(argparse.ArgumentParser):
    """ArgumentParser whose help screens and error messages are Korean."""

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("formatter_class", KoreanHelpFormatter)
        kwargs["add_help"] = False
        super().__init__(*args, **kwargs)
        self._positionals.title = "인자"
        self._optionals.title = "옵션"
        self.add_argument("-h", "--help", action="help", default=argparse.SUPPRESS, help="도움말을 보이고 끝낸다")

    def error(self, message):
        self.print_usage(sys.stderr)
        self.exit(2, f"{self.prog}: 오류: {korean_error(message)}\n")


@dataclass
class Context:
    root: Path
    now: datetime
    fetch: Callable[[str, dict[str, str]], bytes]
    clock: Callable[[], datetime] | None = None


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


def render_radar_file(ctx: Context) -> int:
    entries = load_radar(ctx.root / "radar.yaml")
    write_text(ctx.root / "RADAR.md", render_radar(entries, ctx.now.date()))
    return len(entries)


def _render(args, ctx: Context) -> int:
    print(f"판정 목록 생성: RADAR.md ({render_radar_file(ctx)}건)")
    return 0


def _inbox(args, ctx: Context) -> int:
    items = read_jsonl(ctx.root / "data" / "items.jsonl")
    triaged_ids = {record["id"] for record in read_jsonl(ctx.root / "data" / "triage.jsonl")}
    pending = inbox(items, triaged_ids, args.limit)
    body = json.dumps(pending, ensure_ascii=False, indent=2)
    if args.out:
        write_text(Path(args.out), body + "\n")
        print(f"받은 항목 {len(pending)}건: {args.out}")
    else:
        print(body)
    return 0


def _triage_apply(args, ctx: Context) -> int:
    try:
        records = json.loads(Path(args.file).read_text(encoding="utf-8-sig"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise ValueError(f"JSON을 읽을 수 없음: {args.file}") from None
    triage_path = ctx.root / "data" / "triage.jsonl"
    known_ids = {item["id"] for item in read_jsonl(ctx.root / "data" / "items.jsonl")}
    triaged_ids = {record["id"] for record in read_jsonl(triage_path)}
    problems = validate_triage(records, known_ids, triaged_ids)
    if problems:
        raise ValueError("\n".join(problems))
    triaged_at = ctx.now.date().isoformat()
    append_jsonl(triage_path, [{**record, "triaged_at": triaged_at} for record in records])
    append_jsonl(ctx.root / "data" / "runs.jsonl", [{
        "ts": utc_stamp(ctx.now), "cmd": "triage-apply", "applied": len(records)}])
    print(f"분류 저장: {len(records)}건")
    return 0


def _shown_cards(ctx: Context, cards: list[dict]) -> list[dict]:
    """Cards as shown to readers: a person's verdict in radar.yaml replaces the computed one."""
    radar_path = ctx.root / "radar.yaml"
    people = human_verdicts(load_radar(radar_path)) if radar_path.exists() else {}
    return [{**card, "verdict": people[card["title"].casefold()]["verdict"], "by_human": True}
            if card["title"].casefold() in people else card for card in cards]


def issue_week(ctx: Context, week: str, top: int = 10) -> tuple[int, int]:
    candidates = week_candidates(read_jsonl(ctx.root / "data" / "items.jsonl"),
                                 read_jsonl(ctx.root / "data" / "triage.jsonl"), week, top)
    cards = _shown_cards(ctx, read_cards(ctx.root / "issues" / week / "cards"))
    write_text(ctx.root / "issues" / week / "README.md", render_issue(week, candidates, cards))
    return len(candidates), len(cards)


def _issue(args, ctx: Context) -> int:
    week = args.week or iso_week(ctx.now.date())
    candidates, cards = issue_week(ctx, week, args.top)
    print(f"주간 브리핑 생성: issues/{week}/README.md (후보 {candidates}건, 카드 {cards}건)")
    return 0


def _digest(args, ctx: Context) -> int:
    week = args.week or iso_week(ctx.now.date())
    week_range(week)
    shown = _shown_cards(ctx, read_cards(ctx.root / "issues" / week / "cards"))
    print(render_digest(week, shown, args.url))
    return 0


def _checked_value(text: str) -> object:
    try:
        return date.fromisoformat(text)
    except ValueError:
        return text  # check_entries reports it


def _entry_from_card(card: dict, week: str | None) -> dict:
    entry = {"name": card["title"], "url": card["url"], "what": card["one_liner"], "tags": card["tags"]}
    if card["install"]:
        entry["install"] = card["install"]
    entry |= {"criteria": {key: card["criteria"][key] for key in CRITERIA_IDS}, "verdict": card["verdict"],
              "reason": card["reason"], "judged_by": "AI", "checked": _checked_value(card["checked"])}
    if week is not None:
        entry["week"] = week
    return entry


def judge_week(ctx: Context, week: str) -> tuple[list[str], int, int]:
    """Judge one week's cards into radar.yaml; return (report lines, applied, kept)."""
    week_range(week)
    cards = read_cards(ctx.root / "issues" / week / "cards")
    if not cards:
        raise ValueError(f"카드가 없음: issues/{week}/cards")
    radar_path = ctx.root / "radar.yaml"
    data = yaml.safe_load(radar_path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError("radar.yaml: 최상위는 목록이어야 함")
    broken = check_entries(data)[1]
    if broken:
        raise ValueError("radar.yaml을 먼저 고친다\n" + "\n".join(broken))
    data = [dict(raw) if isinstance(raw, dict) else raw for raw in data]
    position = {str(raw.get("name", "")).strip().casefold(): index
                for index, raw in enumerate(data) if isinstance(raw, dict)}
    lines: list[str] = []
    problems: list[str] = []
    applied = kept = 0
    first_card: dict[str, dict] = {}
    for card in cards:
        earlier = first_card.setdefault(card["title"].casefold(), card)
        if earlier is not card:
            problems.append(f"카드 제목이 겹침: {earlier['title']} ({earlier['file']}, {card['file']})")
            continue
        index = position.get(card["title"].casefold())
        previous = data[index] if index is not None else None
        if previous is not None and previous.get("judged_by") == "사람":
            lines.append(f"사람 판정 유지: {previous['name']}")
            kept += 1
            continue
        entry = _entry_from_card(card, (previous or {}).get("week") or week)  # the first card that introduced it
        if previous is None:
            position[card["title"].casefold()] = len(data)
            data.append(entry)
        else:
            entry["name"] = previous["name"]
            data[index] = entry
        lines.append(f"판정: {card['title']}: {card['verdict']} (규칙 {card['rule']}: {card['rule_text']})")
        if previous is not None and previous.get("verdict") != card["verdict"]:
            lines.append(f"  바뀜: {previous.get('verdict')} → {card['verdict']}")
        if previous is not None and previous.get("url") != card["url"]:
            lines.append(f"  바뀜: 주소 {previous.get('url')} → {card['url']}")
        applied += 1
    problems += check_entries(data)[1]
    if problems:
        raise ValueError("\n".join(problems))
    body = yaml.safe_dump(data, allow_unicode=True, sort_keys=False, width=1000)
    write_text(radar_path, RADAR_HEADER + "\n" + body)
    append_jsonl(ctx.root / "data" / "runs.jsonl", [{
        "ts": utc_stamp(ctx.now), "cmd": "judge", "week": week, "applied": applied, "kept": kept}])
    return lines, applied, kept


def _judge(args, ctx: Context) -> int:
    lines, applied, kept = judge_week(ctx, args.week or iso_week(ctx.now.date()))
    for line in lines:
        print(line)
    print(f"판정 저장: radar.yaml (반영 {applied}건, 사람 판정 유지 {kept}건)")
    return 0


def build_site(ctx: Context) -> tuple[str, int, int]:
    entries = load_radar(ctx.root / "radar.yaml")
    issues = load_issues(ctx.root, read_jsonl(ctx.root / "data" / "items.jsonl"),
                         read_jsonl(ctx.root / "data" / "triage.jsonl"))
    return render_site(entries, issues, ctx.now.date()), len(entries), len(issues)


def _site(args, ctx: Context) -> int:
    page, verdicts, issues = build_site(ctx)
    write_text(ctx.root / "site" / "index.html", page)
    print(f"화면 생성: site/index.html (판정 {verdicts}건, 주간 브리핑 {issues}개)")
    return 0


def _serve(args, ctx: Context) -> int:
    clock = ctx.clock or (lambda: ctx.now)
    try:
        server = make_server(args.host, args.port, lambda: build_site(replace(ctx, now=clock()))[0])
    except OSError as error:
        lines = str(error).strip().splitlines()
        reason = lines[0] if lines else type(error).__name__
        raise ValueError(f"서버를 열 수 없음: {args.host}:{args.port} ({reason})") from None
    print(f"화면 제공: http://{args.host}:{server.server_address[1]}/ (멈추려면 Ctrl+C)", flush=True)
    if args.host not in ("127.0.0.1", "localhost"):
        print("이 컴퓨터에 닿을 수 있는 누구나 화면을 볼 수 있다", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


def _admin(args, ctx: Context) -> int:
    return admin.run_admin(ctx, args.port, args.agent)


def _check_all(args, ctx: Context) -> int:
    summary = admin.run_check_all(ctx.root, args.jobs, ctx.now, lambda line: print(line, flush=True), only=args.only)
    return 1 if summary["total"]["failed"] else 0


def _find_git(start):
    for folder in (start, *start.parents):
        candidate = folder / ".git"
        if candidate.exists():
            return candidate
    return None


def _egress_check(args, ctx: Context) -> int:
    git_path = _find_git(ctx.root.resolve())
    config = None
    if git_path is not None and git_path.is_dir():
        try:
            config = (git_path / "config").read_text(encoding="utf-8-sig")
        except (OSError, UnicodeDecodeError):
            config = None
    lines = check_egress(dict(os.environ), config, git_path is not None)
    for _, line in lines:
        print(line)
    print("확인하지 않은 것: 전역 git 설정, 자격 증명 도우미, 목록에 없는 호스트, 운영자 화면이 실행하는 에이전트 (docs/egress.md)")
    opened = sum(1 for is_open, _ in lines if is_open)
    print(f"외부 전송 경로: 열림 {opened}개" if opened else "외부 전송 경로: 모두 막힘")
    return 1 if opened else 0


def main(argv=None, *, now=None, fetch=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure:
            reconfigure(encoding="utf-8")
    parser = KoreanParser(prog="ax-radar", description="공개 소스의 AI 도구와 사례를 모아 주간 카드와 판정 목록으로 만든다.")
    parser.add_argument("--root", type=Path, default=Path("."), help="저장소 루트 (기본: 현재 폴더)")
    commands = parser.add_subparsers(dest="command", required=True, title="명령", metavar="<명령>")
    commands.add_parser("collect", help="소스에서 새 항목을 모은다").set_defaults(run=_collect)
    commands.add_parser("render", help="radar.yaml로 RADAR.md를 만든다").set_defaults(run=_render)
    inbox_parser = commands.add_parser("inbox", help="분류하지 않은 항목을 JSON으로 낸다")
    inbox_parser.add_argument("--limit", type=int, default=50, help="최대 건수 (기본: 50)")
    inbox_parser.add_argument("--out", help="JSON을 쓸 파일 (기본: 화면에 출력)")
    inbox_parser.set_defaults(run=_inbox)
    apply_parser = commands.add_parser("triage-apply", help="분류 JSON을 검증하고 저장한다")
    apply_parser.add_argument("file", help="분류 JSON 파일")
    apply_parser.set_defaults(run=_triage_apply)
    issue_parser = commands.add_parser("issue", help="주간 브리핑 README를 만든다")
    issue_parser.add_argument("--week", help="YYYY-Www (기본: 이번 주)")
    issue_parser.add_argument("--top", type=int, default=10, help="후보 최대 건수 (기본: 10)")
    issue_parser.set_defaults(run=_issue)
    judge_parser = commands.add_parser("judge", help="그 주의 카드를 판정해 radar.yaml에 반영한다")
    judge_parser.add_argument("--week", help="YYYY-Www (기본: 이번 주)")
    judge_parser.set_defaults(run=_judge)
    digest_parser = commands.add_parser("digest", help="그 주의 소개 카드를 붙여 넣을 글로 화면에 낸다")
    digest_parser.add_argument("--week", help="YYYY-Www (기본: 이번 주)")
    digest_parser.add_argument("--url", default="", help="화면 주소 (있으면 마지막 줄에 적는다)")
    digest_parser.set_defaults(run=_digest)
    site_parser = commands.add_parser("site", help="읽는 화면을 site/index.html로 만든다")
    site_parser.set_defaults(run=_site)
    serve_parser = commands.add_parser("serve", help="읽는 화면을 브라우저로 볼 수 있게 제공한다")
    serve_parser.add_argument("--host", default="127.0.0.1", help="묶을 주소 (기본: 127.0.0.1)")
    serve_parser.add_argument("--port", type=int, default=8000, help="포트 (기본: 8000)")
    serve_parser.set_defaults(run=_serve)
    admin_parser = commands.add_parser("admin", help="운영자 화면을 연다(이 컴퓨터에서만)")
    admin_parser.add_argument("--port", type=int, default=8001, help="포트 (기본: 8001)")
    admin_parser.add_argument("--agent", default=None,
                              help='"에이전트로 확인"에 쓸 명령 (기본: 없음, 자동 확인은 rules/promote.yaml의 규칙으로 한다)')
    admin_parser.set_defaults(run=_admin)
    commands.add_parser("egress-check", help="밖으로 나가는 경로가 막혔는지 확인한다").set_defaults(run=_egress_check)
    check_parser = commands.add_parser("check-all", help="GitHub 저장소 카드 전부의 근거를 모으고 규칙으로 확인한다")
    check_parser.add_argument("--jobs", type=int, default=admin.default_jobs(),
                              help=f"동시에 근거를 모을 카드 수 (기본: CPU 수 - 1, 최대 {admin.MAX_JOBS}, 이 컴퓨터는 %(default)s)")
    check_parser.add_argument("--only", action="append", metavar="SLUG",
                              help="이 카드만 검사한다. <slug> 또는 <주차>/<slug>, 여러 번 줄 수 있다")
    check_parser.set_defaults(run=_check_all)
    args = parser.parse_args(argv)
    clock = (lambda: now) if now else (lambda: datetime.now().astimezone())
    ctx = Context(root=args.root, now=clock(), fetch=fetch or fetch_url, clock=clock)
    try:
        return args.run(args, ctx)
    except FileNotFoundError as error:
        print(f"오류: 파일을 찾을 수 없음: {error.filename}", file=sys.stderr)
    except PermissionError as error:
        print(f"오류: {error}", file=sys.stderr)
    except ValueError as error:
        for line in str(error).splitlines():
            print(f"오류: {line}", file=sys.stderr)
    except yaml.YAMLError as error:
        print(f"오류: YAML을 읽을 수 없음: {str(error).splitlines()[0]}", file=sys.stderr)
    return 1
