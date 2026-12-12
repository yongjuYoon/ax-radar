"""Operator page: shows what it takes to raise each verdict and runs the operator's own coding agent to check it.

Bound to 127.0.0.1 only and guarded by a random key. This module is the only one that starts a process.
"""
import html
import hashlib
import json
import os
import re
import secrets
import shlex
import shutil
import subprocess
import sys
import threading
import time
from collections.abc import Mapping
from datetime import date, datetime
from pathlib import Path
from urllib.parse import parse_qs, quote, urlsplit

from ax_radar.issue import read_cards
from ax_radar.render import load_radar
from ax_radar.rubric import CHECK_TODO, next_steps
from ax_radar.serve import make_app_server
from ax_radar.vocab import VERDICTS

ZONES = ("internal", "public")
ADMIN_CSP = "default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
HEADERS = (
    ("Content-Security-Policy", ADMIN_CSP),
    ("Referrer-Policy", "same-origin"),
    ("X-Content-Type-Options", "nosniff"),
    ("Cache-Control", "no-store"),
)
WEEK_NAME = re.compile(r"\d{4}-W\d{2}")
FILE_NAME = re.compile(r"[\w.-]+\.md")
JOB_ID = re.compile(r"\d{8}-\d{6}-[0-9a-f]{4}")
PROOF_HEADING = "## 써 본 결과"
TEXT = "text/plain; charset=utf-8"
HTML = "text/html; charset=utf-8"
COOKIE = "axradar_admin"
NO_AGENT = "에이전트 명령을 찾지 못함"


# ---- files: snapshot, restore, card edits ----

def _guarded(root: Path) -> dict[str, bytes]:
    """Contents of every file an agent run must not leave changed (except its one card)."""
    files = {p: p.relative_to(root).as_posix() for p in (root / "issues").rglob("*") if p.is_file()}
    for name in ("radar.yaml", "RADAR.md"):
        if (root / name).is_file():
            files[root / name] = name
    return {rel: path.read_bytes() for path, rel in files.items()}


def _restore(root: Path, saved: dict[str, bytes]) -> None:
    now = _guarded(root)
    for rel in now:
        if rel not in saved:
            (root / rel).unlink()
    for rel, data in saved.items():
        if now.get(rel) != data:
            (root / rel).parent.mkdir(parents=True, exist_ok=True)
            (root / rel).write_bytes(data)


def _context(root: Path, now: datetime | None):
    from ax_radar.cli import Context  # local import: cli imports this module
    return Context(root=root, now=now or datetime.now().astimezone(), fetch=None)


def _apply_week(root: Path, week: str, now: datetime | None) -> None:
    """judge, then render and issue for one week: the same code the commands run."""
    from ax_radar.cli import issue_week, judge_week, render_radar_file
    ctx = _context(root, now)
    judge_week(ctx, week)
    render_radar_file(ctx)
    issue_week(ctx, week)


def _card_ref(root: Path, card_path: Path) -> tuple[str, str]:
    """(week, file name) of a card path; it must be a card file under issues/<week>/cards."""
    try:
        relative = card_path.resolve().relative_to((root / "issues").resolve())
    except ValueError:
        raise ValueError("카드 경로가 issues 아래가 아님") from None
    parts = relative.parts
    if len(parts) != 3 or parts[1] != "cards" or not WEEK_NAME.fullmatch(parts[0]) or not FILE_NAME.fullmatch(parts[2]):
        raise ValueError("카드 경로가 issues/<주차>/cards/<이름>.md가 아님")
    return parts[0], parts[2]


def _read_card(card_path: Path) -> dict:
    card = next((card for card in read_cards(card_path.parent) if card["file"] == card_path.name), None)
    if card is None:
        raise ValueError("카드를 찾지 못함")
    return card


def _entry(root: Path, title: str) -> dict | None:
    path = root / "radar.yaml"
    if not path.is_file():
        return None
    return next((e for e in load_radar(path) if e["name"].casefold() == title.casefold()), None)


def _entry_verdict(root: Path, title: str) -> str | None:
    entry = _entry(root, title)
    return entry["verdict"] if entry else None


def record_proof(root: Path, card_path: Path, effective: bool, note: str, today: date) -> None:
    """Write the trial result into the card (proof answer and a result line). The caller re-judges the week."""
    note = " ".join(note.split())
    if not note:
        raise ValueError("시범 결과를 한 줄로 적어야 함")
    _card_ref(root, card_path)
    card = _read_card(card_path)
    if _entry_verdict(root, card["title"]) != "시범" or card["verdict"] != "시범":
        raise ValueError("시범 항목만 시범 결과를 적을 수 있음")
    original = card_path.read_bytes()
    lines = original.decode("utf-8").splitlines()
    end = lines.index("---", 1)
    answer = "예" if effective else "아니오"
    for index in range(1, end):
        if re.fullmatch(r"\s+proof:.*", lines[index]):
            lines[index] = re.sub(r"proof:.*", f"proof: {answer}", lines[index])
    entry = f"- {today.isoformat()}: {note}"
    if PROOF_HEADING in lines:
        at = lines.index(PROOF_HEADING) + 1
        while at < len(lines) and not lines[at].startswith("## "):
            at += 1
        while lines[at - 1].strip() == "":
            at -= 1
        lines.insert(at, entry)
    else:
        while lines and lines[-1].strip() == "":
            lines.pop()
        lines += ["", PROOF_HEADING, "", entry]
    card_path.write_bytes(("\n".join(lines) + "\n").encode("utf-8"))
    try:
        _read_card(card_path)
    except ValueError:
        card_path.write_bytes(original)
        raise


# ---- the agent job ----

def _zone(root: Path) -> str:
    try:
        done = subprocess.run(["git", "config", "--local", "axradar.zone"], cwd=root, capture_output=True,
                              text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return "internal"
    value = done.stdout.strip()
    return value if done.returncode == 0 and value in ZONES else "internal"


def _agent_prompt(card_rel: str, steps_rel: str, zone: str, steps: list[dict]) -> str:
    open_lines = [f"- 질문 {s['number']} {s['id']}: 지금 {s['current']}. 할 일: {s['todo']}" for s in steps]
    rules = ("웹을 열지 않는다. 조직이 승인한 모델만 쓴다. 공개 원격으로 푸시하지 않는다." if zone == "internal"
             else "공개 구역이다. 1차 출처를 웹에서 확인해도 된다.")
    return "\n".join([
        "skills/radar-promote/SKILL.md를 읽고 그 순서를 따른다.",
        f"카드: {card_rel}",
        f"단계 기록: {steps_rel}",
        f"구역: {zone}",
        rules,
        "그 카드의 criteria와 '판정과 근거' 절만 고친다. 다른 파일은 고치지 않는다.",
        "단계마다 결과를 [{\"step\": ..., \"result\": \"통과|실패|확인 못함\", \"note\": ...}] 꼴로 단계 기록 파일에 쓴다.",
        "남은 질문과 할 일:",
        *open_lines,
        "",
    ])


def _rel(root: Path, path: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.resolve().as_posix()


def _read_steps(path: Path) -> list[dict]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    if not isinstance(data, list):
        return []
    return [{key: str(item.get(key, "")) for key in ("step", "result", "note")} for item in data if isinstance(item, dict)]


def _fail(before: str, steps: list[dict], message: str, outside: list[str] | None = None) -> dict:
    return {"ok": False, "steps": steps, "before": before, "after": None, "message": message,
            "outside": outside or []}


def _git(root: Path, *args: str) -> bytes | None:
    try:
        done = subprocess.run(["git", *args], cwd=root, capture_output=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    return done.stdout if done.returncode == 0 else None


def _digest(path: Path) -> str | None:
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return None


def _tree_state(root: Path) -> dict | None:
    """git's view of the working tree (head, changed paths); None when this is not a git checkout."""
    head = _git(root, "rev-parse", "HEAD")
    status = _git(root, "status", "--porcelain=v1", "-z", "--untracked-files=all")
    if head is None or status is None:
        return None
    paths, tokens = [], status.decode("utf-8", errors="replace").split("\0")
    index = 0
    while index < len(tokens):
        token = tokens[index]
        index += 1
        if len(token) < 4:
            continue
        if token[0] in "RC" or token[1] in "RC":
            index += 1  # the original name of a rename follows
        if not token[3:].startswith("admin-runs/"):
            paths.append(token[3:])
    return {"head": head.strip(), "paths": sorted(paths), "hashes": {rel: _digest(root / rel) for rel in paths}}


def _changed_outside(root: Path, before: dict, after: dict) -> list[str]:
    """Paths git sees changed by the run: newly listed, or listed before with other content now."""
    changed = [rel for rel in after["paths"] if rel not in before["hashes"] or after["hashes"][rel] != before["hashes"][rel]]
    changed += [rel for rel in before["paths"] if rel not in after["paths"] and _digest(root / rel) != before["hashes"][rel]]
    return sorted(set(changed))


def _kill_tree(proc: subprocess.Popen) -> None:
    """End the agent and everything it started."""
    try:
        if sys.platform == "win32":
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True, timeout=30)
        else:
            os.killpg(proc.pid, 9)
    except (OSError, subprocess.SubprocessError):
        pass
    try:
        proc.kill()
        proc.wait(timeout=10)
    except (OSError, subprocess.SubprocessError):
        pass


def _run_agent(exe: str, args: list[str], prompt: str, root: Path, log_path: Path, timeout: int) -> int | None:
    """Run the agent in its own process group, output to a file; None on timeout. The whole tree is ended after."""
    group = ({"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if sys.platform == "win32"
             else {"start_new_session": True})
    with log_path.open("wb") as log:
        proc = subprocess.Popen([exe, *args], stdin=subprocess.PIPE, stdout=log, stderr=subprocess.STDOUT, cwd=root, **group)
        try:
            proc.communicate(prompt.encode("utf-8"), timeout=timeout)
            code = proc.returncode
        except subprocess.TimeoutExpired:
            code = None
        finally:
            _kill_tree(proc)
    return code


def run_promote(root: Path, card_path: Path, agent_argv: list[str], zone: str, run_dir: Path,
                timeout: int = 1200, now: datetime | None = None) -> dict:
    """Run the agent once on one card; keep the result only if nothing but that card changed and it still validates.

    issues/, radar.yaml and RADAR.md are restored on failure. Any other change, or a new commit, fails the job and is
    listed in `outside` for the operator to revert with git.
    """
    root = root.resolve()
    card_path = card_path.resolve()
    week, name = _card_ref(root, card_path)
    card = _read_card(card_path)
    before = _entry_verdict(root, card["title"]) or card["verdict"]
    found = shutil.which(agent_argv[0], path=os.environ.get("PATH", "")) if agent_argv else None
    exe = None
    if found is not None:
        # Popen runs a relative path from the repository folder, so judge that same path.
        resolved = (Path(found) if Path(found).is_absolute() else root / found).resolve()
        if not resolved.is_relative_to(root):  # an executable inside the repository is never the operator's agent
            exe = str(Path(root, found).absolute())  # run the path found; a venv's python is a symlink
    if exe is None:
        return _fail(before, [], NO_AGENT)
    run_dir.mkdir(parents=True, exist_ok=True)
    steps_path = run_dir / "steps.json"
    prompt = _agent_prompt(_rel(root, card_path), _rel(root, steps_path), zone, next_steps(card["criteria"])["steps"])
    saved = _guarded(root)
    tree = _tree_state(root)
    card_rel = card_path.relative_to(root).as_posix()
    outside: list[str] = []
    steps: list[dict] = []
    try:
        try:
            code = _run_agent(exe, agent_argv[1:], prompt, root, run_dir / "agent.log", timeout)
        except OSError:
            code = -1
        steps = _read_steps(steps_path)
        if tree is not None:
            after_tree = _tree_state(root)
            if after_tree is None:
                raise ValueError("작업 뒤에 git 상태를 읽지 못함")
            outside = [rel for rel in _changed_outside(root, tree, after_tree) if rel != card_rel]
            if after_tree["head"] != tree["head"]:
                raise ValueError("에이전트가 커밋을 만듦: git으로 되돌려야 함")
        current = _guarded(root)
        stray = sorted(rel for rel in saved.keys() | current.keys() if rel != card_rel and saved.get(rel) != current.get(rel))
        outside = sorted(set(outside) | set(stray))
        if outside:
            raise ValueError("카드 밖의 파일이 바뀜: " + ", ".join(outside))
        if code is None:
            raise ValueError(f"시간 제한({timeout}초)을 넘김")
        if code != 0:
            raise ValueError(f"에이전트가 오류로 끝남(종료 코드 {code})")
        if current.get(card_rel) == saved.get(card_rel):
            raise ValueError("카드를 고치지 않음")
        try:
            changed = _read_card(card_path)
        except (ValueError, StopIteration) as error:
            raise ValueError(f"카드가 검증을 통과하지 못함: {str(error).splitlines()[0] if str(error) else ''}") from None
        if changed["title"] != card["title"]:
            raise ValueError("카드 제목이 바뀜")
        if changed["criteria"].get("proof") != card["criteria"].get("proof") or any(
                old != "모름" and changed["criteria"].get(key) != old for key, old in card["criteria"].items()):
            raise ValueError("카드의 답 가운데 바꿀 수 없는 것이 바뀜")
        _apply_week(root, week, now)
    except Exception as error:
        _restore(root, saved)
        lines = str(error).splitlines()
        text = lines[0] if lines and isinstance(error, ValueError) else f"예상하지 못한 오류: {type(error).__name__}"
        left = [rel for rel in outside if not rel.startswith("issues/") and rel not in ("radar.yaml", "RADAR.md")]
        return _fail(before, steps, text, left)
    after = _entry_verdict(root, card["title"]) or changed["verdict"]
    message = "판정이 올랐다" if after != before else "카드는 고쳐졌지만 판정은 그대로다"
    return {"ok": True, "steps": steps, "before": before, "after": after, "message": message, "outside": []}


class Jobs:
    """One job at a time; each runs in its own thread."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.items: list[dict] = []

    def running(self) -> dict | None:
        return next((job for job in self.items if job["status"] == "running"), None)

    def get(self, job_id: str) -> dict | None:
        return next((job for job in self.items if job["id"] == job_id), None)

    def start(self, prepare, work) -> tuple[dict | None, str]:
        """Start `work` unless a job runs. `prepare()` runs under the lock and returns the title or raises ValueError."""
        with self.lock:
            if self.running() is not None:
                return None, "busy"
            try:
                title = prepare()
            except ValueError as error:
                return None, str(error).splitlines()[0] if str(error) else "잘못된 요청"
            job = {"id": f"{time.strftime('%Y%m%d-%H%M%S')}-{secrets.token_hex(2)}", "title": title,
                   "status": "running", "result": None}
            self.items.append(job)

        def target() -> None:
            try:
                result = work(job["id"])
            except Exception as error:
                lines = str(error).strip().splitlines()
                result = _fail("", [], lines[0] if lines else type(error).__name__)
            job["result"] = result
            job["status"] = "done"

        threading.Thread(target=target, daemon=True).start()
        return job, ""


# ---- pages ----

def _e(value: object) -> str:
    return html.escape(str(value), quote=True)


STYLE = """
body{font:15px/1.6 system-ui,"Malgun Gothic",sans-serif;margin:0 auto;max-width:860px;padding:24px 16px;background:#0f1722;color:#dfe7f1}
h1{font-size:22px}h2{font-size:17px;margin-top:32px;border-bottom:1px solid #31465e;padding-bottom:4px}
h3{font-size:15px;margin:0 0 4px}a{color:#7cc4ff}
.entry{border:1px solid #31465e;border-left:3px solid #7cc4ff;padding:10px 14px;margin:12px 0;border-radius:4px}
.badge{display:inline-block;padding:0 8px;border:1px solid #7cc4ff;border-radius:3px;font-weight:700}
.muted{color:#9fb0c4}ul{margin:6px 0;padding-left:20px}
button{font:inherit;padding:4px 12px;margin-right:6px;background:#1c2b3d;color:#dfe7f1;border:1px solid #7cc4ff;border-radius:3px;cursor:pointer}
input[type=text]{font:inherit;width:70%;padding:4px;background:#0a111a;color:#dfe7f1;border:1px solid #31465e}
table{border-collapse:collapse}td,th{border:1px solid #31465e;padding:4px 8px;text-align:left}
.fail{color:#ff9d8a}.ok{color:#8fe0a8}
"""


def _page(title: str, body: list[str], refresh: bool = False) -> str:
    meta = '<meta http-equiv="refresh" content="5">' if refresh else ""
    return ("<!DOCTYPE html>\n<html lang=\"ko\"><head><meta charset=\"utf-8\">" + meta
            + '<meta name="viewport" content="width=device-width, initial-scale=1">'
            + f"<title>{_e(title)}</title><style>{STYLE}</style></head><body>\n" + "\n".join(body) + "\n</body></html>\n")


def _badge(verdict: str) -> str:
    return f'<span class="badge">{_e(verdict)}</span>'


def _hidden(key: str, card: dict) -> str:
    return "".join(f'<input type="hidden" name="{name}" value="{_e(value)}">'
                   for name, value in (("k", key), ("week", card["week"]), ("file", card["file"])))


def _entry_html(entry: dict, card: dict | None, key: str, busy: bool) -> list[str]:
    out = [f'<article class="entry"><h3>{_e(entry["name"])}</h3>']
    human = entry["judged_by"] == "사람" or not entry["criteria"]
    if human:
        out.append(f'<p>지금 {_badge(entry["verdict"])} <span class="muted">사람이 정한 판정이라 자동 확인하지 않는다</span></p>')
        return out + ["</article>"]
    plan = next_steps(entry["criteria"])
    if plan["blocked"]:
        out.append(f'<p>지금 {_badge(plan["now"])} 올릴 수 없다: {_e(plan["blocked"])}</p>')
    elif plan["next"]:
        out.append(f'<p>지금 {_badge(plan["now"])} 다음 {_badge(plan["next"])}</p>')
    else:
        out.append(f'<p>지금 {_badge(plan["now"])} <span class="muted">더 올릴 단계가 없다</span></p>')
    if plan["steps"]:
        out.append("<ul>")
        for step in plan["steps"]:
            out.append(f'<li>질문 {step["number"]} {_e(step["question"])}: 지금 {_e(step["current"])}, '
                       f'{_e(step["needed"])}로. {_e(step["todo"])}</li>')
        out.append("</ul>")
    if card is None:
        out.append('<p class="muted">이 항목의 카드를 찾지 못했다</p>')
    elif busy:
        out.append('<p class="muted">다른 작업이 도는 동안은 누를 수 없다</p>')
    elif plan["now"] == "연구":
        out.append(f'<form method="post" action="/promote">{_hidden(key, card)}'
                   '<button type="submit">자동 확인</button></form>')
    elif plan["now"] == "시범":
        out.append(f'<form method="post" action="/proof">{_hidden(key, card)}'
                   f'<p><label>{_e(CHECK_TODO["proof"])}<br><input type="text" name="note" maxlength="300" required></label></p>'
                   '<button type="submit" name="result" value="효과 있음">효과 있음</button>'
                   '<button type="submit" name="result" value="효과 없음">효과 없음</button></form>')
    out.append("</article>")
    return out


def render_admin(entries: list[dict], cards: list[dict], key: str, jobs: list[dict]) -> str:
    """The first page: entries grouped by verdict with what it takes to raise each one."""
    by_title = {(c["week"], c["title"].casefold()): c for c in cards}
    running = next((j for j in jobs if j["status"] == "running"), None)
    body = ["<h1>AX 레이더 운영자 화면</h1>",
            '<p class="muted">이 컴퓨터에서만 열린다. 자동 확인은 운영자가 고른 에이전트를 한 번 실행한다.</p>']
    if running:
        body.append(f'<p>작업 중: <a href="/job/{_e(running["id"])}?k={quote(key)}">{_e(running["title"])}</a></p>')
    for job in reversed([j for j in jobs if j["status"] == "done"][-3:]):
        body.append(f'<p class="muted">지난 작업: <a href="/job/{_e(job["id"])}?k={quote(key)}">{_e(job["title"])}</a></p>')
    for verdict in VERDICTS:
        group = [e for e in entries if e["verdict"] == verdict]
        body.append(f"<h2>{_e(verdict)} ({len(group)})</h2>")
        if not group:
            body.append('<p class="muted">없다</p>')
        for entry in group:
            card = by_title.get((entry["week"], entry["name"].casefold()))
            body += _entry_html(entry, card, key, running is not None)
    return _page("AX 레이더 운영자 화면", body)


def render_job(job: dict, key: str) -> str:
    result = job["result"]
    running = job["status"] == "running"
    body = [f"<h1>{_e(job['title'])}</h1>", f'<p><a href="/?k={quote(key)}">처음 화면으로</a></p>']
    if running or result is None:
        body.append("<p>작업 중이다. 5초마다 새로 고친다. 20분까지 걸릴 수 있다.</p>")
        return _page("작업 중", body, refresh=True)
    body.append("<p>작업 끝</p>")
    body.append(f'<p class="{"ok" if result["ok"] else "fail"}">{"성공" if result["ok"] else "실패"}: {_e(result["message"])}</p>')
    after = result["after"] or "바뀌지 않음"
    body.append(f"<p>판정: {_e(result['before'])} → {_e(after)}</p>")
    if result.get("outside"):
        body.append('<p class="fail">카드 밖에서 바뀐 파일이다. 되돌리지 않았으니 git으로 확인하고 되돌린다:</p><ul>')
        body += [f"<li>{_e(rel)}</li>" for rel in result["outside"]]
        body.append("</ul>")
    if result["steps"]:
        body.append("<table><tr><th>단계</th><th>결과</th><th>메모</th></tr>")
        body += [f'<tr><td>{_e(s["step"])}</td><td>{_e(s["result"])}</td><td>{_e(s["note"])}</td></tr>'
                 for s in result["steps"]]
        body.append("</table>")
    else:
        body.append('<p class="muted">단계 기록이 없다</p>')
    return _page("작업 결과", body)


# ---- the server ----

def _all_cards(root: Path) -> list[dict]:
    cards = []
    issues = root / "issues"
    for week_dir in sorted(issues.iterdir()) if issues.is_dir() else []:
        if WEEK_NAME.fullmatch(week_dir.name):
            try:
                cards += [{**card, "week": week_dir.name} for card in read_cards(week_dir / "cards")]
            except (ValueError, OSError):
                continue  # a card being written by a running job must not break the page
    return cards


def make_admin_server(root: Path, key: str, agent_argv: list[str], zone: str, now: datetime | None = None,
                      port: int = 0):
    """Bind 127.0.0.1 only; the caller runs `serve_forever`."""
    jobs = Jobs()

    def authorized(given: str) -> bool:
        return secrets.compare_digest(given.encode("utf-8"), key.encode("utf-8"))

    def card_from(form: Mapping[str, list[str]]) -> tuple[Path | None, str]:
        week, name = (form.get(field, [""])[0] for field in ("week", "file"))
        if not WEEK_NAME.fullmatch(week) or not FILE_NAME.fullmatch(name):
            return None, "카드를 가리키는 값이 잘못됨"
        path = root / "issues" / week / "cards" / name
        return (path, "") if path.is_file() else (None, "카드를 찾지 못함")

    def promote(form) -> tuple[int, str, str, tuple]:
        path, problem = card_from(form)
        if path is None:
            return 400, TEXT, problem + "\n", ()

        def prepare() -> str:
            card = _read_card(path)
            entry = _entry(root, card["title"])
            if entry is None or entry["verdict"] != "연구" or entry["judged_by"] != "AI":
                raise ValueError("AI가 판정한 연구 항목만 자동 확인할 수 있음")
            return card["title"]

        def work(job_id: str) -> dict:
            return run_promote(root, path, agent_argv, zone, root / "admin-runs" / job_id, now=now)

        job, problem = jobs.start(prepare, work)
        if job is None:
            return (409, TEXT, "다른 작업이 돌고 있음\n", ()) if problem == "busy" else (400, TEXT, problem + "\n", ())
        return 303, TEXT, "", (("Location", f"/job/{job['id']}?k={quote(key)}"),)

    def proof(form) -> tuple[int, str, str, tuple]:
        path, problem = card_from(form)
        if path is None:
            return 400, TEXT, problem + "\n", ()
        result = form.get("result", [""])[0]
        if result not in ("효과 있음", "효과 없음"):
            return 400, TEXT, "결과를 고르지 않음\n", ()
        with jobs.lock:
            if jobs.running() is not None:
                return 409, TEXT, "다른 작업이 돌고 있음\n", ()
            saved = _guarded(root)
            try:
                entry = _entry(root, _read_card(path)["title"])
                if entry is None or entry["verdict"] != "시범" or entry["judged_by"] != "AI":
                    raise ValueError("AI가 판정한 시범 항목만 결과를 적을 수 있음")
                record_proof(root, path, result == "효과 있음", form.get("note", [""])[0],
                             (now or datetime.now().astimezone()).date())
                _apply_week(root, path.parent.parent.name, now)
            except Exception as error:
                _restore(root, saved)
                lines = str(error).splitlines()
                shown = lines[0] if lines and isinstance(error, ValueError) else "예상하지 못한 오류"
                return 400, TEXT, f"오류: {shown}\n", ()
        return 303, TEXT, "", (("Location", f"/?k={quote(key)}"),)

    def cookie_key(headers: Mapping[str, str]) -> str:
        for part in (headers.get("Cookie") or "").split(";"):
            name, _, value = part.strip().partition("=")
            if name == COOKIE:
                return value
        return ""

    def app(method: str, raw: str, headers: Mapping[str, str], body: bytes, port: int):
        denied = (403, TEXT, "열쇠가 맞지 않음\n", ())
        guide = (403, TEXT, "열쇠 주소로 처음 연다. 운영자 화면을 연 터미널에 출력된 주소(?k=...)를 브라우저에 붙여 넣는다.\n", ())
        foreign = (403, TEXT, "다른 곳에서 온 요청이라 받지 않음\n", ())
        if headers.get("Host") not in (None, f"127.0.0.1:{port}"):
            return denied
        split = urlsplit(raw)
        path = split.path
        form: Mapping[str, list[str]] = {}
        if method == "GET":
            given = parse_qs(split.query).get("k", [""])[0]
        else:
            form = parse_qs(body.decode("utf-8", errors="replace"), keep_blank_values=True)
            given = form.get("k", [""])[0]
        from_cookie = False
        if not given:
            given, from_cookie = cookie_key(headers), True
        if not given:
            return guide
        if not authorized(given):
            return denied
        extra: tuple = ()
        if method == "GET":
            if not from_cookie:
                extra = (("Set-Cookie", f"{COOKIE}={key}; HttpOnly; SameSite=Strict; Path=/"),)
            if path == "/":
                return 200, HTML, render_admin(load_radar(root / "radar.yaml"), _all_cards(root), key, jobs.items), extra
            if path.startswith("/job/") and JOB_ID.fullmatch(path[5:]) and jobs.get(path[5:]):
                return 200, HTML, render_job(jobs.get(path[5:]), key), extra
            return 404, TEXT, "찾을 수 없음\n", ()
        origin = headers.get("Origin")
        if origin != f"http://127.0.0.1:{port}" and (origin is not None or from_cookie):
            return foreign
        if path == "/promote":
            return promote(form)
        if path == "/proof":
            return proof(form)
        return 404, TEXT, "찾을 수 없음\n", ()

    return make_app_server("127.0.0.1", port, app, HEADERS)


def run_admin(ctx, port: int, agent: str) -> int:
    """Open the operator page on 127.0.0.1 until Ctrl+C."""
    argv = shlex.split(agent, posix=sys.platform != "win32")
    argv = [part[1:-1] if len(part) > 1 and part[0] == part[-1] and part[0] in "\"'" else part for part in argv]
    key = secrets.token_urlsafe(24)
    try:
        server = make_admin_server(ctx.root, key, argv, _zone(ctx.root), None, port)
    except OSError as error:
        lines = str(error).strip().splitlines()
        raise ValueError(f"서버를 열 수 없음: 127.0.0.1:{port} ({lines[0] if lines else type(error).__name__})") from None
    print(f"운영자 화면: http://127.0.0.1:{server.server_address[1]}/?k={key} (멈추려면 Ctrl+C)", flush=True)
    print(f"자동 확인에 쓸 에이전트: {agent}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0
