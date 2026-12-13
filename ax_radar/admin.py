"""Operator page: shows what it takes to raise each verdict and runs the operator's own coding agent to check it.

Bound to 127.0.0.1 only and guarded by a random key. This module is the only one that starts a process.
"""
import html
import concurrent.futures
import hashlib
import json
import math
import os
import re
import secrets
import shlex
import shutil
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Mapping
from datetime import date, datetime
from pathlib import Path
from urllib.parse import parse_qs, quote, urlsplit

from ax_radar import netcheck, safety
from ax_radar.issue import read_cards
from ax_radar.render import load_radar
from ax_radar.rubric import CHECK_TODO, CRITERIA, next_steps
from ax_radar.collect import NETWORK_ENV, fetch_url, network_allowed
from ax_radar.rules import (RulesError, evaluate, load_rules, read_evidence, rule_context, skill_repo, write_evidence,
                            write_operator_evidence)
from ax_radar.rules import pick as rule_pick
from ax_radar.serve import make_app_server
from ax_radar.site import CARD_SECTIONS
from ax_radar.textfmt import COPY_CSS, COPY_SCRIPT, _code_block, render_text

ZONES = ("internal", "public")
# Inline script only copies text and recomputes the checklist result in the page; the server decides and records.
ADMIN_CSP = ("default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; "
             "form-action 'self'; frame-ancestors 'none'")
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
STAGES = ("준비", "에이전트 실행", "바뀐 파일 점검", "다시 판정", "결과")
RULE_STAGES = ("준비", "근거 수집", "규칙 판정", "다시 판정", "결과")
RULES_FILE = "rules/promote.yaml"
CLONE_TIMEOUT = 180
SCAN_TIMEOUT = 1800
OSV_TIMEOUT = 600
APPINSPECTOR_TIMEOUT = 900
MAX_SKILLS = 32  # SkillSpector's own limit on skills in one recursive scan; more are passed with --max-skills
APPINSPECTOR_NAMES = ("ApplicationInspector.CLI", "appinspector")
APPINSPECTOR_IGNORE = "**/.git/**,**/node_modules/**"
NET_TAG_PREFIXES = ("OS.Network.Connection.", "AI.", "CloudServices.")
MAX_NET_TAGS = 50
TAIL_WIDTH = 200
ANSI = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)?|[\x00-\x08\x0b-\x1f\x7f]")
COMPLETE_COVERAGE = 80  # a scan with at least this coverage (percent) counts as complete
GITHUB_REPO = re.compile(r"https://github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+?)(?:\.git)?(?:/(?:tree|blob)/.*|/releases(?:/.*)?|/)?")
LICENSE_FILES = ("LICENSE", "LICENSE.md", "LICENSE.txt", "COPYING", "COPYING.md")
LICENSE_UNKNOWN = "확인 못함"  # also what repo and scan values say when nothing could be collected
# What makes a repository skill-type, so SkillSpector is run on it: a file or folder at its root.
SKILL_MARKERS = ("SKILL.md", "skills", ".claude-plugin/plugin.json")
# Git must never ask for or send the operator's credentials, nor fetch LFS objects.
GIT_ENV = {"GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never", "GIT_ASKPASS": "", "SSH_ASKPASS": "",
           "GIT_LFS_SKIP_SMUDGE": "1"}
OPERATOR_CHOICES = {"archived": ("아니오", "예"), "advisories": ("없음", "있음"), "data_out": ("없음", "있음"),
                    "scan_recommendation": ("SAFE", "CAUTION", "DO_NOT_INSTALL"), "scan_reviewed": ("예", "아니오")}
OPERATOR_COUNTS = ("scan_code_critical", "scan_code_high")
OPERATOR_LABELS = {"archived": "보관(archived) 여부", "advisories": "고쳐지지 않은 보안 공지", "data_out": "사내 자료 반출",
                   "source_link": "확인한 출처 주소", "scan_tool": "보안 검사 도구(다른 곳에서 한 보안 검사)",
                   "scan_date": "검사한 날", "scan_recommendation": "검사 권고",
                   "scan_code_critical": "실행 코드 CRITICAL 수", "scan_code_high": "실행 코드 HIGH 수",
                   "scan_reviewed": "보안 검토(사람)", "scan_review_note": "검토 메모"}
NO_SKILLSPECTOR = "SkillSpector가 설치돼 있지 않아 건너뛴다. 설치해 PATH에 skillspector 명령을 두면 검사한다."
NOT_SKILL_REPO = ("스킬 저장소(루트의 SKILL.md, skills/, .claude-plugin/plugin.json)가 아니고 카드도 MCP 서버, 스킬, "
                  "플러그인, 설치가 필요한 도구가 아니라 검사하지 않는다. "
                  "다른 곳에서 한 보안 검사 결과가 있으면 근거 폼에 적는다.")
SCAN_ELSEWHERE = ("카드가 MCP 서버, 스킬, 플러그인이거나 설치가 필요한 도구라 보안 검사가 필요하다. 저장소에 "
                  "SKILL.md가 있는 폴더가 없어 SkillSpector는 돌리지 않는다(저장소 전체 검사는 오래 걸리고 범위가 "
                  "좁다). 다른 곳에서 한 보안 검사 결과를 근거 폼에 적는다.")
NO_OSV = "OSV-Scanner가 설치돼 있지 않아 건너뛴다. 설치해 PATH에 osv-scanner 명령을 두면 의존성 취약점을 본다."
NO_APPINSPECTOR = ("Application Inspector가 설치돼 있지 않아 건너뛴다(선택). 내장 점검만으로 외부 전송을 확인한다. "
                   "설치해 PATH에 ApplicationInspector.CLI를 두면 분석기가 찾은 표시도 본다.")
IN_REPO_SKILLSPECTOR = ("저장소 안(예: .venv)의 skillspector는 저장소 안에 있어 쓰지 않는다. "
                        "저장소 밖에 설치한다(예: pipx install skillspector).")
IN_REPO_GIT = "저장소 안의 git은 저장소 안에 있어 쓰지 않는다. 저장소 밖에 설치한 git을 PATH에 둔다."
# A card that needs a security scan: an MCP server, skill or plugin by its title, summary or tags, or install: 필요.
SCAN_WORDS = re.compile(r"mcp|skill|plugin|스킬|플러그인", re.IGNORECASE)
REASON_TODO = ("카드 머리말의 reason은 자동으로 고치지 않는다. 바뀐 답에 맞게 reason을 사람이 고쳐야 한다"
               "(judge가 reason을 radar.yaml과 RADAR.md에 옮긴다).")
GROUNDS_HEADING = "## 판정과 근거"
STATE_TEXT = {"wait": "대기", "run": "확인 중", "ok": "완료", "fail": "실패", "skip": "건너뜀"}
STATE_MARK = {"wait": "○", "run": "◐", "ok": "✓", "fail": "✕", "skip": "–"}
LOG_LINES = 40
PROOF_CHECKLIST = (
    "실제 업무 과제에 한 번 이상 써 봤다.",
    "같은 일을 기존 방식보다 빨리 끝냈다.",
    "결과물의 품질이 기존 방식과 같거나 낫다.",
    "사내 규칙(데이터 반출, 라이선스, 보안)을 어기지 않고 썼다.",
    "다른 사람이 따라 할 수 있게 사용법을 적었다.",
)


def proof_result(checked: set[int]) -> bool:
    """효과 있음 when 1 and 4 are checked and 2 or 3 is; 5 is advice only."""
    return 1 in checked and 4 in checked and (2 in checked or 3 in checked)


def proof_note(checked: set[int], note: str) -> str:
    """The line recorded in the card: the checked items, the result and the operator's note."""
    items = "; ".join(f"{n}. {PROOF_CHECKLIST[n - 1].rstrip('.')}" for n in sorted(checked)) or "없음"
    result = "효과 있음" if proof_result(checked) else "효과 없음"
    extra = " ".join(note.split())
    return f"{result}. 체크한 항목: {items}." + (f" 메모: {extra}" if extra else "")


# ---- files: snapshot, restore, card edits ----

def _guarded(root: Path) -> dict[str, bytes]:
    """Contents of every file an agent run must not leave changed (except its one card)."""
    files = {p: p.relative_to(root).as_posix() for p in (root / "issues").rglob("*")
             if p.is_file() and not (p.name.startswith(".") and p.name.endswith(".tmp"))}  # store.write_text temps
    for name in ("radar.yaml", "RADAR.md"):
        if (root / name).is_file():
            files[root / name] = name
    return {rel: path.read_bytes() for path, rel in files.items()}


def _restore(root: Path, saved: dict[str, bytes]) -> list[str]:
    """Put issues/, radar.yaml and RADAR.md back; returns the paths it changed."""
    now = _guarded(root)
    touched = []
    for rel in now:
        if rel not in saved:
            (root / rel).unlink()
            touched.append(rel)
    for rel, data in saved.items():
        if now.get(rel) != data:
            (root / rel).parent.mkdir(parents=True, exist_ok=True)
            (root / rel).write_bytes(data)
            touched.append(rel)
    return sorted(touched)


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
    """The zone stored in git config; internal when it is not set or there is no usable git."""
    git = _find_exe(root.resolve(), "git")
    if git is None:
        return "internal"
    try:
        done = subprocess.run([git, "config", "--local", "axradar.zone"], cwd=root, capture_output=True,
                              text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return "internal"
    value = done.stdout.strip()
    return value if done.returncode == 0 and value in ZONES else "internal"


def _agent_prompt(card_rel: str, steps_rel: str, zone: str, steps: list[dict]) -> str:
    open_lines = [f"- 질문 {s['number']} {s['id']}: 지금 {s['current']}. 할 일: {s['todo']}" for s in steps]
    rules = ("사내 데이터(파일, 키, 토큰, 내부 정보)를 밖으로 보내지 않는다. 공개 자료를 읽으러 웹에 접속하는 것은 된다. "
             "조직이 승인한 모델만 쓴다. 공개 원격으로 푸시하지 않는다." if zone == "internal"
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


def _fail(before: str, steps: list[dict], message: str, outside: list[str] | None = None,
          restored: list[str] | None = None) -> dict:
    return {"ok": False, "steps": steps, "before": before, "after": None, "message": message,
            "outside": outside or [], "restored": restored or [], "answers": []}


def _changed_answers(old: dict, new: dict) -> list[str]:
    return [f"질문 {n} {c['question']}: {old.get(c['id'], '')} → {new.get(c['id'], '')}"
            for n, c in enumerate(CRITERIA, start=1) if old.get(c["id"]) != new.get(c["id"])]


def _no_progress(stage: int, status: str) -> None:
    return None


def _git(root: Path, *args: str) -> bytes | None:
    exe = _find_exe(root.resolve(), "git")  # the git on PATH, never one inside the repository
    if exe is None:
        return None  # treated as no git: the tree state is None
    try:
        done = subprocess.run([exe, *args], cwd=root, capture_output=True, timeout=60)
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


def _spawn(argv: list[str], cwd: Path, log_path: Path, timeout: int, stdin: bytes | None = None,
           env: dict | None = None, append: bool = False, stdout_path: Path | None = None) -> int | None:
    """Run one program in its own process group, output to a file; None on timeout. The whole tree is ended after.

    With `stdout_path`, standard output goes there and only standard error to the log.
    """
    group = ({"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if sys.platform == "win32"
             else {"start_new_session": True})
    with log_path.open("ab" if append else "wb") as log, \
            (stdout_path.open("wb") if stdout_path is not None else log) as out:
        proc = subprocess.Popen(argv, stdin=subprocess.PIPE if stdin is not None else subprocess.DEVNULL, stdout=out,
                                stderr=log if stdout_path is not None else subprocess.STDOUT, cwd=cwd, env=env, **group)
        try:
            proc.communicate(stdin, timeout=timeout)
            code = proc.returncode
        except subprocess.TimeoutExpired:
            code = None
        finally:
            _kill_tree(proc)
    return code


def _run_agent(exe: str, args: list[str], prompt: str, root: Path, log_path: Path, timeout: int) -> int | None:
    """Run the agent with the prompt on stdin; None on timeout."""
    return _spawn([exe, *args], root, log_path, timeout, stdin=prompt.encode("utf-8"))


def _locate(root: Path, name: str) -> tuple[str | None, bool]:
    """(the first `name` on PATH outside the repository or None, whether one inside the repository was passed over)."""
    inside = False
    separator = ";" if sys.platform == "win32" else ":"  # os.pathsep; this module uses os only for environ, killpg, cpu_count
    for folder in os.environ.get("PATH", "").split(separator):
        found = shutil.which(name, path=folder) if folder else None
        if found is None:
            continue
        # Popen runs a relative path from the repository folder, so judge that same path.
        resolved = (Path(found) if Path(found).is_absolute() else root / found).resolve()
        if resolved.is_relative_to(root):  # an executable inside the repository is never the operator's tool
            inside = True
            continue
        return str(Path(root, found).absolute()), inside  # run the path found; a venv's python is a symlink
    return None, inside


def _find_exe(root: Path, name: str) -> str | None:
    """The program `name` found on PATH, never one inside the repository; None when there is none."""
    return _locate(root, name)[0]


def run_promote(root: Path, card_path: Path, agent_argv: list[str], zone: str, run_dir: Path,
                timeout: int = 1200, now: datetime | None = None, progress=_no_progress) -> dict:
    """Run the agent once on one card; keep the result only if nothing but that card changed and it still validates.

    issues/, radar.yaml and RADAR.md are restored on failure. Any other change, or a new commit, fails the job and is
    listed in `outside` for the operator to revert with git. `progress(stage, status)` follows STAGES 0-3.
    """
    progress(0, "run")
    root = root.resolve()
    card_path = card_path.resolve()
    week, name = _card_ref(root, card_path)
    card = _read_card(card_path)
    before = _entry_verdict(root, card["title"]) or card["verdict"]
    exe = _find_exe(root, agent_argv[0]) if agent_argv else None
    if exe is None:
        progress(0, "fail")
        return _fail(before, [], NO_AGENT)
    run_dir.mkdir(parents=True, exist_ok=True)
    steps_path = run_dir / "steps.json"
    prompt = _agent_prompt(_rel(root, card_path), _rel(root, steps_path), zone, next_steps(card["criteria"])["steps"])
    saved = _guarded(root)
    tree = _tree_state(root)
    card_rel = card_path.relative_to(root).as_posix()
    outside: list[str] = []
    steps: list[dict] = []
    progress(0, "ok")
    stage = 1
    progress(1, "run")
    try:
        try:
            code = _run_agent(exe, agent_argv[1:], prompt, root, run_dir / "agent.log", timeout)
        except OSError:
            code = -1
        progress(1, "ok" if code == 0 else "fail")
        stage = 2
        progress(2, "run")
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
        if code is None or code != 0:
            progress(2, "ok")  # nothing outside the card changed; the failure is the agent's
            stage = 1
            raise ValueError(f"시간 제한({timeout}초)을 넘김" if code is None else f"에이전트가 오류로 끝남(종료 코드 {code})")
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
        progress(2, "ok")
        stage = 3
        progress(3, "run")
        _apply_week(root, week, now)
        progress(3, "ok")
    except Exception as error:
        progress(stage, "fail")
        restored = _restore(root, saved)
        lines = str(error).splitlines()
        text = lines[0] if lines and isinstance(error, ValueError) else f"예상하지 못한 오류: {type(error).__name__}"
        left = [rel for rel in outside if not rel.startswith("issues/") and rel not in ("radar.yaml", "RADAR.md")]
        return _fail(before, steps, text, left, restored)
    after = _entry_verdict(root, card["title"]) or changed["verdict"]
    message = "판정이 올랐다" if after != before else "카드는 고쳐졌지만 판정은 그대로다"
    try:
        evidence = read_evidence(evidence_path(root, card_path))
    except Exception:  # the result page then reads without the evidence detail
        evidence = {}
    return {"ok": True, "steps": steps, "before": before, "after": after, "message": message, "outside": [],
            "restored": [], "answers": _changed_answers(card["criteria"], changed["criteria"]),
            "criteria": dict(changed["criteria"]), "url": card.get("url") or "", "evidence": evidence}


# ---- the rule job: collect evidence, apply rules/promote.yaml ----

def evidence_path(root: Path, card_path: Path) -> Path:
    """issues/<week>/evidence/<card name>.yaml for a card file."""
    week, name = _card_ref(root, card_path)
    return root / "issues" / week / "evidence" / (Path(name).stem + ".yaml")


def _log_line(log_path: Path, text: str) -> None:
    with log_path.open("ab") as log:
        log.write((text + "\n").encode("utf-8"))


SEVERITY_RANK = {"CRITICAL": 0, "HIGH": 1}
TOP_FINDINGS = 8
TOP_PATTERN = 120


def _confidence(value: object) -> float:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    return {"high": 3.0, "medium": 2.0, "low": 1.0}.get(str(value or "").lower(), 0.0)


def _findings(issues: list, skill: str = "") -> list[dict]:
    """The CRITICAL and HIGH findings of one skill's report as small records, duplicates removed.

    A duplicate has the same (skill, file, start line, category, pattern), or the same `finding_id` when it has one.
    """
    out, seen, ids = [], set(), set()
    for issue in issues:
        if not isinstance(issue, dict):
            continue
        severity = str(issue.get("severity", "")).upper()
        if severity not in SEVERITY_RANK:
            continue
        where = issue.get("location") if isinstance(issue.get("location"), dict) else {}
        line = where.get("start_line", where.get("line", issue.get("start_line", issue.get("line"))))
        pattern = issue.get("pattern") or issue.get("title") or issue.get("description") or issue.get("message") or ""
        record = {"skill": str(skill or ""), "file": str(where.get("file") or issue.get("file") or ""),
                  "line": "" if line is None else str(line), "category": str(issue.get("category") or ""),
                  "pattern": " ".join(str(pattern).split()), "severity": severity,
                  "surface": str(issue.get("surface", "")).lower(), "confidence": _confidence(issue.get("confidence")),
                  "id": str(issue.get("finding_id") or "")}
        key = (record["skill"], record["file"], record["line"], record["category"], record["pattern"])
        if key in seen or (record["id"] and record["id"] in ids):
            continue
        seen.add(key)
        if record["id"]:
            ids.add(record["id"])
        out.append(record)
    return out


def _dedupe(records: list[dict]) -> list[dict]:
    """Findings of several reports with the same duplicates removed again (one skill under two parents)."""
    out, seen, ids = [], set(), set()
    for record in records:
        key = (record["skill"], record["file"], record["line"], record["category"], record["pattern"])
        if key in seen or (record["id"] and record["id"] in ids):
            continue
        seen.add(key)
        if record["id"]:
            ids.add(record["id"])
        out.append(record)
    return out


def _count_findings(records: list[dict]) -> dict:
    """Counts of the SkillSpector findings that matter for the rules."""
    counts = {"code_critical": 0, "code_high": 0, "dependency_critical": 0, "docs_high": 0}
    for record in records:
        severity, surface = record["severity"], record["surface"]
        category = record["category"].casefold()
        if surface in ("code", "instructions"):
            counts["code_critical" if severity == "CRITICAL" else "code_high"] += 1
        elif surface == "config" and category == "supply chain" and severity == "CRITICAL":
            counts["dependency_critical"] += 1
        elif surface in ("docs", "comments"):
            counts["docs_high"] += 1
    return counts


def scan_top(records: list[dict]) -> list[str]:
    """Up to 8 code and instruction findings, most severe and most confident first, for a person to read."""
    code = [r for r in records if r["surface"] in ("code", "instructions")]
    code.sort(key=lambda r: (SEVERITY_RANK[r["severity"]], -r["confidence"]))
    out = []
    for r in code[:TOP_FINDINGS]:
        place = "/".join(part for part in (r["skill"], r["file"]) if part) + (f":{r['line']}" if r["line"] else "")
        out.append(f"{r['severity']} {r['category']} {place} \u2014 {r['pattern'][:TOP_PATTERN]}")
    return out


def _number(value: object) -> float | int | None:
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) else None


PARTIAL_STEP = "일부만 검사함"  # the step word for a skill scan that saw only a part of the repository
STEP_WORDS = {"통과": "실행함"}  # step results stored by older runs (and the agent flow) are shown with today's word
PARTIAL_OUTCOMES = ("partial", "uninspected", "skipped", "failed")
MAX_PARTIAL_FILES = 10


def _scan_extent(data: dict) -> tuple[object, float | int | None, list[str]]:
    """(status, coverage percent, unseen files) of a SkillSpector report.

    The report's top value counts a skill as one file, so a skill read in part shows 0.0%. Each skill's own
    `analysis_completeness` counts its components: coverage is the average over the skills, weighted by their
    component counts (scanned over total when both are given, else the skill's `coverage_percent`), and the status is
    `complete` only when every one of those skills says so. Without a usable per-skill value the top value is used.
    `files` are the paths SkillSpector saw only in part or not at all, each led by its skill folder, in first-seen order.
    """
    top = data.get("analysis_completeness") if isinstance(data.get("analysis_completeness"), dict) else {}
    rows, files, unusable = [], [], False
    for skill in data.get("skills") if isinstance(data.get("skills"), list) else []:
        done = skill.get("analysis_completeness") if isinstance(skill, dict) else None
        if not isinstance(done, dict):
            continue
        exceptions = done.get("ledger_exceptions")
        for item in exceptions if isinstance(exceptions, list) else []:
            path = item.get("path") if isinstance(item, dict) else None
            if isinstance(path, str) and path and str(item.get("outcome") or "").lower() in PARTIAL_OUTCOMES:
                folder = next((str(skill[key]) for key in ("path", "name") if isinstance(skill.get(key), str)
                               and skill[key]), "")
                place = f"{folder.strip('/')}/{path}" if folder.strip("/") else path  # which skill the file sits in
                if place not in files:
                    files.append(place)
        total, scanned, percent = (_number(done.get(key)) for key in
                                   ("total_components", "scanned_components", "coverage_percent"))
        if scanned is not None and total and 0 <= scanned <= total:
            percent = scanned / total * 100
        if not total or total <= 0 or percent is None or not 0 <= percent <= 100:
            unusable = True  # a skill without a usable value: the top value speaks for the whole report
            continue
        rows.append((percent, total, str(done.get("status") or "").lower()))
    if not rows or unusable:
        return top.get("status"), _number(top.get("coverage_percent")), files[:MAX_PARTIAL_FILES]
    weight = sum(total for _, total, _ in rows)
    coverage = round(sum(percent * total for percent, total, _ in rows) / weight, 2)
    status = "complete" if all(state == "complete" for _, _, state in rows) else "partial"
    return status, coverage, files[:MAX_PARTIAL_FILES]


def read_scan(path: Path) -> dict:
    """Counts from a SkillSpector JSON report (a leading BOM is allowed). Raises ValueError when it is not one.

    `complete` is 예 when the report says the analysis is complete or covers at least COMPLETE_COVERAGE percent.
    """
    data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict) or not isinstance(data.get("issues", []), list):
        raise ValueError("SkillSpector 결과 형식이 아님")
    skill_info = data.get("skill") if isinstance(data.get("skill"), dict) else {}
    records = _findings(data.get("issues") or [], str(skill_info.get("name") or ""))
    counts = _count_findings(records)
    risk = data.get("risk_assessment") if isinstance(data.get("risk_assessment"), dict) else {}
    meta = data.get("metadata") if isinstance(data.get("metadata"), dict) else {}
    status, coverage, partial_files = _scan_extent(data)
    out = {"tool": f"SkillSpector {meta.get('skillspector_version') or ''}".strip(),
           "recommendation": str(risk.get("recommendation") or ""), **counts, "findings": records}
    score = risk.get("score")
    if isinstance(score, (int, float)) and not isinstance(score, bool):
        out["score"] = score
    if coverage is not None:
        out["coverage"] = coverage
    out["complete"] = "예" if _is_complete(status, coverage) else "아니오"
    if partial_files and out["complete"] == "아니오":
        out["partial_files"] = partial_files
    return out


RECOMMENDATION_ORDER = ("SAFE", "REVIEW", "CAUTION", "DO_NOT_INSTALL")


def _is_complete(status: object, coverage: float | int | None) -> bool:
    return str(status or "").lower() == "complete" or (coverage is not None and coverage >= COMPLETE_COVERAGE)


def read_multi_scan(path: Path) -> dict:
    """Counts from a SkillSpector `--recursive` report (many skills) or a single-skill report, plus `files`.

    Same shape as `read_scan`. Raises ValueError when the file is neither.
    """
    data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict):
        raise ValueError("SkillSpector 결과 형식이 아님")
    skills = data.get("skills")
    done = data.get("analysis_completeness") if isinstance(data.get("analysis_completeness"), dict) else {}
    if not (data.get("multi_skill") and isinstance(skills, list)):
        out = read_scan(path)
        out["files"] = int(_number(done.get("total_files", done.get("total_components"))) or 0)
        return out
    records, version = [], ""
    for skill in skills:
        if not isinstance(skill, dict) or not isinstance(skill.get("issues", []), list):
            raise ValueError("SkillSpector 결과 형식이 아님")
        records += _findings(skill.get("issues") or [], str(skill.get("name") or ""))
        meta = skill.get("metadata") if isinstance(skill.get("metadata"), dict) else {}
        version = version or str(meta.get("skillspector_version") or "")
    out = {"tool": f"SkillSpector {version}".strip(), "recommendation": str(data.get("risk_recommendation") or ""),
           **_count_findings(_dedupe(records)), "findings": _dedupe(records)}
    score = _number(data.get("max_risk_score"))
    if score is not None:
        out["score"] = score
    status, coverage, partial_files = _scan_extent(data)
    if coverage is not None:
        out["coverage"] = coverage
    out["complete"] = "예" if _is_complete(status, coverage) else "아니오"
    if partial_files and out["complete"] == "아니오":
        out["partial_files"] = partial_files
    out["files"] = int(_number(done.get("total_files")) or 0)
    return out


def merge_skill_scans(parts: list[dict]) -> dict:
    """One scan from several: the worst recommendation, summed counts, coverage weighted by file count, unseen files joined (at most 10).

    The merged scan is complete exactly when every part is complete (the same rule a single part follows); coverage
    is averaged only over parts that report both coverage and a file count. A single part is returned as it is.
    """
    if not parts:
        raise ValueError("합칠 검사 결과가 없음")
    if len(parts) == 1:
        return _with_top(dict(parts[0]))
    rank = {name: index for index, name in enumerate(RECOMMENDATION_ORDER)}
    worst = max((str(part.get("recommendation") or "") for part in parts),
                key=lambda name: rank.get(name, 1) if name else -1)
    out = {"tool": next((part["tool"] for part in parts if part.get("tool")), ""), "recommendation": worst}
    if all("findings" in part for part in parts):
        records = _dedupe([record for part in parts for record in part["findings"]])
        out.update(_count_findings(records))
        out["findings"] = records
    else:
        for key in ("code_critical", "code_high", "dependency_critical", "docs_high"):
            out[key] = sum(int(part.get(key) or 0) for part in parts)
    scores = [part["score"] for part in parts if _number(part.get("score")) is not None]
    if scores:
        out["score"] = max(scores)
    covered = [part for part in parts if _number(part.get("coverage")) is not None and int(part.get("files") or 0)]
    coverage = None
    if covered:
        weight = sum(int(part["files"]) for part in covered)
        coverage = round(sum(part["coverage"] * int(part["files"]) for part in covered) / weight, 2)
        out["coverage"] = coverage
    out["complete"] = "예" if all(part.get("complete") == "예" for part in parts) else "아니오"
    unseen = list(dict.fromkeys(path for part in parts for path in part.get("partial_files") or []))
    if unseen:
        out["partial_files"] = unseen[:MAX_PARTIAL_FILES]
    out["files"] = sum(int(part.get("files") or 0) for part in parts)
    return _with_top(out)


def _with_top(scan: dict) -> dict:
    """Replaces the private `findings` list with `top`, the lines a person reads (only when there is something to read)."""
    records = scan.pop("findings", None)
    if records:
        top = scan_top(records)
        if top:
            scan["top"] = top
    return scan


SKIP_SKILL_DIRS = {".git", "node_modules"}
RUNTIME_SKIP_PATH = re.compile(
    r"^(?:tests?|bench|benchmarks|examples?|docs?|documentation|fixtures|site|website|www|demos?|playground|samples?"
    r"|__tests__|e2e)$", re.IGNORECASE)


def _skill_dirs(src: Path) -> list[Path]:
    """Folders under `src` that hold a SKILL.md (links are not followed; .git, node_modules and hidden folders skipped)."""
    found, stack = [], [Path(src)]
    while stack:
        folder = stack.pop()
        try:
            entries = sorted(folder.iterdir())
        except OSError:
            continue
        for entry in entries:
            if entry.is_symlink():
                continue
            if entry.is_dir() and entry.name not in SKIP_SKILL_DIRS and not entry.name.startswith("."):
                stack.append(entry)
            elif entry.name == "SKILL.md" and entry.is_file():
                found.append(folder)
    return sorted(found)


def find_skill_parents(src: Path) -> tuple[bool, list[Path]]:
    """(the root is a skill, the folders that directly hold skill folders). A parent inside another parent is dropped."""
    src = Path(src)
    if (src / "SKILL.md").is_file() and not (src / "SKILL.md").is_symlink():
        return True, []
    parents = sorted({folder.parent for folder in _skill_dirs(src) if folder != src})
    return False, [path for path in parents if not any(other != path and other in path.parents for other in parents)]


def repo_kind(src: Path) -> tuple[str, int]:
    """(`marketplace`, `plugin`, `skills` or `none`, the number of SKILL.md files)."""
    src = Path(src)
    count = len(_skill_dirs(src))
    if (src / ".claude-plugin" / "marketplace.json").is_file():
        return "marketplace", count
    if (src / ".claude-plugin" / "plugin.json").is_file():
        return "plugin", count
    return ("skills" if count else "none"), count


def read_osv(path: Path, src: Path | None = None) -> dict:
    """The `deps` evidence from an OSV-Scanner JSON report. Raises ValueError when it is not one.

    `src` is the scanned folder; lockfile paths are judged relative to it so a parent folder's name does not count.
    """
    data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict) or not isinstance(data.get("results", []), list):
        raise ValueError("OSV-Scanner 결과 형식이 아님")
    results = [item for item in data.get("results") or [] if isinstance(item, dict)]
    vulns = high = critical = runtime = unscored = 0
    scored: dict[str, float] = {}
    for item in results:
        source = item.get("source") if isinstance(item.get("source"), dict) else {}
        where = str(source.get("path") or "").replace("\\", "/")
        if src is not None:
            base = str(src).replace("\\", "/").rstrip("/") + "/"
            where = where[len(base):] if where.lower().startswith(base.lower()) else where
        skipped = any(RUNTIME_SKIP_PATH.match(part) for part in where.split("/"))
        for package in item.get("packages") or []:
            if not isinstance(package, dict):
                continue
            info = package.get("package") if isinstance(package.get("package"), dict) else {}
            dev = "dev" in (package.get("dependency_groups") or [])
            label = f"{info.get('name') or '?'}@{info.get('version') or '?'}"
            for group in package.get("groups") or []:
                try:
                    score, rated = float((group or {}).get("max_severity")), True
                    if not math.isfinite(score):
                        raise ValueError(score)
                except (TypeError, ValueError):
                    score, rated = 0.0, False
                vulns += 1
                unscored += not rated and not dev and not skipped
                high += score >= 7.0
                critical += score >= 9.0
                runtime += score >= 9.0 and not dev and not skipped
                scored[label] = max(scored.get(label, 0.0), score)
    top = sorted(scored, key=lambda label: (-scored[label], label))[:5]
    return {"applies": "예" if results else "아니오", "tool": "OSV-Scanner", "lockfiles": len(results), "vulns": vulns,
            "high": high, "critical": critical, "runtime_critical": runtime, "unscored": unscored,
            "top": [f"{label} ({scored[label]:g})" for label in top]}


def _license_title(text: str) -> str:
    """The license's title block: its first paragraph (at most 10 lines), flattened and case-folded."""
    lines: list[str] = []
    for line in text.splitlines():
        if not line.strip():
            if lines:
                break
            continue
        lines.append(line)
        if len(lines) == 10:
            break
    return " ".join(" ".join(lines).split()).casefold()


def detect_license(text: str) -> str:
    """The SPDX id of a license text; LICENSE_UNKNOWN when none is found.

    The title block decides, because the GPL, LGPL and MPL texts name other licenses in their bodies (the GPL-3.0
    text names the AGPL and the LGPL, the MPL-2.0 text names all three). Only a file without a known title falls back
    to the MIT, BSD and ISC permission wording in its body.
    """
    title = _license_title(text)
    if "gnu affero general public license" in title:
        return "AGPL-3.0"
    if "gnu lesser general public license" in title:
        return "LGPL-2.1" if "version 2.1" in title else "LGPL-3.0"
    if "gnu library general public license" in title:
        return "LGPL-2.0"
    if "gnu general public license" in title:
        version = re.search(r"gnu general public license,? version (\d)", title)
        return {"2": "GPL-2.0", "3": "GPL-3.0"}.get(version.group(1) if version else "", "GPL")
    if re.search(r"mozilla public license(,)? (version|v\.) 2\.0", title):
        return "MPL-2.0"
    if "apache license" in title and "version 2.0" in title:
        return "Apache-2.0"
    if re.search(r"\bbsd zero[ -]clause license\b|\bzero[ -]clause bsd\b", title):
        return "0BSD"
    if "isc license" in title:
        return "ISC"
    flat = " ".join(text.split()).casefold()
    if "this is free and unencumbered software released into the public domain" in flat:
        return "Unlicense"
    if re.search(r"\bbsd[ -]2-clause\b", title):
        return "BSD-2-Clause"
    if re.search(r"\bbsd[ -]3-clause\b", title):
        return "BSD-3-Clause"
    if re.search(r"\bmit license\b", title):
        return "MIT"
    if "permission to use, copy, modify, and/or distribute this software for any purpose" in flat:
        # 0BSD is the ISC text without the condition: "... is hereby granted." instead of "granted, provided that".
        return "0BSD" if "with or without fee is hereby granted." in flat else "ISC"
    if "redistribution and use in source and binary forms" in flat:
        return "BSD-3-Clause" if "neither the name" in flat else "BSD-2-Clause"
    if "permission is hereby granted, free of charge" in flat:
        return "MIT"
    return LICENSE_UNKNOWN


def _license(src: Path) -> tuple[str | None, str]:
    """(license id, file name) from the repository's license file; (None, "") when there is none."""
    for name in LICENSE_FILES:
        path = src / name
        if path.is_file() and not path.is_symlink():
            return detect_license(path.read_bytes()[:65536].decode("utf-8", errors="replace")), name
    return None, ""


def github_repo(url: str) -> str | None:
    """`https://github.com/<owner>/<repo>` for a card URL that points into one GitHub repository; None otherwise."""
    match = GITHUB_REPO.fullmatch(url.strip())
    if match is None or {match.group(1), match.group(2)} & {".", ".."}:
        return None
    return f"https://github.com/{match.group(1)}/{match.group(2)}"


def _tail(log_path: Path, lines: int = LOG_LINES, width: int = TAIL_WIDTH) -> list[str]:
    """The last `lines` lines of a command's log, terminal escapes removed, each cut to `width` characters."""
    try:
        with log_path.open("rb") as log:
            log.seek(0, 2)
            size = log.tell()
            log.seek(max(0, size - 65536))
            data = log.read()
    except OSError:
        return []
    text = ANSI.sub("", data.decode("utf-8", errors="replace").replace("\r\n", "\n").replace("\r", "\n"))
    kept = [line for line in text.split("\n") if line.strip()][-lines:]
    return [line if len(line) <= width else line[:width - 1] + "…" for line in kept]


def _command_text(argv: list[str]) -> str:
    """The argv as one line to show and copy; the program is named without its folder."""
    return shlex.join([Path(argv[0]).name, *argv[1:]])


def _command(argv: list[str], run_dir: Path, timeout: int, env: dict | None = None,
             stdout_path: Path | None = None) -> tuple[int | None, dict]:
    """Run one collection command with its own log file in run_dir/logs; (exit code or None, its step record).

    The record is {cmd, code, seconds, tail}; the log is also appended to run.log after the command line.
    """
    logs = run_dir / "logs"
    logs.mkdir(exist_ok=True)
    log_path = logs / f"{sum(1 for _ in logs.iterdir()) + 1:02d}-{Path(argv[0]).stem}.log"
    text = _command_text(argv)
    started = time.monotonic()
    try:
        code = _spawn(argv, run_dir, log_path, timeout, env=env, stdout_path=stdout_path)
    except OSError as error:  # the program could not be started at all
        _log_line(log_path, f"실행하지 못했다: {error}")
        code = -1
    seconds = round(time.monotonic() - started, 2)
    _log_line(run_dir / "run.log", f"$ {text}")
    try:
        with (run_dir / "run.log").open("ab") as log:
            log.write(log_path.read_bytes())
    except OSError:
        pass
    return code, {"cmd": text, "code": code, "seconds": seconds, "tail": _tail(log_path)}


def _last_commit(git: str, src: Path, run_dir: Path) -> tuple[date | None, dict]:
    out = run_dir / "git-log.txt"
    code, record = _command([git, "-C", str(src), "log", "-1", "--format=%cI"], run_dir, 30, stdout_path=out)
    if code != 0:
        return None, record
    try:
        return datetime.fromisoformat(out.read_text(encoding="utf-8", errors="replace").strip()).date(), record
    except ValueError:
        return None, record


def _is_skill_repo(src: Path) -> bool:
    """A skill-type repository: SKILL.md, a skills/ folder or .claude-plugin/plugin.json at its root."""
    for marker in SKILL_MARKERS:
        path = src / marker
        if not path.is_symlink() and (path.is_dir() if marker == "skills" else path.is_file()):
            return True
    return False


def _card_needs_scan(card: dict) -> bool:
    """An MCP server, skill or plugin by its title, summary or tags, or a tool that must be installed."""
    words = [card.get("title", ""), card.get("one_liner", ""), *card.get("tags", [])]
    return card.get("install") == "필요" or any(SCAN_WORDS.search(str(word)) for word in words)


def _remove_tree(path: Path) -> bool:
    """Delete a folder (git's read-only objects included); False when it could not be deleted."""
    def retry(func, name, *_):
        Path(name).chmod(0o700)
        func(name)

    try:
        if sys.version_info >= (3, 12):
            shutil.rmtree(path, onexc=retry)
        else:
            shutil.rmtree(path, onerror=retry)
    except OSError:
        return False
    return not path.exists()


def _skill_scan(root: Path, card: dict, src: Path, run_dir: Path, today: date, steps: list[dict]) -> dict:
    """SkillSpector on the skill folders only: the root when it is a skill, else each folder holding skill folders."""
    name = "보안 검사(SkillSpector)"
    root_skill, parents = find_skill_parents(src)
    skill_dirs = _skill_dirs(src)
    if root_skill:
        targets = [(src, False)]
    elif src in parents:
        # Skill folders right under the root are scanned one by one, as the root itself is never scanned whole;
        # the other parents are found again without the root, which hid them.
        singles = [folder for folder in skill_dirs if folder.parent == src]
        others = {folder.parent for folder in skill_dirs} - {src}
        others = {path for path in others if not any(top in path.parents for top in [*others, *singles])}
        targets = [(path, True) for path in sorted(others)] + [(folder, False) for folder in singles]
    else:
        targets = [(path, True) for path in parents]
    scan: dict = {"applies": "예" if targets or _is_skill_repo(src) or _card_needs_scan(card) else "아니오"}
    if scan["applies"] == "아니오":
        steps.append({"step": name, "result": "건너뜀", "note": NOT_SKILL_REPO})
        return scan
    if not targets:
        steps.append({"step": name, "result": "건너뜀", "note": SCAN_ELSEWHERE})
        return scan
    found = _locate(root, "skillspector")
    if found[0] is None:
        steps.append({"step": name, "result": "건너뜀", "note": IN_REPO_SKILLSPECTOR if found[1] else NO_SKILLSPECTOR})
        return scan
    parts, commands, failed = [], [], []
    for index, (target, recursive) in enumerate(targets, 1):
        argv = [found[0], "scan", str(target), "--no-llm", "--format", "json"]
        if recursive:
            argv.append("--recursive")
            count = sum(1 for folder in skill_dirs if target in folder.parents)
            if count > MAX_SKILLS:
                argv += ["--max-skills", str(count)]
        # The report is read from standard output: SkillSpector refuses --output on some platforms (Windows).
        report = run_dir / ("scan.json" if index == 1 else f"scan-{index}.json")
        code, record = _command(argv, run_dir, SCAN_TIMEOUT, stdout_path=report,
                                env={**os.environ, "PYTHONIOENCODING": "utf-8", "NO_COLOR": "1"})
        commands.append(record)
        where = target.relative_to(src).as_posix() if target != src else "."
        if code is None:
            failed.append(f"{where}: 시간 제한({SCAN_TIMEOUT}초)을 넘김")
            continue
        try:
            parts.append(read_multi_scan(report))
        except (OSError, ValueError):
            failed.append(f"{where}: 결과 파일을 읽지 못했다(종료 코드 {code})")
    if failed:
        # Part of the skills went unscanned, so no counts are kept: a partial merge would look complete.
        steps.append({"step": name, "result": "실패", "note": "; ".join(failed), "commands": commands})
        return scan
    scan.update(merge_skill_scans(parts), date=today)
    coverage = f", 범위 {scan['coverage']}%" if "coverage" in scan else ""
    folders = "" if root_skill else f", 검사한 폴더 {len(targets)}곳"
    steps.append({"step": name, "result": "실행함" if scan["complete"] == "예" else PARTIAL_STEP, "commands": commands,
                  "note": f"권고 {scan['recommendation']}, 실행 코드 CRITICAL {scan['code_critical']}, "
                          f"HIGH {scan['code_high']}{coverage}{folders}"
                          + ("" if scan["complete"] == "예" else " (부분 검사)")})
    return scan


def _deps_scan(root: Path, src: Path, run_dir: Path, steps: list[dict]) -> dict:
    """OSV-Scanner on the lockfiles. Exit 1 means vulnerabilities were found, 128 that there are no lockfiles."""
    name = "의존성 검사(OSV-Scanner)"
    unknown = {"applies": LICENSE_UNKNOWN}
    found = _locate(root, "osv-scanner")
    if found[0] is None:
        note = "저장소 안의 osv-scanner는 쓰지 않는다. 저장소 밖에 설치한다." if found[1] else NO_OSV
        steps.append({"step": name, "result": "건너뜀", "note": note})
        return unknown
    report = run_dir / "osv.json"
    code, record = _command([found[0], "scan", "source", "-r", str(src), "--no-ignore", "--format", "json"], run_dir, OSV_TIMEOUT,
                            stdout_path=report, env={**os.environ, "NO_COLOR": "1"})
    step = {"step": name, "commands": [record]}
    if code is None:
        steps.append({**step, "result": "실패", "note": f"시간 제한({OSV_TIMEOUT}초)을 넘김"})
        return unknown
    if code == 127:
        steps.append({**step, "result": "건너뜀", "note": "osv-scanner를 실행하지 못했다(종료 코드 127)"})
        return unknown
    if code == 128:
        steps.append({**step, "result": "실행함", "note": "lockfile이 없어 의존성 검사가 맞지 않는다"})
        return {"applies": "아니오", "tool": "OSV-Scanner", "lockfiles": 0, "vulns": 0, "high": 0, "critical": 0,
                "runtime_critical": 0, "unscored": 0, "top": []}
    try:
        if code not in (0, 1):
            raise ValueError(code)
        deps = read_osv(report, src=src)
    except (OSError, ValueError):
        steps.append({**step, "result": "실패", "note": f"결과 파일을 읽지 못했다(종료 코드 {code})"})
        return unknown
    if deps["applies"] == "아니오":
        note = "lockfile이 없어 의존성 검사가 맞지 않는다"
    else:
        note = (f"lockfile {deps['lockfiles']}개, 취약점 묶음 {deps['vulns']}개(HIGH 이상 {deps['high']}, "
                f"CRITICAL {deps['critical']}, 실행에 쓰는 의존성의 CRITICAL {deps['runtime_critical']}, "
                f"실행에 쓰는 의존성의 위험도가 아직 매겨지지 않은 묶음 {deps['unscored']})")
    steps.append({**step, "result": "실행함", "note": note})
    return deps


def _app_tags(path: Path) -> list[str]:
    """Application Inspector's unique tags that say the code talks to a network, an AI service or a cloud service."""
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    meta = data.get("metaData") if isinstance(data, dict) else None
    if not isinstance(meta, dict) or not isinstance(meta.get("uniqueTags", []), list):
        raise ValueError("Application Inspector 결과 형식이 아님")
    tags = {str(tag) for tag in meta.get("uniqueTags") or [] if str(tag).startswith(NET_TAG_PREFIXES)}
    return sorted(tags)[:MAX_NET_TAGS]


def _net_scan(root: Path, src: Path, run_dir: Path, steps: list[dict]) -> dict:
    """The built-in data-out check, then Application Inspector's tags when it is installed (optional)."""
    net = netcheck.scan_tree(src)
    shown = [f"{label} {', '.join(net[key][:5])}" for key, label in
             (("telemetry", "사용 통계"), ("model_hosts", "외부 모델 API"), ("model_sdks", "모델 SDK"),
              ("hosts", "외부 주소")) if net.get(key)]
    steps.append({"step": "외부 전송 확인(내장 점검)", "result": "실행함",
                  "note": f"파일 {net['files']}개, 신호 {net['signals']}개" + (f": {'; '.join(shown)}" if shown else "")
                  + (". 점검이 한도에서 멈췄으니 신호 0개가 반출이 없다는 증거가 아니다" if net.get("truncated") == "예" else "")})
    name = "분석기가 찾은 표시(Application Inspector)"
    exe = None
    for program in APPINSPECTOR_NAMES:
        exe = _find_exe(root, program)
        if exe:
            break
    if exe is None:
        steps.append({"step": name, "result": "건너뜀", "note": NO_APPINSPECTOR})
        net["tags"] = []   # only an absent tool or a successful run says "no tags"; a failed run leaves the key out
        return net
    report = run_dir / "appinspector.json"
    code, record = _command([exe, "analyze", "-s", str(src), "-f", "json", "-o", str(report), "-g",
                             APPINSPECTOR_IGNORE], run_dir, APPINSPECTOR_TIMEOUT)
    step = {"step": name, "commands": [record]}
    if code is None:
        steps.append({**step, "result": "실패", "note": f"시간 제한({APPINSPECTOR_TIMEOUT}초)을 넘김"})
        return net
    try:
        if code != 0:
            raise ValueError(code)
        net["tags"] = _app_tags(report)
    except (OSError, ValueError):
        why = "실행하지 못했다" if code == -1 else f"결과 파일을 읽지 못했다(종료 코드 {code})"
        steps.append({**step, "result": "실패", "note": why})
        return net
    steps.append({**step, "result": "실행함",
                  "note": f"분석기가 찾은 표시 {len(net['tags'])}개(목록은 근거 표에 있다)" if net["tags"] else "분석기가 찾은 표시 없음"})
    return net


GITHUB_LIMIT = threading.Event()  # set by the first 403/429 of a run; no more GitHub calls until the next run starts
LIMIT_TEXT = ("GitHub의 읽기 한도(로그인 없이 시간당 60번)에 걸려 이번 실행에서는 더 읽지 않는다. 한 시간쯤 뒤 다시 하거나 "
              "저장소 페이지에서 보관(Archived) 표시와 Security 탭의 보안 공지를 직접 보고 근거 폼에 적는다")
META_ON_NOTICE = ("자동 확인이 GitHub에서 보관 여부와 보안 공지를 읽는다. 로그인 없이는 시간당 60번까지라 카드가 30장쯤 넘으면 "
                  "나머지는 읽지 못하고, 한도에 걸리면 이번 실행에서는 더 읽지 않는다")
META_OFF_NOTICE = (f"{NETWORK_ENV}=1이 아니라 자동 확인이 GitHub의 보관 여부와 보안 공지를 읽지 못한다. "
                   "근거 폼에 손으로 적는다")


def _meta_reason(error: Exception) -> str:
    code = getattr(error, "code", None)  # urllib's HTTPError; its module is not imported here
    if isinstance(code, int):
        if code in (403, 429):
            return LIMIT_TEXT
        if code == 404:
            return "GitHub에서 저장소를 찾지 못했다(HTTP 404). 비공개이거나 이름이 바뀌었을 수 있다"
        return f"GitHub가 오류로 답했다(HTTP {code})"
    if isinstance(error, PermissionError):
        return str(error)
    if isinstance(error, (OSError, TimeoutError)):  # URLError and socket errors
        return "GitHub에 접속하지 못했다"
    return "GitHub의 답을 읽지 못했다(형식이 다르다)"


def read_github_meta(url: str, fetch: Callable[[str, dict], bytes], today: date | None = None) -> dict:
    """Whether the GitHub repository is archived and has security advisories without a fix, from the public API.

    Only the owner and name of a public repository are sent; no token is read. Never raises: a failure gives
    `{"meta_error": <plain reason>}` and no other key, so an old value cannot survive a new collection.
    After the first 403/429 (`GITHUB_LIMIT`) it makes no more calls until a run clears the flag. Advisories are
    read from the first 100 only; unfixed ones past the first page are not seen. An advisory is open only when none
    of its `vulnerabilities[]` names a patched version: a notice fixed in the current line but not in an old,
    abandoned line is fixed.
    """
    repo_url = github_repo(url)
    if repo_url is None:
        return {"meta_error": "카드 주소가 GitHub 저장소가 아니라 읽지 않았다"}
    if not network_allowed():
        return {"meta_error": f"외부 접속이 꺼져 있어 읽지 않았다({NETWORK_ENV}=1로 켠다)"}
    if GITHUB_LIMIT.is_set():
        return {"meta_error": LIMIT_TEXT}
    owner, name = repo_url.rsplit("/", 2)[-2:]
    api = f"https://api.github.com/repos/{owner}/{name}"
    headers = {"Accept": "application/vnd.github+json"}
    try:
        info = json.loads(fetch(api, headers))
        notices = json.loads(fetch(f"{api}/security-advisories?state=published&per_page=100", headers))
        if not isinstance(info, dict) or not isinstance(info.get("archived"), bool) or not isinstance(notices, list):
            raise ValueError("unexpected shape")
        unfixed = sum(1 for notice in notices if isinstance(notice, dict) and not any(
            isinstance(item, dict) and str(item.get("patched_versions") or "").strip()
            for item in notice.get("vulnerabilities") or []))
    except Exception as error:  # a failed read must never fail the collection
        if getattr(error, "code", None) in (403, 429):
            GITHUB_LIMIT.set()
        return {"meta_error": _meta_reason(error)}
    return {"archived": "예" if info["archived"] else "아니오", "advisories": "있음" if unfixed else "없음",
            "advisories_open": unfixed, "meta_source": "GitHub API", "meta_date": today or date.today()}


def _read_meta(url: str | None, today: date, steps: list[dict]) -> dict:
    """`read_github_meta` for the card's repository, recorded as a step; {} when the card is not on GitHub."""
    if url is None:
        return {}
    meta = read_github_meta(url, fetch_url, today)
    if "meta_error" in meta:
        steps.append({"step": "GitHub 보관·보안 공지", "result": "확인 못함", "note": meta["meta_error"]})
    else:
        steps.append({"step": "GitHub 보관·보안 공지", "result": "실행함",
                      "note": f"보관 {meta['archived']}, 고쳐지지 않은 보안 공지 {meta['advisories_open']}건"})
    return meta


def _collect(root: Path, card: dict, run_dir: Path, today: date, steps: list[dict]) -> dict:
    """Clone the card's GitHub repository and gather evidence: license, last commit, repository kind, a scan of its
    skill folders, its dependencies and signs of data leaving the machine. No LLM; a failed tool never fails the job.

    Every step gets `commands`: one {cmd, code, seconds, tail} record per program it ran.
    """
    try:
        return _gather(root, card, run_dir, today, steps)
    finally:
        for step in steps:
            step.setdefault("commands", [])


def _gather(root: Path, card: dict, run_dir: Path, today: date, steps: list[dict]) -> dict:
    repo: dict = {}
    src = None
    git = None
    url = github_repo(card["url"])
    if url is None:
        steps.append({"step": "저장소 받기", "result": "건너뜀",
                      "note": "카드 주소가 GitHub 저장소(https://github.com/<소유자>/<저장소>)가 아니다"})
    elif (found := _locate(root, "git"))[0] is None:
        steps.append({"step": "저장소 받기", "result": "실패",
                      "note": IN_REPO_GIT if found[1] else "git 명령을 찾지 못했다"})
    else:
        git = found[0]
        code, record = _command([git, "-c", "credential.helper=", "-c", "core.longpaths=true", "clone", "--depth", "1", "--quiet", url,
                                 str(run_dir / "src")], run_dir, CLONE_TIMEOUT, env={**os.environ, **GIT_ENV})
        if code == 0 and (run_dir / "src").is_dir():
            src = run_dir / "src"
            steps.append({"step": "저장소 받기", "result": "실행함", "note": url, "commands": [record]})
        else:
            why = f"시간 제한({CLONE_TIMEOUT}초)을 넘김" if code is None else f"git이 오류로 끝남(종료 코드 {code})"
            steps.append({"step": "저장소 받기", "result": "실패", "note": f"{url}: {why}", "commands": [record]})
    repo["collected"] = today
    repo.update(_read_meta(url, today, steps))
    if src is None:
        # Replace what an earlier run collected, with values no rule matches, so old evidence is not reused.
        for name in ("보안 검사(SkillSpector)", "의존성 검사(OSV-Scanner)", "외부 전송 확인(내장 점검)"):
            steps.append({"step": name, "result": "건너뜀", "note": "저장소를 받지 못해 검사하지 못했다"})
        return {"repo": {**repo, "license": LICENSE_UNKNOWN, "last_commit": LICENSE_UNKNOWN},
                "scan": {"applies": LICENSE_UNKNOWN}, "deps": {"applies": LICENSE_UNKNOWN},
                "net": {"checked": LICENSE_UNKNOWN}}
    kind, file = _license(src)
    if kind is None:
        steps.append({"step": "라이선스", "result": "확인 못함", "note": "LICENSE, COPYING 파일이 없다"})
    else:
        repo["license"] = kind
        steps.append({"step": "라이선스", "result": "실행함" if kind != LICENSE_UNKNOWN else "확인 못함",
                      "note": f"{kind} ({file})"})
    last, record = _last_commit(git, src, run_dir)
    if last is None:
        steps.append({"step": "마지막 커밋", "result": "확인 못함", "note": "git log를 읽지 못했다", "commands": [record]})
    else:
        repo["last_commit"] = last
        steps.append({"step": "마지막 커밋", "result": "실행함", "note": last.isoformat(), "commands": [record]})
    repo["kind"], repo["skills"] = repo_kind(src)
    steps.append({"step": "저장소 형태", "result": "실행함", "note": f"{repo['kind']}, SKILL.md {repo['skills']}개"})
    scan = _skill_scan(root, card, src, run_dir, today, steps)
    deps = _deps_scan(root, src, run_dir, steps)
    net = _net_scan(root, src, run_dir, steps)
    return {"repo": repo, "scan": scan, "deps": deps, "net": net}


def _set_answers(card_path: Path, answers: dict[str, str]) -> None:
    """Write answers into the card's `criteria:` block (only `모름` lines change, line endings kept).

    The card must still validate, or it is put back.
    """
    if not answers:
        return
    original = card_path.read_bytes()
    lines = original.decode("utf-8").splitlines(keepends=True)
    bodies = [line.rstrip("\r\n") for line in lines]
    end = bodies.index("---", 1)
    inside = False
    for index in range(1, end):
        body = bodies[index]
        if re.fullmatch(r"criteria:\s*", body):
            inside = True
            continue
        if inside and body and not body[0].isspace() and not body.startswith("#"):
            inside = False
        match = re.fullmatch(r"(\s+)(\w+):\s*(?:모름|\"모름\"|'모름')\s*(#.*)?", body) if inside else None
        if match and match.group(2) in answers:
            comment = f"  {match.group(3)}" if match.group(3) else ""
            lines[index] = (f"{match.group(1)}{match.group(2)}: {answers[match.group(2)]}{comment}"
                            + lines[index][len(body):])
    card_path.write_bytes("".join(lines).encode("utf-8"))
    try:
        _read_card(card_path)
    except Exception:
        card_path.write_bytes(original)
        raise ValueError("규칙이 정한 답을 넣은 카드가 검증을 통과하지 못함") from None


def _write_checked(card_path: Path, original: bytes, lines: list[str], what: str) -> None:
    """Write edited card lines; put the card back and raise ValueError when it no longer validates."""
    card_path.write_bytes("".join(lines).encode("utf-8"))
    try:
        _read_card(card_path)
    except Exception:
        card_path.write_bytes(original)
        raise ValueError(f"{what}을 넣은 카드가 검증을 통과하지 못함") from None


def _set_grounds(card_path: Path, fired: list[tuple[str, str, str, str]], source: str, today: date) -> None:
    """Rewrite the "판정과 근거" line of each question a rule answered: (question id, answer, rule id, reason).

    A missing line is added at the end of the section; a card without the section is left as it is.
    """
    if not fired:
        return
    original = card_path.read_bytes()
    lines = original.decode("utf-8").splitlines(keepends=True)
    bodies = [line.rstrip("\r\n") for line in lines]
    end = bodies.index("---", 1)
    if GROUNDS_HEADING not in bodies[end + 1:]:
        return
    start = bodies.index(GROUNDS_HEADING, end + 1) + 1
    stop = next((i for i in range(start, len(bodies)) if bodies[i].startswith("## ")), len(bodies))
    newline = "\r\n" if lines[0].endswith("\r\n") else "\n"
    text_of = {c["id"]: c["question"] for c in CRITERIA}
    for question, answer, rule_id, reason in fired:
        label = text_of[question]
        line = f"- {label}: {answer}. {reason.strip().rstrip('.')}. (자동 확인 규칙 {rule_id}, 근거 {source}, {today.isoformat()})"
        at = next((i for i in range(start, stop) if bodies[i].startswith(f"- {label}:")), None)
        if at is None:
            at = stop
            while at > start and not bodies[at - 1].strip():
                at -= 1
            if at > 0 and not lines[at - 1].endswith(("\n", "\r")):
                lines[at - 1] += newline
            lines.insert(at, line + newline)
            bodies.insert(at, line)
            stop += 1
        else:
            lines[at] = line + lines[at][len(bodies[at]):]
            bodies[at] = line
    _write_checked(card_path, original, lines, "규칙의 근거")


def _set_scan_line(card_path: Path, value: str) -> bool:
    """Set the front matter's one-line `scan:` value; False (card untouched) when it is not a plain one-line value."""
    original = card_path.read_bytes()
    lines = original.decode("utf-8").splitlines(keepends=True)
    bodies = [line.rstrip("\r\n") for line in lines]
    end = bodies.index("---", 1)
    found = [i for i in range(1, end) if re.match(r"scan\s*:", bodies[i])]
    if len(found) != 1:
        return False
    at = found[0]
    current = bodies[at].split(":", 1)[1].strip()
    plain = re.fullmatch(r"[^\s|>&*!'\"\[\]{}#%@`,?:-][^#\[\]{}]*", current) is not None
    if not plain or (at + 1 < end and bodies[at + 1][:1].isspace()):
        return False
    lines[at] = f"scan: {value}" + lines[at][len(bodies[at]):]
    _write_checked(card_path, original, lines, "검사 결과")
    return True


def _scan_text(scan: dict) -> str | None:
    """`<recommendation> (<score>점)` for a complete automatic scan, the card's `scan:` format; None otherwise."""
    score = scan.get("score")
    if scan.get("complete") != "예" or not scan.get("recommendation") or score is None:
        return None
    shown = int(score) if float(score).is_integer() else score
    return f"{scan['recommendation']} ({shown}점)"


def _warnings(evidence: dict) -> list[str]:
    scan = evidence.get("scan") if isinstance(evidence.get("scan"), dict) else {}
    out = []
    if isinstance(scan.get("dependency_critical"), int) and scan["dependency_critical"] > 0:
        out.append(f"의존성에 CRITICAL 지적 {scan['dependency_critical']}건이 있다. 개발용 lockfile에서 자주 나오니 "
                   "scan.json에서 실제로 설치되는 의존성인지 본다. 처음 규칙은 결격으로 보지 않는다.")
    if isinstance(scan.get("docs_high"), int) and scan["docs_high"] > 0:
        out.append(f"문서나 주석에 HIGH 이상 지적 {scan['docs_high']}건이 있다. 실행되지 않는 글이라 처음 규칙은 "
                   "결격으로 보지 않는다. 설치 안내에 위험한 명령이 있는지 본다.")
    return out


def _value(context: dict, field: str) -> object:
    node = context
    for part in field.split("."):
        if not isinstance(node, dict) or node.get(part) is None:
            return None
        node = node[part]
    return node


def _has(context: dict, field: str) -> bool:
    return _value(context, field) is not None


def _hints(rules: dict, outcome: dict, evidence: dict, card: dict) -> dict[str, list[str]]:
    """For each question the rules left open: the rules that could decide it and the evidence fields they lacked.

    A rule is listed when it would answer 예 or when one of its fields is missing; a partial scan is said so with
    its coverage.
    """
    context = rule_context(evidence, card)
    rule_of = {rule["id"]: rule for rule in rules["rules"]}
    scan = evidence.get("scan") if isinstance(evidence.get("scan"), dict) else {}
    # No clone: the repo and scan values are LICENSE_UNKNOWN placeholders, not evidence that did not match.
    unreached = scan.get("applies") == LICENSE_UNKNOWN
    hints: dict[str, list[str]] = {}
    for item in outcome["checked"]:
        question = item["question"]
        if question in outcome["answers"] or item["matched"]:
            continue
        rule = rule_of[item["id"]]
        absent = [field for field in item["failed"] if not _has(context, field)]
        unknown = [field for field in item["failed"] if field not in absent
                   and field.split(".")[0] in ("repo", "scan", "deps", "net") and _value(context, field) == LICENSE_UNKNOWN]
        if rule["answer"] != "예" and not absent and not unknown:
            continue
        parts = []
        if absent:
            parts.append("없는 근거 " + ", ".join(absent))
        if unknown:
            parts.append(("저장소를 받지 못해 확인 못한 근거 " if unreached else "확인 못한 근거 ") + ", ".join(unknown))
        failed = [field for field in item["failed"] if field not in absent and field not in unknown]
        if failed:
            parts.append("맞지 않은 근거 " + ", ".join(failed))
        text = f"{item['id']}({rule['answer']}): {'; '.join(parts)}" + (f" - {rule['missing']}" if rule.get("missing") else "")
        hints.setdefault(question, []).append(text)
    if "clean" in hints and scan.get("applies") == "예" and "complete" not in scan:
        hints["clean"].insert(0, "보안 검사(SkillSpector)가 필요한 항목인데 끝까지 한 검사 결과가 없다. "
                                 "다른 곳에서 한 보안 검사 결과가 있으면 근거 폼에 적는다.")
    flagged = sum(scan[key] for key in ("code_critical", "code_high") if isinstance(scan.get(key), int))
    if "clean" in hints and flagged > 0:
        top = "; ".join(str(item) for item in scan.get("top") or [])
        hints["clean"].insert(0, f"보안 검사 지적 {flagged}건을 사람이 읽고 근거 폼의 '보안 검토(사람)'에 적는다(scan.top)"
                                 + (f": {top}" if top else "") + ". 정적 검사의 오탐일 수 있어 자동 규칙이 아니오로 정하지 않는다. "
                                 "문제없다고 보면 근거 폼의 '보안 검토(사람)'를 예로, 실제 문제면 아니오로 적는다.")
    deps = evidence.get("deps") if isinstance(evidence.get("deps"), dict) else {}
    if "clean" in hints and isinstance(deps.get("runtime_critical"), int) and deps["runtime_critical"] > 0:
        top = ", ".join(str(item) for item in deps.get("top") or [])
        hints["clean"].insert(0, f"의존성 검사에서 실행에 쓰는 의존성의 CRITICAL 취약점 {deps['runtime_critical']}건을 "
                                 f"찾아 자동 규칙이 정하지 않는다({top}). lockfile은 설치할 버전과 다를 수 있으니 "
                                 "고쳐진 버전인지 보고 근거 폼의 보안 공지에 적는다.")
    if "clean" in hints and isinstance(deps.get("unscored"), int) and deps["unscored"] > 0:
        hints["clean"].insert(0, f"의존성 검사에서 실행에 쓰는 의존성의 위험도가 아직 매겨지지 않은 취약점 {deps['unscored']}건을 찾아 "
                                 "자동 규칙이 정하지 않는다. 심각도를 보고 근거 폼의 보안 공지에 적는다.")
    net =evidence.get("net") if isinstance(evidence.get("net"), dict) else {}
    if "data" in hints and net.get("checked") == "예" and (net.get("signals") or net.get("tags")):
        found = [f"{label} {', '.join(str(v) for v in net.get(key) or [])}"
                 for key, label in (("telemetry", "사용 통계"), ("model_hosts", "외부 모델 API"), ("model_sdks", "모델 SDK"),
                                    ("hosts", "외부 주소"), ("tags", "분석기가 찾은 표시"), ("opt_out", "끄는 방법"))
                 if net.get(key)]
        hints["data"].insert(0, "코드에서 밖으로 나가는 신호를 찾아 자동 규칙이 정하지 않는다: " + "; ".join(found)
                                + ". 사내 자료가 실제로 나가는지 보고 근거 폼의 사내 자료 반출에 적는다.")
    if "clean" in hints and scan.get("complete") == "아니오":
        covered = f"범위 {scan['coverage']}%" if scan.get("coverage") is not None else "범위 모름"
        hints["clean"].insert(0, f"보안 검사가 일부만 봤다({covered}). 직접 읽을 것: {_unseen(scan)}과 {safety.plain('scan.top')}. "
                                 f"문제없으면 근거 폼의 '{safety.plain('operator.scan_reviewed')}'에 예를 적는다. "
                                 "그 대신 다른 곳에서 한 보안 검사 결과를 근거 폼에 적어도 된다.")
    return hints


def _collect_into(root: Path, card: dict, run_dir: Path, today: date, steps: list[dict], notes: list[str]) -> dict:
    """Collect one card's evidence in its own run folder (tools write only there), then delete the clone."""
    try:
        return _collect(root, card, run_dir, today, steps)
    finally:
        if (run_dir / "src").exists() and not _remove_tree(run_dir / "src"):
            notes.append(f"받은 저장소({_rel(root, run_dir / 'src')})를 지우지 못했다. 직접 지운다.")


def _outside_paths(root: Path, before: dict, after: dict, allowed: tuple[str, ...] = ()) -> list[str]:
    """Changed paths outside issues/, radar.yaml, RADAR.md (and `allowed`)."""
    return [rel for rel in _changed_outside(root, before, after)
            if not rel.startswith("issues/") and rel not in ("radar.yaml", "RADAR.md", *allowed)]


def _decide(root: Path, card_path: Path, card: dict, rules: dict, auto: dict, today: date, now: datetime | None,
            notes: list[str], progress, stage: list[int]) -> tuple[dict, dict, dict]:
    """Write the evidence, answer the open questions by the rules, write the card, judge its week.

    (evidence, outcome, card after). `stage[0]` follows RULE_STAGES so the caller can mark the failed one.
    """
    week, _ = _card_ref(root, card_path)
    target = evidence_path(root, card_path)
    write_evidence(target, auto)
    evidence = read_evidence(target)
    progress(1, "ok")
    stage[0] = 2
    progress(2, "run")
    outcome = evaluate(rules, evidence, card, today)
    _set_answers(card_path, {question: answer for question, (answer, _, _) in outcome["answers"].items()})
    answered = _read_card(card_path)["criteria"]
    _set_grounds(card_path, [(q, a, rid, why) for q, (a, rid, why) in outcome["answers"].items()
                             if answered.get(q) != card["criteria"].get(q)], _rel(root, target), today)
    scan_text = _scan_text(evidence.get("scan") if isinstance(evidence.get("scan"), dict) else {})
    scan_set = scan_text is not None and scan_text != card["scan"] and _set_scan_line(card_path, scan_text)
    if scan_text is not None and scan_text != card["scan"] and not scan_set:
        notes.append(f"카드 머리말의 scan 줄이 한 줄 값이 아니라 고치지 않았다. 검사 결과({scan_text})를 직접 적는다.")
    changed = _read_card(card_path)
    progress(2, "ok")
    stage[0] = 3
    if outcome["answers"] or scan_set:
        progress(3, "run")
        _apply_week(root, week, now)
        progress(3, "ok")
    else:
        progress(3, "skip")
    return evidence, outcome, changed


def _rules_result(root: Path, card: dict, before: str, rules: dict, evidence: dict, outcome: dict, changed: dict,
                  steps: list[dict], notes: list[str]) -> dict:
    answer_of = {rule["id"]: rule["answer"] for rule in rules["rules"]}
    after = _entry_verdict(root, card["title"]) or changed["verdict"]
    answers = _changed_answers(card["criteria"], changed["criteria"])
    if after != before:
        message = f"판정이 {before}에서 {after}(으)로 바뀌었다"
    elif answers:
        message = "규칙이 답을 정했지만 판정은 그대로다"
    else:
        message = "규칙이 정한 답이 없다. 부족한 근거를 채운 뒤 다시 확인한다"
    return {"ok": True, "steps": steps, "before": before, "after": after, "message": message, "outside": [],
            "restored": [], "answers": answers, "todo": [REASON_TODO] if answers else [],
            "rules": {"label": f"{RULES_FILE} v{rules['version']}",
                      "checked": [{**item, "answer": answer_of.get(item["id"], "")} for item in outcome["checked"]],
                      "missing": _hints(rules, outcome, evidence, card),
                      "fired": [{"question": q, "answer": a, "id": rid, "reason": why}
                                for q, (a, rid, why) in outcome["answers"].items()]},
            "warnings": _warnings(evidence) + notes, "evidence": evidence,
            "criteria": dict(changed["criteria"]), "url": card.get("url") or ""}


def _error_text(error: Exception) -> str:
    lines = str(error).splitlines()
    return lines[0] if lines and isinstance(error, ValueError) else f"예상하지 못한 오류: {type(error).__name__}"


def run_rules(root: Path, card_path: Path, rules: dict, run_dir: Path, now: datetime | None = None,
              progress=_no_progress) -> dict:
    """Collect evidence for one card, answer its open questions by the rules, write the card and judge its week.

    issues/, radar.yaml and RADAR.md (the evidence file too) are restored on failure. A change the tools made
    elsewhere in the checkout, or a new commit, fails the job and is listed in `outside`, as in `run_promote`.
    `progress` follows RULE_STAGES.
    """
    progress(0, "run")
    GITHUB_LIMIT.clear()  # a new run: a limit hit earlier may be over
    root = root.resolve()
    card_path = card_path.resolve()
    _card_ref(root, card_path)
    card = _read_card(card_path)
    before = _entry_verdict(root, card["title"]) or card["verdict"]
    today = (now or datetime.now().astimezone()).date()
    run_dir = run_dir.resolve()  # the tools run inside it, so a relative path would point elsewhere
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "run.log").write_bytes(b"")
    saved = _guarded(root)
    tree = _tree_state(root)
    steps: list[dict] = []
    outside: list[str] = []
    notes: list[str] = []
    progress(0, "ok")
    stage = [1]
    progress(1, "run")
    try:
        auto = _collect_into(root, card, run_dir, today, steps, notes)
        if tree is not None:
            after_tree = _tree_state(root)
            if after_tree is None:
                raise ValueError("근거 수집 뒤에 git 상태를 읽지 못함")
            outside = _outside_paths(root, tree, after_tree)
            if after_tree["head"] != tree["head"]:
                raise ValueError("근거 수집 중에 커밋이 생김: git으로 되돌려야 함")
            if outside:
                raise ValueError("근거 수집 중에 다른 파일이 바뀜: " + ", ".join(outside))
        evidence, outcome, changed = _decide(root, card_path, card, rules, auto, today, now, notes, progress, stage)
    except Exception as error:
        progress(stage[0], "fail")
        restored = _restore(root, saved)
        return {**_fail(before, steps, _error_text(error), outside, restored), "warnings": notes}
    return _rules_result(root, card, before, rules, evidence, outcome, changed, steps, notes)


# ---- check-all: the rule check over every GitHub card ----

MAX_JOBS = 8
MAX_EXPLICIT_JOBS = 16  # an explicit --jobs may go above the default cap, but not past this
RUN_LOCK = "admin-runs/.lock"  # shared by check-all and the operator page's jobs
LOCK_STALE_SECONDS = 6 * 3600
LOCK_BUSY = ("다른 작업이 돌고 있음: 운영자 화면의 작업이나 다른 ax-radar check-all이 admin-runs/.lock을 쥐고 있다. "
             "끝난 뒤 다시 한다(6시간이 지난 잠금은 넘겨받는다)")
RUNS_LOG = "data/runs.jsonl"  # judge appends here; it is the one file outside issues/ that applying may change


def default_jobs() -> int:
    """Collections at once by default: one less than the CPUs, at least 1 and at most MAX_JOBS."""
    return min(MAX_JOBS, max(1, (os.cpu_count() or 1) - 1))


def take_run_lock(root: Path, owner: str) -> Path | None:
    """Create admin-runs/.lock exclusively and return its path, or None while another run holds it.

    A lock older than LOCK_STALE_SECONDS is taken over (its run is taken to have died without releasing it).
    """
    path = Path(root) / RUN_LOCK
    for _ in range(3):
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            with open(path, "x", encoding="utf-8") as handle:
                handle.write(f"{owner} {datetime.now().astimezone().isoformat()}\n")
            return path
        except FileNotFoundError:
            continue  # admin-runs/ was removed by a run releasing its lock: make it again
        except FileExistsError:
            try:
                age = time.time() - path.stat().st_mtime
            except OSError:
                continue  # released in the meantime
            if age < LOCK_STALE_SECONDS:
                return None
            try:
                path.unlink()
            except OSError:
                pass
    return None


def release_run_lock(path: Path | None) -> None:
    if path is not None:
        try:
            path.unlink()
            path.parent.rmdir()  # leave no admin-runs/ behind when the lock was all it held
        except OSError:
            pass


def _is_ai_research(root: Path, title: str) -> bool:
    """The same check as the operator page: only AI-judged research entries go through the rules."""
    entry = _entry(root, title)
    return entry is not None and entry["verdict"] == "연구" and entry["judged_by"] == "AI"


def _check_targets(root: Path, only: list[str] | None) -> list[dict]:
    """Every card whose URL points into a GitHub repository, by week then file; `only` keeps slugs or week/slugs."""
    targets = []
    issues = root / "issues"
    for week_dir in sorted(issues.iterdir()) if issues.is_dir() else []:
        if not WEEK_NAME.fullmatch(week_dir.name) or not (week_dir / "cards").is_dir():
            continue
        for card in read_cards(week_dir / "cards"):
            if github_repo(card["url"]) is None:
                continue
            slug = Path(card["file"]).stem
            targets.append({"week": week_dir.name, "file": card["file"], "slug": slug, "title": card["title"],
                            "path": week_dir / "cards" / card["file"], "card": card,
                            "mode": "rules" if _is_ai_research(root, card["title"]) else "evidence"})
    if only:
        wanted = set(only)
        unknown = sorted(name for name in wanted
                         if not any(name in (t["slug"], f"{t['week']}/{t['slug']}") for t in targets))
        if unknown:
            raise ValueError("--only에 맞는 GitHub 카드가 없음: " + ", ".join(unknown))
        targets = [t for t in targets if t["slug"] in wanted or f"{t['week']}/{t['slug']}" in wanted]
    return targets


def _gather_one(root: Path, card: dict, run_dir: Path, today: date) -> dict:
    """One card's collection, run in a worker thread; it writes only into its own run folder."""
    started = time.monotonic()
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "run.log").write_bytes(b"")
    steps: list[dict] = []
    notes: list[str] = []
    auto = _collect_into(root, card, run_dir, today, steps, notes)
    return {"auto": auto, "steps": steps, "notes": notes, "seconds": round(time.monotonic() - started, 2)}


def _apply_one(root: Path, item: dict, collected: dict, rules: dict | None, today: date, now: datetime | None) -> dict:
    """Apply one card's collected evidence in the main thread, guarded like the operator page.

    Only this card's changes are put back on failure: the snapshot is taken just before it.
    """
    saved = _guarded(root)
    tree = _tree_state(root)
    steps, notes = collected["steps"], list(collected["notes"])
    outside: list[str] = []
    before = item["card"]["verdict"]
    try:
        card = _read_card(item["path"])
        before = _entry_verdict(root, card["title"]) or card["verdict"]
        if item["mode"] == "rules" and rules is not None and _is_ai_research(root, card["title"]):
            evidence, outcome, changed = _decide(root, item["path"], card, rules, collected["auto"], today, now, notes,
                                                 _no_progress, [1])
            result = {**_rules_result(root, card, before, rules, evidence, outcome, changed, steps, notes),
                      "mode": "rules"}
        else:
            write_evidence(evidence_path(root, item["path"]), collected["auto"])
            message = "근거 파일만 썼다. 답과 판정은 그대로다"
            scan_text = _scan_text(collected["auto"].get("scan") if isinstance(collected["auto"].get("scan"), dict) else {})
            if scan_text is not None and scan_text != card["scan"]:
                if _set_scan_line(item["path"], scan_text):
                    _apply_week(root, _card_ref(root, item["path"])[0], now)
                    message = f"근거 파일을 쓰고 카드의 scan 줄을 고쳤다({scan_text}). 답과 판정은 그대로다"
                else:
                    notes.append(f"카드 머리말의 scan 줄이 한 줄 값이 아니라 고치지 않았다. 검사 결과({scan_text})를 직접 적는다.")
            result = {"ok": True, "mode": "evidence", "steps": steps, "before": before, "after": before,
                      "message": message, "outside": [], "restored": [],
                      "answers": [], "warnings": notes}
        if tree is not None:
            after_tree = _tree_state(root)
            if after_tree is None:
                raise ValueError("적용 뒤에 git 상태를 읽지 못함")
            outside = _outside_paths(root, tree, after_tree, (RUNS_LOG,))
            if after_tree["head"] != tree["head"]:
                raise ValueError("적용 중에 커밋이 생김: git으로 되돌려야 함")
            if outside:
                raise ValueError("적용 중에 다른 파일이 바뀜: " + ", ".join(outside))
    except Exception as error:
        restored = _restore(root, saved)
        return {**_fail(before, steps, _error_text(error), outside, restored), "warnings": notes, "mode": item["mode"]}
    return result


def _card_line(item: dict, result: dict) -> str:
    """`<week>/<slug>: <result>` in Korean, one line."""
    if not result["ok"]:
        text = f"실패, {result['message']}"
        if result.get("restored"):
            text += f" (되돌린 파일 {len(result['restored'])}개)"
    elif result["mode"] == "rules":
        text = f"규칙 확인, {result['message']}"
        if result["answers"]:
            text += f" ({'; '.join(result['answers'])})"
    else:
        text = f"근거만 수집, {result['message']}"
    return f"{item['week']}/{item['slug']}: {text}"


def _run_folder(root: Path, now: datetime) -> Path:
    base = root / "admin-runs" / f"check-all-{now.strftime('%Y%m%d-%H%M%S')}"
    folder, number = base, 1
    while True:
        try:
            folder.mkdir(parents=True)
            return folder
        except FileExistsError:
            number += 1
            folder = base.with_name(f"{base.name}-{number}")


def _dump_json(path: Path, data: object) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8")


def run_check_all(root: Path, jobs: int, now: datetime | None, out=print, only: list[str] | None = None) -> dict:
    """The rule check over every GitHub card: AI-judged research cards get the full rule flow, the others only
    their evidence file (answers, verdicts and cards unchanged).

    Collection (clone, tools, built-in check) runs `jobs` at a time in threads, each in its own folder under
    admin-runs/check-all-<stamp>/; applying runs one card at a time here. A change outside issues/, radar.yaml and
    RADAR.md during collection fails every collected card (any could have made it); a failure or an outside change
    while applying fails and restores only that card. `out` gets one Korean line per card and a total; the summary
    is written to summary.json in the run folder and returned. The run holds admin-runs/.lock, so it refuses to
    start (ValueError) while an operator page job or another check-all runs.
    """
    if not 1 <= jobs <= MAX_EXPLICIT_JOBS:
        raise ValueError(f"--jobs는 1에서 {MAX_EXPLICIT_JOBS} 사이여야 함")
    lock = take_run_lock(root, "check-all")
    if lock is None:
        raise ValueError(LOCK_BUSY)
    try:
        return _check_all(root, jobs, now, out, only)
    finally:
        release_run_lock(lock)


def _check_all(root: Path, jobs: int, now: datetime | None, out, only: list[str] | None) -> dict:
    started = time.monotonic()
    root = root.resolve()
    now = now or datetime.now().astimezone()
    today = now.date()
    targets = _check_targets(root, only)
    rules = None
    if any(item["mode"] == "rules" for item in targets):
        try:
            rules = load_rules(root / RULES_FILE)
        except RulesError as error:
            raise ValueError(f"규칙 파일 오류({RULES_FILE}): {error}") from None
    folder = _run_folder(root, now)
    for item in targets:
        item["run_dir"] = folder / f"{item['week']}-{item['slug']}"
    GITHUB_LIMIT.clear()
    out(META_ON_NOTICE if network_allowed() else META_OFF_NOTICE)
    out(f"전수 검사: GitHub 카드 {len(targets)}장(규칙 {sum(t['mode'] == 'rules' for t in targets)}, "
        f"근거만 {sum(t['mode'] == 'evidence' for t in targets)}), 동시 수집 {jobs}개")
    saved = _guarded(root)
    tree = _tree_state(root)
    collected: dict[str, dict | Exception] = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as pool:
        futures = {pool.submit(_gather_one, root, item["card"], item["run_dir"], today): item for item in targets}
        for done, future in enumerate(concurrent.futures.as_completed(futures), 1):
            item = futures[future]
            try:
                collected[item["run_dir"].name] = future.result()
                note = f"{collected[item['run_dir'].name]['seconds']}초"
            except Exception as error:  # one card's collection must not stop the others
                collected[item["run_dir"].name] = error
                note = "오류"
            out(f"  수집 {done}/{len(targets)}: {item['week']}/{item['slug']} ({note})")
    # The tools ran at the same time, so a change outside cannot be pinned on one card: every card fails.
    problem, outside = None, []
    if tree is not None:
        after_tree = _tree_state(root)
        if after_tree is None:
            problem = "근거 수집 뒤에 git 상태를 읽지 못함"
        else:
            outside = _outside_paths(root, tree, after_tree)
            if after_tree["head"] != tree["head"]:
                problem = "근거 수집 중에 커밋이 생김: git으로 되돌려야 함"
    current = _guarded(root)
    outside = sorted(set(outside) | {rel for rel in saved.keys() | current.keys() if saved.get(rel) != current.get(rel)})
    if outside and problem is None:
        problem = "근거 수집 중에 다른 파일이 바뀜: " + ", ".join(outside)
    restored = _restore(root, saved) if problem else []
    cards = []
    for item in targets:
        gathered = collected.get(item["run_dir"].name)
        verdict = _entry_verdict(root, item["title"]) or item["card"]["verdict"]
        if problem is not None:
            steps = gathered["steps"] if isinstance(gathered, dict) else []
            result = {**_fail(verdict, steps, problem, outside, restored), "mode": item["mode"], "warnings": []}
        elif isinstance(gathered, Exception):
            result = {**_fail(verdict, [], _error_text(gathered)), "mode": item["mode"], "warnings": []}
        else:
            result = _apply_one(root, item, gathered, rules, today, now)
        _dump_json(item["run_dir"] / "result.json", result)
        out(_card_line(item, result))
        cards.append({"week": item["week"], "file": item["file"], "slug": item["slug"], "title": item["title"],
                      "mode": item["mode"], "ok": result["ok"], "message": result["message"],
                      "before": result["before"], "after": result["after"], "answers": result["answers"],
                      "outside": result["outside"], "restored": result["restored"],
                      "warnings": result.get("warnings", []), "run_dir": _rel(root, item["run_dir"]),
                      "collect_seconds": gathered["seconds"] if isinstance(gathered, dict) else None})
    ok = sum(card["ok"] for card in cards)
    total = {"cards": len(cards), "rules": sum(card["mode"] == "rules" for card in cards),
             "evidence": sum(card["mode"] == "evidence" for card in cards), "ok": ok, "failed": len(cards) - ok,
             "changed": sum(card["ok"] and card["after"] != card["before"] for card in cards)}
    seconds = round(time.monotonic() - started, 1)
    summary = {"started": now.isoformat(), "seconds": seconds, "jobs": jobs,
               "rules": f"{RULES_FILE} v{rules['version']}" if rules else None, "cards": cards, "total": total}
    _dump_json(folder / "summary.json", summary)
    out(f"합계: 카드 {total['cards']}장, 성공 {total['ok']}, 실패 {total['failed']}, 판정 바뀜 {total['changed']}, "
        f"{seconds}초. 요약: {_rel(root, folder / 'summary.json')}")
    return summary


class Jobs:
    """One job at a time; each runs in its own thread."""

    def __init__(self, root: Path | None = None) -> None:
        self.lock = threading.Lock()
        self.items: list[dict] = []
        self.root = root  # when given, a job also holds admin-runs/.lock so check-all cannot run beside it

    def running(self) -> dict | None:
        return next((job for job in self.items if job["status"] == "running"), None)

    def get(self, job_id: str) -> dict | None:
        return next((job for job in self.items if job["id"] == job_id), None)

    def start(self, prepare, work) -> tuple[dict | None, str]:
        """Start `work(job_id, progress)` unless a job runs.

        `prepare()` runs under the lock and returns the job's fields (at least `title`) or raises ValueError. Each
        stage of STAGES keeps its status and duration in the job; `progress(stage, status)` updates them.
        """
        with self.lock:
            if self.running() is not None:
                return None, "busy"
            try:
                fields = prepare()
            except ValueError as error:
                return None, str(error).splitlines()[0] if str(error) else "잘못된 요청"
            run_lock = take_run_lock(self.root, "admin") if self.root is not None else None
            if self.root is not None and run_lock is None:
                return None, "locked"
            names = fields.pop("stage_names", STAGES)
            job = {**fields, "id": f"{time.strftime('%Y%m%d-%H%M%S')}-{secrets.token_hex(2)}", "status": "running",
                   "result": None, "started": time.time(),
                   "stages": [{"name": name, "status": "wait", "since": None, "seconds": None} for name in names]}
            self.items.append(job)

        def progress(index: int, status: str) -> None:
            stage = job["stages"][index]
            clock = time.monotonic()
            if status == "run" or stage["since"] is None:
                stage["since"] = clock
            if status != "run" and stage["seconds"] is None:
                stage["seconds"] = clock - stage["since"]
            stage["status"] = status

        def target() -> None:
            try:
                result = work(job["id"], progress)
            except Exception as error:
                lines = str(error).strip().splitlines()
                result = _fail("", [], lines[0] if lines else type(error).__name__)
            finally:
                release_run_lock(run_lock)
            stages = job["stages"][:-1]
            if not result["ok"] and not any(s["status"] == "fail" for s in stages):
                first = next((i for i, s in enumerate(stages) if s["status"] in ("wait", "run")), 0)
                progress(first, "fail")
            for index, stage in enumerate(stages):
                if stage["status"] == "run":
                    progress(index, "ok" if result["ok"] else "fail")
                elif stage["status"] == "wait":
                    progress(index, "skip")
            progress(len(job["stages"]) - 1, "run")
            job["result"] = result
            progress(len(job["stages"]) - 1, "ok")
            job["status"] = "done"

        threading.Thread(target=target, daemon=True).start()
        return job, ""


# ---- pages ----

def _e(value: object) -> str:
    return html.escape(str(value), quote=True)


# The reader page's palette and shell (ax_radar/site.py), copied so the two pages look alike without sharing code.
STYLE = """\
:root {
  color-scheme: light dark;
  --page: #f2f4f7; --surface: #ffffff; --ink: #17202e; --sub: #465264; --muted: #5f6b7c;
  --line: #e3e7ed; --line-strong: #cbd3de;
  --link: #1b5fd1; --accent: #2f6fed; --accent-ink: #ffffff; --accent-soft: #edf3ff; --accent-line: #c9d9f8;
  --chip: #eef1f5; --chip-ink: #3c4758; --hover: #f6f8fb;
  --hero-a: #0a1a3c; --hero-b: #12306f; --hero-sub: #c9d6f2;
  --shadow-1: 0 1px 2px rgba(16, 24, 40, 0.05), 0 2px 8px rgba(16, 24, 40, 0.06);
  --ok-bg: #e3f6ec; --ok-ink: #0a6b3d; --ok-mark: #12a05c;
  --fail-bg: #ffe9ea; --fail-ink: #b3202c; --fail-mark: #e5484d;
  --warn-bg: #fff3d6; --warn-ink: #8a4b00; --warn-mark: #c27a00;
  --채택-bg: #e3f6ec; --채택-ink: #0a6b3d; --채택-mark: #12a05c;
  --시범-bg: #e7f0ff; --시범-ink: #1750c4; --시범-mark: #2f6fed;
  --연구-bg: #fff3d6; --연구-ink: #8a4b00; --연구-mark: #c27a00;
  --참고-bg: #eef0f3; --참고-ink: #465161; --참고-mark: #7b8798;
  --보류-bg: #ffe9ea; --보류-ink: #b3202c; --보류-mark: #e5484d;
  --status-ok-bg: #e3f6ec; --status-ok-ink: #0a6b3d; --status-read-bg: #fdece9; --status-read-ink: #a8231a;
  --status-unknown-bg: #fff3d6; --status-unknown-ink: #8a4b00; --status-na-bg: #eef0f3; --status-na-ink: #465161;
  --measure: 40em; --leading: 1.7; --space-section: 1.75rem;
  --text-title: 1.375rem; --text-subtitle: 1.0625rem; --text-body: 1rem; --text-aux: 0.875rem;
}
@media (prefers-color-scheme: dark) {
  :root {
    --page: #0e1116; --surface: #171b23; --ink: #e8ecf2; --sub: #b4bdca; --muted: #98a3b3;
    --line: #2a303b; --line-strong: #3d4553;
    --link: #8ab4ff; --accent: #5b93ff; --accent-ink: #0b1220; --accent-soft: #162441; --accent-line: #27407a;
    --chip: #232936; --chip-ink: #c3cbd8; --hover: #1c212b;
    --hero-a: #071127; --hero-b: #0e2658;
    --shadow-1: 0 1px 2px rgba(0, 0, 0, 0.4);
    --ok-bg: #12301f; --ok-ink: #5fdc98; --ok-mark: #34c77b;
    --fail-bg: #421a1d; --fail-ink: #ff9aa0; --fail-mark: #f2686d;
    --warn-bg: #3a2a08; --warn-ink: #f5c451; --warn-mark: #f0b429;
    --채택-bg: #12301f; --채택-ink: #5fdc98; --채택-mark: #34c77b;
    --시범-bg: #14274d; --시범-ink: #8ab4ff; --시범-mark: #5b93ff;
    --연구-bg: #3a2a08; --연구-ink: #f5c451; --연구-mark: #f0b429;
    --참고-bg: #262b34; --참고-ink: #b6bfcc; --참고-mark: #8793a3;
    --보류-bg: #421a1d; --보류-ink: #ff9aa0; --보류-mark: #f2686d;
    --status-ok-bg: #12301f; --status-ok-ink: #5fdc98; --status-read-bg: #44201b; --status-read-ink: #ffa294;
    --status-unknown-bg: #3a2a08; --status-unknown-ink: #f5c451; --status-na-bg: #262b34; --status-na-ink: #b6bfcc;
  }
}
.v-채택 { --v-bg: var(--채택-bg); --v-ink: var(--채택-ink); --v-mark: var(--채택-mark); }
.v-시범 { --v-bg: var(--시범-bg); --v-ink: var(--시범-ink); --v-mark: var(--시범-mark); }
.v-연구 { --v-bg: var(--연구-bg); --v-ink: var(--연구-ink); --v-mark: var(--연구-mark); }
.v-참고 { --v-bg: var(--참고-bg); --v-ink: var(--참고-ink); --v-mark: var(--참고-mark); }
.v-보류 { --v-bg: var(--보류-bg); --v-ink: var(--보류-ink); --v-mark: var(--보류-mark); }
* { box-sizing: border-box; }
body {
  margin: 0; background: var(--page); color: var(--ink);
  font-family: "Pretendard Variable", Pretendard, system-ui, -apple-system, "Segoe UI", "Apple SD Gothic Neo",
    "Malgun Gothic", "Noto Sans KR", sans-serif;
  font-size: 1rem; line-height: 1.65; word-break: keep-all; overflow-wrap: break-word;
}
h1, h2, h3, h4 { margin: 0; line-height: 1.3; }
p { margin: 0.25rem 0; }
ul, ol, dl, dd { margin: 0; padding: 0; }
a { color: var(--link); text-underline-offset: 0.2em; overflow-wrap: anywhere; }
button, input { font: inherit; color: inherit; }
:focus-visible { outline: 3px solid var(--accent); outline-offset: 2px; }

/* shell: the reader page's blueprint side nav */
.app { display: grid; grid-template-columns: 15rem minmax(0, 1fr); min-height: 100vh; }
.side {
  position: sticky; top: 0; align-self: start; height: 100vh; overflow-y: auto; display: flex; flex-direction: column; gap: 1.5rem;
  padding: 1.25rem 0.75rem 1rem; color: #ffffff;
  background:
    linear-gradient(rgba(255, 255, 255, 0.07) 1px, transparent 1px) 0 -1px / 100% 140px,
    linear-gradient(90deg, rgba(255, 255, 255, 0.07) 1px, transparent 1px) -1px 0 / 140px 100%,
    linear-gradient(rgba(255, 255, 255, 0.035) 1px, transparent 1px) 0 -1px / 100% 28px,
    linear-gradient(90deg, rgba(255, 255, 255, 0.035) 1px, transparent 1px) -1px 0 / 28px 100%,
    linear-gradient(170deg, var(--hero-a) 0%, var(--hero-b) 100%);
}
.side :focus-visible { outline-color: #ffffff; }
.brand { display: flex; align-items: center; gap: 0.625rem; padding: 0.125rem 0.625rem; }
.brand h1 { font-size: 1.125rem; font-weight: 800; }
.brand span { display: block; color: var(--hero-sub); font-size: 0.8125rem; font-weight: 600; }
.mark { width: 1.75rem; height: 1.75rem; flex: none; }
.nav-list { list-style: none; display: grid; gap: 0.125rem; }
.nav-link {
  display: flex; align-items: center; gap: 0.6875rem; min-height: 2.5rem; padding: 0.375rem 0.625rem; border-radius: 10px;
  color: #dbe5fa; font-size: 0.9375rem; font-weight: 600; text-decoration: none;
}
.nav-link:hover { background: rgba(255, 255, 255, 0.08); color: #ffffff; }
.nav-link[aria-current="page"] { background: rgba(255, 255, 255, 0.16); color: #ffffff; box-shadow: inset 3px 0 0 #8fbcff; }
.nav-count {
  margin-left: auto; min-width: 1.5rem; padding: 0 0.4375rem; border-radius: 999px; background: rgba(255, 255, 255, 0.12);
  font-size: 0.75rem; font-weight: 700; line-height: 1.375rem; text-align: center; font-variant-numeric: tabular-nums;
}
.side-foot { margin-top: auto; padding: 0.875rem 0.625rem 0; border-top: 1px solid rgba(255, 255, 255, 0.14); color: var(--hero-sub); font-size: 0.8125rem; }
.side-foot code { color: #ffffff; background: rgba(255, 255, 255, 0.12); overflow-wrap: anywhere; }
.content { width: 100%; max-width: 72rem; margin: 0 auto; padding: 1.75rem 2rem 4rem; }
main > section + section { margin-top: 3rem; }
.js main > section[data-route] { margin-top: 0; }
h2 { font-size: 1.625rem; font-weight: 800; letter-spacing: -0.02em; }
.lead { max-width: 46rem; margin: 0.25rem 0 1.25rem; color: var(--sub); }
.empty { margin: 0; padding: 0.875rem 1.25rem; border: 1px dashed var(--line-strong); border-radius: 14px; color: var(--muted); }
.banner { display: flex; flex-wrap: wrap; gap: 0.25rem 0.75rem; align-items: center; margin: 0 0 1.5rem; padding: 0.75rem 1.125rem;
  border-radius: 14px; border: 1px solid var(--accent-line); background: var(--accent-soft); font-weight: 700; }
.group-head { display: flex; align-items: center; gap: 0.75rem; margin: 1.5rem 0 0.5rem; font-size: 1rem; font-weight: 800; }
.group-head:first-of-type { margin-top: 0; }
.group-count { color: var(--sub); font-size: 0.9375rem; }

/* verdict chip */
.badge {
  display: inline-flex; align-items: center; gap: 0.375rem; padding: 0.0625rem 0.625rem 0.0625rem 0.5rem; border-radius: 8px;
  background: var(--v-bg, var(--chip)); color: var(--v-ink, var(--chip-ink)); font-size: 0.8125rem; font-weight: 700; line-height: 1.6; white-space: nowrap;
}
.badge::before { content: ""; width: 0.5rem; height: 0.5rem; border-radius: 50%; background: var(--v-mark, var(--muted)); }
.arrow { color: var(--muted); font-weight: 700; }

/* rows that open in place */
.rows { overflow: hidden; background: var(--surface); border: 1px solid var(--line); border-radius: 14px; box-shadow: var(--shadow-1); }
.item + .item { border-top: 1px solid var(--line); }
.row {
  position: relative; display: grid; grid-template-columns: 4.75rem minmax(0, 14rem) minmax(0, 1fr) auto 0.5rem;
  align-items: center; gap: 0 1rem; min-height: 3.125rem; padding: 0.5rem 1.125rem; cursor: pointer; list-style: none;
}
.row::-webkit-details-marker { display: none; }
.row::before { content: ""; position: absolute; left: 0; top: 0.5rem; bottom: 0.5rem; width: 3px; border-radius: 0 3px 3px 0; background: var(--v-mark); opacity: 0; }
.row:hover { background: var(--hover); }
.row:hover::before, .item[open] > .row::before { opacity: 1; }
.item[open] > .row { background: var(--accent-soft); }
.row-name { display: flex; align-items: center; gap: 0.5rem; min-width: 0; font-weight: 700; }
.row-title { display: -webkit-box; min-width: 0; overflow: hidden; -webkit-box-orient: vertical; -webkit-line-clamp: 2; overflow-wrap: break-word;
  text-overflow: ellipsis; }
.row-sum { display: grid; min-width: 0; }
.row-line { overflow: hidden; color: var(--sub); font-size: var(--text-aux); text-overflow: ellipsis; white-space: nowrap; }
.row-left { overflow: hidden; color: var(--warn-ink); font-size: var(--text-aux); font-weight: 700; text-overflow: ellipsis; white-space: nowrap; }
.row-meta { color: var(--muted); font-size: 0.8125rem; white-space: nowrap; }
.skill-badge { flex-shrink: 0; padding: 0.0625rem 0.5rem; border-radius: 999px; border: 1px solid var(--accent); color: var(--accent);
  font-size: 0.75rem; font-weight: 700; white-space: nowrap; }
.row-go { width: 0.5rem; height: 0.5rem; border-right: 2px solid var(--line-strong); border-bottom: 2px solid var(--line-strong); transform: rotate(45deg); }
.item[open] .row-go { transform: rotate(225deg); }
.item-body > * { min-width: 0; }
.item-body { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap: 1.25rem 2rem; padding: 1rem 1.5rem 1.5rem; border-top: 1px solid var(--line); }
.item-body > .wide { grid-column: 1 / -1; }
.item-body h4 { margin: 0 0 0.375rem; color: var(--muted); font-size: 0.8125rem; font-weight: 800; }
.facts { display: grid; grid-template-columns: 5.5rem minmax(0, 1fr); gap: 0.25rem 0.75rem; padding: 0.75rem 1rem; border-radius: 12px; background: var(--page); font-size: var(--text-aux); }
.facts dt { color: var(--muted); font-weight: 700; }
.todo { padding-left: 1.25rem; font-size: var(--text-aux); }
.todo ul { margin-top: 0.25rem; padding-left: 1.125rem; }
.todo li + li { margin-top: 0.375rem; }
.note { color: var(--muted); font-size: var(--text-aux); }
.howto { padding: 0.75rem 1rem; border-radius: 12px; border: 1px solid var(--accent-line); background: var(--accent-soft); }
.howto h4 { color: var(--ink); font-size: var(--text-aux); }
.howto ol { padding-left: 1.25rem; font-size: var(--text-aux); }
.primary {
  display: inline-flex; align-items: center; justify-content: center; min-height: 2.625rem; padding: 0.25rem 1.25rem; border-radius: 10px;
  border: 1px solid var(--accent); background: var(--accent); color: var(--accent-ink); font-weight: 700; text-decoration: none; cursor: pointer;
}
.primary:hover { filter: brightness(1.08); }
.primary:disabled, .secondary:disabled { opacity: 0.5; cursor: not-allowed; filter: none; }
.secondary {
  display: inline-flex; align-items: center; justify-content: center; min-height: 2.625rem; padding: 0.25rem 1.125rem; border-radius: 10px;
  border: 1px solid var(--line-strong); background: var(--surface); color: var(--ink); font-weight: 700; text-decoration: none; cursor: pointer;
}
.secondary:hover { border-color: var(--ink); }
.actions { display: flex; flex-wrap: wrap; gap: 0.5rem; align-items: center; margin-top: 0.75rem; }
.actions form { margin: 0; }

/* the 시범 → 채택 checklist */
.proof fieldset { margin: 0; padding: 0; border: 0; }
.proof legend { padding: 0; margin-bottom: 0.375rem; color: var(--muted); font-size: 0.8125rem; font-weight: 800; }
.check { display: grid; grid-template-columns: 1.25rem minmax(0, 1fr); gap: 0.5rem; padding: 0.4375rem 0.625rem; border-radius: 10px; cursor: pointer; }
.check:hover { background: var(--hover); }
.check input { width: 1.0625rem; height: 1.0625rem; margin: 0.25rem 0 0; accent-color: var(--accent); }
.check small { color: var(--muted); }
.proof-out { display: flex; flex-wrap: wrap; gap: 0.25rem 0.75rem; align-items: center; margin: 0.75rem 0 0; padding: 0.625rem 0.875rem; border-radius: 12px; background: var(--page); font-size: var(--text-aux); }
.verdict-out { padding: 0.0625rem 0.625rem; border-radius: 8px; font-weight: 800; background: var(--fail-bg); color: var(--fail-ink); }
.verdict-out.yes { background: var(--ok-bg); color: var(--ok-ink); }
.proof label.memo { display: block; margin-top: 0.75rem; font-size: 0.875rem; font-weight: 700; color: var(--sub); }
.proof input[type=text] { display: block; width: 100%; margin-top: 0.25rem; min-height: 2.375rem; padding: 0.25rem 0.75rem; border-radius: 10px; border: 1px solid var(--line-strong); background: var(--surface); }
.prompts h5 { margin: 0.75rem 0 0; font-size: 0.875rem; font-weight: 800; }
.prompts h5:first-of-type { margin-top: 0; }
.prompts .code pre { font-family: inherit; font-size: 0.9375rem; line-height: 1.6; }

/* job: step rail and the stage in view */
.job-head { padding: 1.25rem 1.5rem; border-radius: 16px; border: 1px solid var(--line); background: var(--surface); box-shadow: var(--shadow-1); }
.eyebrow { margin: 0; color: var(--muted); font-size: 0.8125rem; font-weight: 800; }
.job-head h2 { margin-top: 0.125rem; }
.job-head .goal { display: flex; flex-wrap: wrap; gap: 0.375rem; align-items: center; margin-top: 0.5rem; }
.wizard { display: grid; grid-template-columns: 17rem minmax(0, 1fr); gap: 1.25rem; align-items: start; margin-top: 1.25rem; }
.wizard > * { min-width: 0; }
.rail-box { padding: 1rem 0.875rem; border-radius: 16px; border: 1px solid var(--line); background: var(--surface); box-shadow: var(--shadow-1); }
.rail-count { display: flex; align-items: baseline; gap: 0.375rem; margin: 0 0.25rem; color: var(--sub); font-size: 0.875rem; }
.rail-count b { color: var(--ink); font-size: 1.5rem; font-weight: 800; font-variant-numeric: tabular-nums; }
.rail-box progress { display: block; width: calc(100% - 0.5rem); height: 3px; margin: 0.375rem 0.25rem 0.75rem; border: 0; border-radius: 3px; background: var(--line); accent-color: var(--ok-mark); appearance: none; }
.rail-box progress::-webkit-progress-bar { background: var(--line); border-radius: 3px; }
.rail-box progress::-webkit-progress-value { background: var(--ok-mark); border-radius: 3px; }
.rail-box progress::-moz-progress-bar { background: var(--ok-mark); }
.rail { list-style: none; display: grid; gap: 0.125rem; }
.rail > li { position: relative; display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: 0 0.5rem; align-items: center; padding: 0.5rem 0.625rem; border-radius: 10px; }
.rail > li.now { background: var(--accent-soft); box-shadow: inset 3px 0 0 var(--accent); }
.rail-name { font-weight: 700; }
.rail-time { grid-column: 1; color: var(--muted); font-size: 0.8125rem; font-variant-numeric: tabular-nums; }
.rail .state { grid-row: 1 / span 2; grid-column: 2; }
.rail .sub { grid-column: 1 / -1; list-style: none; margin: 0.25rem 0 0; padding-left: 0.625rem; border-left: 2px solid var(--line); font-size: 0.8125rem; color: var(--sub); }
.state { display: inline-flex; align-items: center; gap: 0.3125rem; padding: 0 0.5625rem; border-radius: 999px; font-size: 0.75rem; font-weight: 700; line-height: 1.5rem; white-space: nowrap; background: var(--chip); color: var(--chip-ink); }
.state::before { font-weight: 800; }
.s-wait::before { content: "○"; }
.s-run { background: var(--accent-soft); color: var(--accent); }
.s-run::before { content: "◐"; display: inline-block; }
.s-ok { background: var(--ok-bg); color: var(--ok-ink); }
.s-ok::before { content: "✓"; }
.s-fail { background: var(--fail-bg); color: var(--fail-ink); }
.s-fail::before { content: "✕"; }
.s-skip { opacity: 0.6; }
.s-skip::before { content: "–"; }
.step-partial { padding: 0 0.5rem; border-radius: 999px; background: var(--warn-bg); color: var(--warn-ink); font-weight: 700; white-space: nowrap; }
.panel { display: grid; grid-template-columns: minmax(0, 1fr); gap: 1rem; padding: 1.25rem 1.5rem 1.5rem; border-radius: 16px; border: 1px solid var(--line); background: var(--surface); box-shadow: var(--shadow-1); min-width: 0; }
.panel > * { min-width: 0; }
.panel h3 { font-size: 1.25rem; font-weight: 800; }
.panel h4 { margin: 0 0 0.375rem; color: var(--muted); font-size: 0.8125rem; font-weight: 800; }
.busy { position: relative; overflow: hidden; height: 6px; border-radius: 3px; background: var(--line); }
.busy i { position: absolute; top: 0; bottom: 0; left: 0; width: 30%; border-radius: 3px; background: var(--accent); }
.log { max-height: 22rem; overflow: auto; margin: 0; padding: 0.75rem 1rem; border-radius: 12px; background: #0e1116; color: #d6dde8;
  font: 0.8125rem/1.55 ui-monospace, "Cascadia Mono", Consolas, monospace; white-space: pre-wrap; overflow-wrap: anywhere; }
.tail { max-height: 16rem; overflow: auto; margin: 0.375rem 0 0; padding: 0.625rem 0.875rem; border-radius: 12px; background: #0e1116;
  color: #d6dde8; font: 0.8125rem/1.55 ui-monospace, "Cascadia Mono", Consolas, monospace; white-space: pre-wrap; overflow-wrap: anywhere; }
.step-detail { border: 1px solid var(--line); border-radius: 12px; background: var(--surface); }
.step-detail > summary { cursor: pointer; padding: 0.5rem 0.875rem; font-weight: 700; }
.step-detail .step-body { display: grid; gap: 0.625rem; padding: 0 0.875rem 0.875rem; }
.step-detail .cmd-meta { margin: 0.375rem 0 0; color: var(--muted); font-size: 0.8125rem; font-weight: 700; }
.guide { padding: 0.75rem 1rem; border-radius: 12px; border-left: 3px solid var(--warn-mark); background: var(--warn-bg); color: var(--ink); }
.guide h4 { color: var(--warn-ink); }
.guide ul { padding-left: 1.25rem; }
.outcome { display: flex; flex-wrap: wrap; gap: 0.375rem 0.75rem; align-items: center; margin: 0; padding: 0.75rem 1rem; border-radius: 12px; font-weight: 700; }
.outcome .outcome-note { flex-basis: 100%; font-size: var(--text-aux); font-weight: 400; }
.outcome.yes { background: var(--ok-bg); color: var(--ok-ink); }
.outcome.same { background: var(--page); border: 1px solid var(--line); color: var(--ink); }
.outcome.no { background: var(--fail-bg); color: var(--fail-ink); }
table { width: 100%; border-collapse: collapse; font-size: var(--text-aux); }
th, td { padding: 0.4375rem 0.625rem; border-top: 1px solid var(--line); text-align: left; vertical-align: top; font-size: var(--text-aux); }
th { color: var(--muted); font-size: 0.8125rem; font-weight: 800; border-top: 0; }
.lists { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 1rem; }
.lists ul { padding-left: 1.125rem; font-size: var(--text-aux); }
.jobs td a { font-weight: 700; }

/* evidence for the rule check */
.evidence-grid { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap: 1rem 2rem; }
.evidence-grid > * { min-width: 0; }
.evidence-table { table-layout: fixed; }
.evidence-table td:first-child { width: 10rem; color: var(--muted); font-weight: 700; overflow-wrap: anywhere; }
.evidence-table td:last-child { min-width: 0; overflow-wrap: anywhere; }
.evidence-table ul { padding-left: 1.125rem; }
.item-more { margin-top: 0.25rem; }
.item-more > summary { width: fit-content; color: var(--link); font-weight: 700; cursor: pointer; }
.rule-id { white-space: nowrap; }
.rule-table td ul { padding-left: 1.125rem; }
.evidence-table .from { color: var(--muted); font-size: 0.75rem; font-weight: 700; }
.evidence-form { display: grid; gap: 0.5rem; }
.evidence-form label { display: grid; gap: 0.125rem; font-size: 0.875rem; font-weight: 700; color: var(--sub); }
.evidence-form fieldset { display: grid; gap: 0.5rem; margin: 0.25rem 0 0; padding: 0.625rem 0.75rem; border: 1px solid var(--line); border-radius: 12px; }
.evidence-form legend { padding: 0 0.25rem; color: var(--muted); font-size: 0.8125rem; font-weight: 800; }
.evidence-form select, .evidence-form input[type=url], .evidence-form input[type=text], .evidence-form input[type=date],
.evidence-form input[type=number] { min-height: 2.375rem; padding: 0.25rem 0.625rem; border-radius: 10px;
  border: 1px solid var(--line-strong); background: var(--surface); color: var(--ink); font: inherit; }
.rule-table .hit { color: var(--ok-ink); font-weight: 800; }
.rule-table .miss { color: var(--muted); }
.rule-table code, .evidence-table code { font-size: 0.8125rem; }
.error-box { padding: 0.75rem 1rem; border-radius: 12px; border-left: 3px solid var(--fail-mark); background: var(--fail-bg); color: var(--ink); }
.error-box h4 { color: var(--fail-ink); }
@media (max-width: 62rem) { .evidence-grid { grid-template-columns: minmax(0, 1fr); } }

/* shared text style and status colors: the reader page's names and values (ax_radar/site.py) */
.prose { max-width: var(--measure); font-size: var(--text-body); line-height: var(--leading); }
.prose ul, .prose ol { padding-left: 1.25rem; }
.prose li { margin: 0.3125rem 0; }
.prose li::marker { color: var(--muted); }
.prose li > strong:first-child { margin-right: 0.25rem; }
.prose .more, .more { display: block; margin-top: 0.125rem; color: var(--sub); font-size: var(--text-aux); }
.t-title { font-size: var(--text-title); font-weight: 800; line-height: 1.35; }
.t-subtitle { font-size: var(--text-subtitle); font-weight: 800; line-height: 1.4; }
.t-body { font-size: var(--text-body); line-height: var(--leading); }
.t-aux { color: var(--muted); font-size: var(--text-aux); }
.s-ok { --s-bg: var(--status-ok-bg); --s-ink: var(--status-ok-ink); }
.s-read { --s-bg: var(--status-read-bg); --s-ink: var(--status-read-ink); }
.s-unknown { --s-bg: var(--status-unknown-bg); --s-ink: var(--status-unknown-ink); }
.s-na, .s-none { --s-bg: var(--status-na-bg); --s-ink: var(--status-na-ink); }
.status {
  display: inline-flex; align-items: center; gap: 0.375rem; padding: 0.0625rem 0.625rem 0.0625rem 0.5rem; border-radius: 999px;
  background: var(--s-bg, var(--chip)); color: var(--s-ink, var(--chip-ink)); font-size: 0.8125rem; font-weight: 700;
  line-height: 1.6; white-space: nowrap;
}
.status::before { content: ""; width: 0.5rem; height: 0.5rem; flex: none; border-radius: 50%; background: currentColor; }
.safety-line { display: flex; flex-wrap: wrap; gap: 0.375rem 0.625rem; align-items: center; margin: 0; font-weight: 700; }
.checks { list-style: none; display: grid; gap: 0.875rem; margin-top: 0.75rem; padding: 0; }
.checks .check { display: grid; grid-template-columns: 6.5rem minmax(0, 1fr); gap: 0.125rem 0.75rem; margin: 0; padding: 0; cursor: auto; }
.checks .check:hover { background: none; }
.check .status { justify-self: start; align-self: start; }
.check-name { font-weight: 800; }
.check-text, .check-numbers { grid-column: 2; margin: 0; }
.check-numbers { color: var(--muted); font-size: var(--text-aux); font-variant-numeric: tabular-nums; }
.check-limit { margin: 0.875rem 0 0; color: var(--muted); font-size: var(--text-aux); }
.fold { border-top: 1px solid var(--line); padding-top: 0.875rem; }
.fold-body { display: grid; gap: 1rem; margin-top: 0.75rem; }
.fold > summary {
  display: flex; align-items: center; gap: 0.4375rem; width: fit-content; color: var(--link); font-size: 0.9375rem; font-weight: 700;
  list-style: none; cursor: pointer;
}
.fold > summary::-webkit-details-marker { display: none; }
.fold > summary::after {
  content: ""; width: 0.4375rem; height: 0.4375rem; flex: none; border-right: 2px solid currentColor; border-bottom: 2px solid currentColor;
  transform: translateY(-2px) rotate(45deg);
}
.fold[open] > summary::after { transform: translateY(2px) rotate(225deg); }

/* job: reading the result */
.read-result { display: grid; gap: var(--space-section); margin-top: 1.25rem; padding: 1.25rem 1.5rem 1.5rem; border-radius: 16px;
  border: 1px solid var(--line); background: var(--surface); box-shadow: var(--shadow-1); line-height: var(--leading); }
.read-result h3 { color: var(--muted); }
.read-line { margin: -1.25rem 0 0; }
.questions { list-style: none; display: grid; gap: 0.625rem; }
.q-ok { --s-bg: var(--status-ok-bg); --s-ink: var(--status-ok-ink); }
.q-read { --s-bg: var(--status-read-bg); --s-ink: var(--status-read-ink); }
.q-unknown { --s-bg: var(--status-unknown-bg); --s-ink: var(--status-unknown-ink); }
.question { display: grid; grid-template-columns: 1.5rem minmax(0, 1fr) auto; gap: 0.125rem 0.625rem; align-items: start; }
.q-mark { display: inline-flex; align-items: center; justify-content: center; width: 1.5rem; height: 1.5rem; border-radius: 50%;
  background: var(--s-bg); color: var(--s-ink); font-weight: 800; }
.q-text { font-weight: 700; }
.question .status { justify-self: end; }
.q-why { grid-column: 2 / -1; max-width: var(--measure); color: var(--sub); font-size: var(--text-aux); }
.next-todos h4 { margin: 0 0 0.5rem; color: var(--ink); font-size: var(--text-subtitle); font-weight: 800; }
.todo-group + .todo-group { margin-top: 1rem; }
.todo-group h5 { margin: 0 0 0.25rem; font-size: var(--text-body); font-weight: 800; }
.todo-steps { max-width: var(--measure); padding-left: 1.25rem; }
.todo-steps li { margin: 0.375rem 0; }
.todo-steps li::marker { color: var(--muted); font-weight: 700; }
.where { display: block; margin-top: 0.125rem; color: var(--muted); font-size: var(--text-aux); }

/* evidence form: what each field asks for */
.evidence-form .field { display: grid; gap: 0.375rem; padding: 0.625rem 0.75rem; border-radius: 12px; background: var(--page); }
.field-guide { display: grid; gap: 0.125rem; max-width: var(--measure); color: var(--sub); font-size: var(--text-aux); line-height: 1.6; }
.field-guide b { color: var(--ink); }
.field-guide .auto { margin-top: 0.25rem; padding: 0.25rem 0.5rem; border-radius: 8px; background: var(--status-ok-bg); color: var(--status-ok-ink); }
.field-guide .auto b { color: inherit; }
.manual-box { padding: 0.75rem 1rem; border-radius: 12px; border-left: 3px solid var(--warn-mark); background: var(--warn-bg); font-size: var(--text-aux); }
.manual { margin-top: 0.25rem; padding-left: 1.25rem; }
.manual li + li { margin-top: 0.25rem; }

@media (max-width: 62rem) {
  .wizard, .item-body, .lists { grid-template-columns: minmax(0, 1fr); }
}
@media (max-width: 767px) {
  .app { grid-template-columns: minmax(0, 1fr); }
  .side { position: static; height: auto; gap: 0.75rem; padding: 0.75rem; }
  .nav-list { display: flex; flex-wrap: wrap; gap: 0.25rem; }
  .nav-link { flex: none; min-height: 2.25rem; font-size: 0.875rem; white-space: nowrap; }
  .side-foot { display: none; }
  .content { padding: 1.25rem 1rem 3rem; }
  h2 { font-size: 1.375rem; }
  .row { grid-template-columns: auto minmax(0, 1fr) 0.5rem; grid-template-areas: "badge name go" "line line line"; gap: 0.125rem 0.625rem; padding: 0.625rem 1rem; }
  .row .badge { grid-area: badge; }
  .row-name { grid-area: name; }
  .row-go { grid-area: go; }
  .row-meta { display: none; }
  .item-body { padding: 0.875rem 1rem 1.25rem; }
  .facts { grid-template-columns: minmax(0, 1fr); gap: 0; }
  .facts dd { margin-bottom: 0.375rem; }
  .panel, .job-head, .read-result { padding: 1rem; }
  .checks .check { grid-template-columns: minmax(0, 1fr); }
  .check-text, .check-numbers { grid-column: 1; }
  .row-title { -webkit-line-clamp: 3; }
  .row-sum { grid-area: line; }
  .row-sum .row-line { white-space: normal; }
  .row-left { white-space: normal; }
  .stack, .stack tbody, .stack tr, .stack td, .evidence-table, .evidence-table tbody, .evidence-table tr, .evidence-table td { display: block; width: auto !important; }
  .stack tr.head { display: none; }
  .stack tr { padding: 0.5rem 0; border-top: 1px solid var(--line); }
  .stack td { padding: 0.125rem 0; border: 0; }
  .stack td::before { content: attr(data-label) ": "; color: var(--muted); font-weight: 700; }
  .stack td[colspan]::before { content: none; }
  .evidence-table tr { padding: 0.375rem 0; border-top: 1px solid var(--line); }
  .evidence-table td { padding: 0; border: 0; }
}
@media (prefers-reduced-motion: no-preference) {
  .busy i { animation: slide 1.4s ease-in-out infinite; }
  .s-run::before { animation: spin 1.2s linear infinite; }
  .row-go { transition: transform 160ms ease; }
}
@keyframes slide { from { left: -30%; } to { left: 100%; } }
@keyframes spin { to { transform: rotate(360deg); } }
[hidden] { display: none !important; }
""" + COPY_CSS

SCRIPT = """\
(function () {
  document.documentElement.className += " js";
  var sections = document.querySelectorAll("main > section[data-route]");
  var links = document.querySelectorAll(".nav-link[data-route]");
  function show() {
    var want = location.hash.slice(1), i, found = false;
    for (i = 0; i < sections.length; i++) {
      if (sections[i].id === want) { found = true; }
    }
    if (!found) { want = sections[0].id; }
    for (i = 0; i < sections.length; i++) { sections[i].hidden = sections[i].id !== want; }
    for (i = 0; i < links.length; i++) {
      if (links[i].getAttribute("data-route") === want) { links[i].setAttribute("aria-current", "page"); }
      else { links[i].removeAttribute("aria-current"); }
    }
  }
  if (sections.length) {
    window.addEventListener("hashchange", show);
    show();
  }
  var forms = document.querySelectorAll("form.proof");
  for (var f = 0; f < forms.length; f++) {
    (function (form) {
      var out = form.querySelector(".verdict-out");
      function update() {
        var c = {}, boxes = form.querySelectorAll("input[name=c]");
        for (var j = 0; j < boxes.length; j++) { c[boxes[j].value] = boxes[j].checked; }
        var yes = c["1"] && c["4"] && (c["2"] || c["3"]);
        out.textContent = yes ? "효과 있음" : "효과 없음";
        out.className = "verdict-out" + (yes ? " yes" : "");
        var any = false;
        for (var k in c) { if (c[k]) { any = true; } }
        form.querySelector("button[type=submit]").disabled = !any;
      }
      form.addEventListener("change", update);
      update();
    })(forms[f]);
  }
  var log = document.querySelector(".log");
  if (log) { log.scrollTop = log.scrollHeight; }
  var copy = document.getElementById("copy-result");
  if (copy) {
    copy.hidden = false;
    copy.addEventListener("click", function () {
      var text = document.getElementById("result-text").textContent;
      var done = function (label) {
        copy.textContent = label;
        setTimeout(function () { copy.textContent = "결과 복사"; }, 1500);
      };
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(function () { done("복사됨"); }, function () { done("복사하지 못함"); });
      } else {
        done("복사하지 못함");
      }
    });
  }
})();
""" + COPY_SCRIPT

NAV = (("promote", "연구 → 시범"), ("proof", "시범 → 채택"), ("other", "참고·보류"), ("jobs", "작업 기록"))
# The short name of each question: the home list says which are still open ("남은 질문: 결격 사유"), the job page titles them.
SHORT_QUESTION = {"usable": "쓸 수 있는 물건", "fit": "업무에 쓸 곳", "data": "자료 반출", "source": "출처와 이용 조건",
                  "clean": "결격 사유", "proof": "써 본 결과"}
# What a question needs to become 예, as a list (the card's one-sentence form is not a list).
NEEDED_ITEMS = {"clean": ("최근 1년 안에 갱신됨", "보관 처리되지 않음", "공개된 보안 공지가 없거나 이미 고쳐짐",
                          "스킬, 플러그인, MCP 서버라면 보안 검사 결과를 읽음"),
                "fit": ("직군 업무 설명(CONTEXT.md)의 업무 가운데 쓸 곳 하나를 구체적으로 적음",)}
MORE_AFTER = 8  # a list value shows this many items; the rest sit in an "외 N개" fold
IDENTIFIER_VALUES = {("repo", "kind"), ("scan", "recommendation"), ("operator", "scan_recommendation")}
MARK = ('<svg class="mark" viewBox="0 0 28 28" aria-hidden="true" focusable="false">'
        '<path d="M3 22a11 11 0 0 1 22 0" fill="none" stroke="#ffffff" stroke-width="2.2" stroke-linecap="round"/>'
        '<path d="M8.5 22a5.5 5.5 0 0 1 11 0" fill="none" stroke="#ffffff" stroke-opacity="0.65" stroke-width="2.2" '
        'stroke-linecap="round"/><circle cx="19.5" cy="10.5" r="2.6" fill="#57e39a"/></svg>')
STAGE_DOES = (
    "카드와 판정 파일을 읽고, 에이전트 명령을 찾고, 되돌릴 수 있게 지금 파일을 담아 둔다.",
    "운영자가 고른 에이전트가 카드의 남은 질문을 확인하고 카드의 답을 고친다.",
    "카드 밖의 파일이 바뀌었는지, 커밋이 생겼는지, 카드가 검증을 통과하는지 본다.",
    "그 주의 판정을 다시 계산하고 radar.yaml, RADAR.md, 주간 브리핑을 다시 만든다.",
    "결과를 정리한다. 실패했으면 판정 파일을 되돌린다.",
)
STAGE_GUIDE = (
    "- `ax-radar admin --agent \"<명령>\"`으로 준 명령이 PATH에 있는지 터미널에서 확인한다.\n"
    "- 저장소 안의 실행 파일은 에이전트로 쓰지 않는다. 저장소 밖의 명령을 고른 뒤 운영자 화면을 다시 켠다.",
    "- 아래 개발자용 실행 기록에서 에이전트가 멈춘 곳을 본다.\n"
    "- 시간 제한을 넘겼으면 에이전트를 터미널에서 직접 돌려 무엇이 오래 걸리는지 본다.\n"
    "- 판정 파일(issues/, radar.yaml, RADAR.md)은 되돌렸다.",
    "- 카드 밖에서 바뀐 파일은 되돌리지 않았다. `git status`로 보고 `git checkout -- <경로>`로 되돌린다.\n"
    "- 에이전트가 커밋을 만들었으면 `git log`로 확인하고 되돌린다.\n"
    "- 카드가 검증을 통과하지 못했으면 카드 양식(`skills/radar-card/SKILL.md`)과 비교한다.",
    "- 터미널에서 `ax-radar judge --week <주차>`를 돌려 오류를 본다.\n"
    "- 판정 파일(issues/, radar.yaml, RADAR.md)은 되돌렸다.",
    "- 아래 결과 요약을 복사해 기록에 남긴다.",
)
RULE_STAGE_DOES = (
    "카드와 판정 파일과 규칙 파일을 읽고, 되돌릴 수 있게 지금 파일을 담아 둔다.",
    "GitHub 저장소를 받아 라이선스와 마지막 커밋을 읽고, 스킬류면 SkillSpector로 검사해 근거 파일에 쓴다. LLM은 쓰지 않는다.",
    f"규칙 파일({RULES_FILE})의 규칙을 위에서부터 보고, 지금 모름인 답만 처음 맞는 규칙의 답으로 정한다.",
    "그 주의 판정을 다시 계산하고 radar.yaml, RADAR.md, 주간 브리핑을 다시 만든다.",
    "맞은 규칙, 바뀐 답, 판정 변화, 질문마다 부족한 근거를 정리한다.",
)
RULE_STAGE_GUIDE = (
    f"- 카드가 issues/<주차>/cards/ 아래에 있는지, 규칙 파일({RULES_FILE})에 오류가 없는지 본다.",
    "- 아래 개발자용 실행 기록에서 멈춘 곳을 본다.\n"
    "- 판정 파일(issues/, radar.yaml, RADAR.md)과 근거 파일은 되돌렸다.",
    f"- 카드 양식(`skills/radar-card/SKILL.md`)과 {RULES_FILE}를 본다.\n"
    "- 판정 파일(issues/, radar.yaml, RADAR.md)과 근거 파일은 되돌렸다.",
    "- 터미널에서 `ax-radar judge --week <주차>`를 돌려 오류를 본다.\n"
    "- 판정 파일(issues/, radar.yaml, RADAR.md)과 근거 파일은 되돌렸다.",
    "- 아래 결과 요약을 복사해 기록에 남긴다.",
)
EVIDENCE_ROWS = tuple((part, field, safety.plain(f"{part}.{field}")) for part, field in (
                 ("repo", "license"), ("repo", "last_commit"), ("repo", "collected"), ("repo", "kind"), ("repo", "skills"),
                 ("repo", "archived"), ("repo", "advisories"), ("repo", "advisories_open"), ("repo", "meta_source"),
                 ("repo", "meta_date"), ("repo", "meta_error"), ("scan", "applies"), ("scan", "tool"), ("scan", "date"),
                 ("scan", "recommendation"), ("scan", "code_critical"), ("scan", "code_high"), ("scan", "dependency_critical"),
                 ("scan", "docs_high"), ("scan", "top"), ("scan", "coverage"), ("scan", "complete"), ("scan", "partial_files"),
                 ("deps", "applies"), ("deps", "runtime_critical"), ("deps", "unscored"), ("deps", "top"), ("net", "checked"),
                 ("net", "signals"), ("net", "truncated"), ("net", "telemetry"), ("net", "model_hosts"), ("net", "model_sdks"),
                 ("net", "hosts"), ("net", "tags"), ("operator", "archived"), ("operator", "advisories"),
                 ("operator", "data_out"), ("operator", "source_link"), ("operator", "scan_tool"), ("operator", "scan_date"),
                 ("operator", "scan_recommendation"), ("operator", "scan_code_critical"), ("operator", "scan_code_high"),
                 ("operator", "scan_reviewed"), ("operator", "scan_review_note"), ("operator", "date")))
PROMPTS = (
    ("작은 시범 과제 설계", "이 도구로 한 시간 안에 끝낼 수 있는 업무 과제 하나와 성공 기준을 정해 달라."),
    ("전후 비교", "같은 과제를 기존 방식과 이 도구로 해 걸린 시간과 결과 품질을 표로 비교해 달라."),
    ("사용법 정리", "써 본 과정을 다른 사람이 따라 할 수 있는 다섯 줄 사용법으로 정리해 달라."),
)
FIT_SECTION = "이런 분께"  # read with its older names from site.CARD_SECTIONS (cards written before v0.6.1)


def _page(title: str, current: str, main: list[str], counts: dict[str, int] | None = None, refresh: bool = False,
          home: str = "", foot: str = "") -> str:
    meta = '<meta http-equiv="refresh" content="2">' if refresh else ""
    nav = []
    for key, label in NAV:
        number = f'<span class="nav-count">{counts[key]}</span>' if counts and key in counts else ""
        mark = ' aria-current="page"' if key == current else ""
        nav.append(f'<li><a class="nav-link" href="{home}#{key}" data-route="{key}"{mark}><span>{_e(label)}</span>'
                   f"{number}</a></li>")
    side = ['<nav class="side" aria-label="운영자 화면 구역">',
            f'<div class="brand">{MARK}<h1>AX 레이더<span>운영자 화면</span></h1></div>',
            '<ul class="nav-list">', *nav, "</ul>",
            f'<div class="side-foot"><p>이 컴퓨터에서만 열린다(주소 127.0.0.1).</p>{foot}</div>', "</nav>"]
    return ("<!DOCTYPE html>\n<html lang=\"ko\"><head><meta charset=\"utf-8\">" + meta
            + '<meta name="viewport" content="width=device-width, initial-scale=1">'
            + f"<title>{_e(title)}</title><style>{STYLE}</style></head><body>\n"
            + '<div class="app">\n' + "\n".join(side) + '\n<main class="content">\n' + "\n".join(main)
            + "\n</main>\n</div>\n<script>\n" + SCRIPT + "</script>\n</body></html>\n")


def _badge(verdict: str) -> str:
    return f'<span class="badge v-{_e(verdict)}">{_e(verdict)}</span>'


def _hidden(key: str, week: str, file: str) -> str:
    return "".join(f'<input type="hidden" name="{name}" value="{_e(value)}">'
                   for name, value in (("k", key), ("week", week), ("file", file)))


def _code(text: str) -> str:
    return _code_block(text.split("\n"))


def fold(title: str, *body: str, open_: bool = False) -> str:
    """A closed (or open) fold in the reader page's shape; `body` is html, `title` plain text."""
    return (f'<details class="fold"{" open" if open_ else ""}><summary>{_e(title)}</summary>'
            f'<div class="fold-body">{"".join(body)}</div></details>')


def _section_text(body: str, heading: str) -> str:
    """One `## heading` section of a card body as a single line."""
    lines, inside = [], False
    for line in body.splitlines():
        if line.startswith("## "):
            inside = line[3:].strip() == heading
        elif inside:
            lines.append(line.strip().removeprefix("- "))
    return " ".join(" ".join(lines).split())


def _fit_text(body: str) -> str:
    """The card's "이런 분께" section (or its older name) as one plain line."""
    names = next((name, *olds) for name, olds in CARD_SECTIONS if name == FIT_SECTION)
    text = next((found for found in (_section_text(body, name) for name in names) if found), "")
    return text.replace("**", "")


def _prompts(title: str, url: str, field: str) -> list[str]:
    head = f"도구: {title}\n주소: {url or '없음'}\n이런 분께: {field or '카드에 적힌 것이 없다'}\n\n"
    out = ['<div class="prompts wide"><h4>해 볼 만한 것: 붙여 넣을 프롬프트</h4>']
    for name, ask in PROMPTS:
        out += [f"<h5>{_e(name)}</h5>", _code(head + ask)]
    return out + ["</div>"]


def _proof_form(key: str, card: dict) -> list[str]:
    boxes = []
    for number, line in enumerate(PROOF_CHECKLIST, start=1):
        hint = " <small>(권장, 결과에 영향 없음)</small>" if number == 5 else ""
        boxes.append(f'<label class="check"><input type="checkbox" name="c" value="{number}">'
                     f"<span>{number}. {_e(line)}{hint}</span></label>")
    return [f'<form class="proof" method="post" action="/proof">{_hidden(key, card["week"], card["file"])}',
            "<fieldset><legend>시범 → 채택 체크리스트</legend>", *boxes, "</fieldset>",
            '<p class="proof-out">결과 <span class="verdict-out">고른 항목으로 정해진다</span>'
            '<span class="note">1과 4, 그리고 2나 3 가운데 하나 이상이면 효과 있음</span></p>',
            '<label class="memo">메모(선택)<input type="text" name="note" maxlength="300"></label>',
            '<div class="actions"><button type="submit" class="primary">결과 기록</button>'
            '<span class="note">서버가 같은 규칙으로 다시 계산해 카드에 적는다.</span></div></form>']


def _evidence_value(value: object, part: str = "", field: str = "") -> str:
    """One evidence value: a list as list items (the first MORE_AFTER, the rest in an "외 N개" fold), an identifier
    with its plain name first."""
    if isinstance(value, (list, tuple)):
        items = [str(item) for item in value]
        if not items:
            return "없음"
        rest = items[MORE_AFTER:]
        out = "<ul>" + "".join(f"<li>{_e(item)}</li>" for item in items[:MORE_AFTER]) + "</ul>"
        if rest:
            out += (f'<details class="item-more"><summary>외 {len(rest)}개</summary><ul>'
                    + "".join(f"<li>{_e(item)}</li>" for item in rest) + "</ul></details>")
        return out
    text = value.isoformat() if isinstance(value, date) else str(value)
    if text.startswith(("http://", "https://")):
        return f'<a href="{_e(text)}" target="_blank" rel="noopener noreferrer">{_e(text)}</a>'
    if (part, field) in IDENTIFIER_VALUES and safety.plain(text) != text:
        return _e(f"{safety.plain(text)}({text})")
    return _e(text)


def _evidence_table(evidence: dict) -> str:
    rows = []
    for part, field, label in EVIDENCE_ROWS:
        section = evidence.get(part) if isinstance(evidence.get(part), dict) else {}
        if section.get(field) is not None:
            source = "운영자" if part == "operator" else "자동"
            rows.append(f'<tr><td>{_e(label)} <span class="from">{source}</span></td>'
                        f"<td>{_evidence_value(section[field], part, field)}</td></tr>")
    if not rows:
        return '<p class="note">아직 근거가 없다. 자동 확인이 모으고, 운영자가 오른쪽 근거 폼에 적는다.</p>'
    return '<table class="evidence-table">' + "".join(rows) + "</table>"


LINK_NAMES = {"repo": "저장소 첫 화면", "security": "Security 탭", "advisories": "보안 공지 목록", "license": "LICENSE 파일"}


def github_links(url: str) -> dict[str, str] | None:
    """Direct links built from a GitHub card URL (repository, Security tab, advisories, LICENSE); None otherwise."""
    repo = github_repo(url or "")
    if repo is None:
        return None
    return {"repo": repo, "security": f"{repo}/security", "advisories": f"{repo}/security/advisories",
            "license": f"{repo}/blob/HEAD/LICENSE"}


def _where(url: str, names: tuple[str, ...] = (), place: str = "") -> str:
    """The "어디서 보나" part: links from the card URL, text only when it is not a GitHub repository."""
    links = github_links(url)
    parts = []
    if names and links:
        parts += [f'<a href="{_e(links[name])}" target="_blank" rel="noopener noreferrer">{_e(LINK_NAMES[name])}</a>'
                  for name in names]
    elif names:
        parts.append(_e(f"카드 주소({url})의 공식 페이지" if url else "카드의 1차 출처"))
    if place:
        parts.append(_e(place))
    return " · ".join(parts)


def _write_where(place: str = "", form: str = "") -> str:
    """The "어디에 적나" part: a place in the card, or the evidence form."""
    parts = [_e(place)] if place else []
    if form:
        parts.append(f'<a href="{_e(form)}">근거 폼</a>')
    return " · ".join(parts)


def _auto_value(field: str, evidence: dict) -> str:
    """What the automatic check read for an operator field, with where and when; "" when nothing was read."""
    repo = evidence.get("repo") if isinstance(evidence.get("repo"), dict) else {}
    net = evidence.get("net") if isinstance(evidence.get("net"), dict) else {}
    source, when = repo.get("meta_source"), repo.get("meta_date")
    stamp = ", ".join(str(item) for item in (source, when) if item)
    if field == "archived" and repo.get("archived") in ("예", "아니오"):
        return f"{repo['archived']}" + (f" ({stamp})" if stamp else "")
    if field == "advisories" and repo.get("advisories") in ("있음", "없음"):
        count = repo.get("advisories_open")
        shown = f"{repo['advisories']}" + (f", 고쳐지지 않은 공지 {count}건" if isinstance(count, int) else "")
        return shown + (f" ({stamp})" if stamp else "")
    if field == "data_out" and net.get("checked") == "예":
        row = safety.net_row(net, {})
        collected = repo.get("collected")
        return (f"{safety.STATE_LABELS[row['state']]}: {row['text']} (내장 점검"
                + (f", {collected}" if collected else "") + ")")
    return ""


def _auto_tags(field: str, evidence: dict) -> list[str]:
    """The analyser's marks behind the data-out reading; they sit in a fold, not in the sentence."""
    net = evidence.get("net") if isinstance(evidence.get("net"), dict) else {}
    return safety.net_row(net, {})["tags"] if field == "data_out" and net.get("checked") == "예" else []


# (field, where: link names, where: other places, what to look at, what to write) for each operator field.
FIELD_GUIDE = {
    "archived": (("repo",), "", "저장소 이름 위의 노란 띠 \"This repository has been archived\". 보관은 만든 쪽이 더 이상 "
                 "고치지 않는 읽기 전용 상태다.",
                 "예: 띠가 있다(결격 사유가 된다). 아니오: 띠가 없다. 확인하지 못했으면 적지 않음으로 둔다."),
    "advisories": (("security", "advisories"), "", "공개된 보안 공지(Security advisories)마다 고친 버전(Patched versions)이 "
                   "적혀 있는지.",
                   "있음: 고친 버전이 하나도 적혀 있지 않은 공지가 있다(결격 사유가 된다). 지금 버전 줄에 고친 버전이 있으면 고쳐진 것이다. 없음: 공지가 없거나 모두 고쳐졌다. "
                   "애매하면 있음으로 적는다."),
    "data_out": (("repo",), "왼쪽 근거 표의 외부 전송 줄",
                 "README의 사용 통계(telemetry)와 외부 서비스 접속 설명, 근거의 외부 전송 신호(사용 통계, 외부 AI 주소).",
                 "없음: 사내 자료(문서, 코드, 회의 내용, 프롬프트)가 밖으로 나가지 않는다. 있음: 쓰려면 사내 자료가 외부 "
                 "서비스로 간다(결격 사유가 된다). 애매하면 있음으로 적는다."),
    "source_link": (("repo", "security", "license"), "", "위 칸을 적을 때 실제로 연 페이지.",
                    "그 페이지의 주소 하나(https://로 시작). 나중에 다른 사람이 같은 곳을 다시 볼 수 있게 남긴다."),
    "scan_reviewed": (("repo", "security"), "왼쪽 근거 표",
                      f"{safety.plain('scan.top')}, {safety.plain('deps.top')}, 외부 전송 신호와 분석기가 찾은 표시. "
                      f"보안 검사(SkillSpector)가 볼 것이 없는 저장소({safety.plain('none')})면 의존성, 외부 전송, 분석기가 찾은 표시만 읽는다.",
                      "예: 다 읽었고 실제 문제가 없다(정적 검사의 오탐이거나 개발할 때만 쓰는 부품이다). 아니오: 실제 "
                      "문제가 있다(결격 사유가 된다). 다 읽지 못했으면 적지 않음으로 둔다. 판단 이유는 검토 메모에 한 줄로 남긴다."),
}


def _field_guide(field: str, url: str, evidence: dict) -> str:
    names, place, what, write = FIELD_GUIDE[field]
    scan = _parts(evidence)[1] if isinstance(evidence, dict) else {}
    lines = ([f'<p class="partial"><b>보안 검사가 일부만 봤다:</b> 먼저 직접 읽을 것: {_e(_unseen(scan))}. 그 파일과 근거 자세히의 '
              f"{_e(safety.plain('scan.top'))}도 함께 읽고 실제 문제가 없으면 예를 적는다. 이 PC 밖에서 끝까지 한 보안 검사 결과가 "
              "있으면 '다른 곳에서 한 보안 검사' 칸에 적는 길도 있다.</p>"]
             if field == "scan_reviewed" and _is_partial(scan) else [])
    lines += [f"<p><b>무엇을 적나:</b> {_e(write)}</p>",
              fold("자세한 확인 방법", f"<p><b>어디서 보나:</b> {_where(url, names, place)}</p>",
                   f"<p><b>무엇을 보나:</b> {_e(what)}</p>")]
    auto = _auto_value(field, evidence)
    if auto:
        use = ("참고용이다. 규칙은 밖으로 나가는 신호가 하나도 없을 때만 자동으로 정하고, 신호가 있으면 이 칸에 적은 "
               "값으로만 정한다." if field == "data_out" else "맞는지 확인만 하면 된다. 적지 않으면 이 값을 쓴다.")
        tags = _auto_tags(field, evidence)
        lines.append(f'<div class="auto"><p><b>읽은 결과:</b> {_e(auto)}</p>'
                     + (fold(f"분석기가 찾은 표시 {len(tags)}개 보기", '<ul class="tag-list">' + "".join(
                         f"<li>{_e(tag)}</li>" for tag in tags) + "</ul>") if tags else "")
                     + f"<p><b>규칙에서의 쓰임:</b> {_e(use)}</p></div>")
    return '<div class="field-guide">' + "".join(lines) + "</div>"


def _manual_check(url: str, reason: str) -> str:
    """The order to check by hand what the automatic check could not read (archived and advisories)."""
    links = github_links(url)
    page = (lambda name: f'<a href="{_e(links[name])}" target="_blank" rel="noopener noreferrer">'
            f"{_e(LINK_NAMES[name])}</a>") if links else (lambda name: _e(f"카드 주소({url})의 {LINK_NAMES[name]}" if url
                                                             else f"1차 출처의 {LINK_NAMES[name]}"))
    steps = [f"{page('repo')}을 연다. 이름 위에 \"This repository has been archived\" 띠가 있으면 '보관 여부'에 예, "
             "없으면 아니오를 고른다.",
             f"{page('advisories')}을 연다. 공지마다 Patched versions가 비어 있으면 고쳐지지 않은 공지다. 하나라도 있으면 "
             "'고쳐지지 않은 보안 공지'에 있음, 없으면 없음을 고른다.",
             "연 페이지의 주소를 '확인한 출처 주소'에 붙이고 '저장하고 규칙으로 확인'을 누른다."]
    return ('<div class="manual-box"><p><b>자동으로 읽지 못함:</b> ' + _e(reason) + "</p>"
            '<p class="t-aux">손으로 확인하는 순서</p><ol class="manual">' + "".join(f"<li>{step}</li>" for step in steps)
            + "</ol></div>")


def _evidence_form(key: str, card: dict, evidence: dict, rules_ok: bool) -> list[str]:
    operator = evidence.get("operator") if isinstance(evidence.get("operator"), dict) else {}
    repo = evidence.get("repo") if isinstance(evidence.get("repo"), dict) else {}
    url = str(card.get("url") or "")
    out = [f'<form class="evidence-form" method="post" action="/evidence">{_hidden(key, card["week"], card["file"])}']

    def select(field: str) -> str:
        current = str(operator.get(field) or "")
        options = ['<option value="">적지 않음</option>'] + [
            f'<option value="{_e(c)}"{" selected" if c == current else ""}>{_e(c)}</option>'
            for c in OPERATOR_CHOICES[field]]
        return f'<label>{_e(OPERATOR_LABELS[field])}<select name="{field}">{"".join(options)}</select></label>'

    def text(field: str, kind: str, extra: str) -> str:
        value = operator.get(field)
        shown = value.isoformat() if isinstance(value, date) else "" if value is None else str(value)
        return (f'<label>{_e(OPERATOR_LABELS[field])}<input type="{kind}" name="{field}" value="{_e(shown)}" {extra}>'
                "</label>")

    def field(name: str, *inputs: str) -> str:
        return f'<div class="field">{"".join(inputs)}{_field_guide(name, url, evidence)}</div>\n<!-- /field -->'

    if repo.get("meta_error"):
        out.append(_manual_check(url, str(repo["meta_error"])))
    out += [field("archived", select("archived")), field("advisories", select("advisories")),
            field("data_out", select("data_out")),
            field("source_link", text("source_link", "url", 'maxlength="500" placeholder="https://"')),
            '<fieldset class="scan-entry"><legend>다른 곳에서 한 보안 검사(있으면)</legend>',
            '<p class="note">보안 검사(SkillSpector)를 이 PC 밖에서 했을 때만 적는다. 이 화면의 자동 확인이 검사했으면 '
            "비워 둔다.</p>",
            text("scan_tool", "text", 'maxlength="80" placeholder="예: SkillSpector 2.13.8"'),
            text("scan_date", "date", ""), select("scan_recommendation"),
            text("scan_code_critical", "number", 'min="0" step="1"'), text("scan_code_high", "number", 'min="0" step="1"'),
            "</fieldset>",
            '<fieldset class="scan-entry"><legend>보안 검토(사람)</legend>',
            field("scan_reviewed", select("scan_reviewed"), text("scan_review_note", "text", 'maxlength="300"')),
            "</fieldset>",
            '<p class="note">적지 않음으로 두면 저장된 값을 그대로 둔다.</p>']
    out.append('<div class="actions"><button type="submit" class="secondary">근거 저장</button>')
    if rules_ok:
        out.append('<button type="submit" class="primary" name="then" value="rules">저장하고 규칙으로 확인</button>')
    return out + ["</div></form>"]


def _rule_actions(key: str, card: dict, agent: bool, rules_state: dict | None) -> list[str]:
    out = ['<div class="actions">']
    if rules_state and rules_state.get("error"):
        out.append('<button type="button" class="primary" disabled>자동 확인</button>'
                   '<span class="note">규칙 파일 오류로 쓸 수 없다.</span>')
    else:
        out.append(f'<form method="post" action="/promote">{_hidden(key, card["week"], card["file"])}'
                   '<input type="hidden" name="mode" value="rules">'
                   '<button type="submit" class="primary">자동 확인</button></form>')
    if agent:
        out.append(f'<form method="post" action="/promote">{_hidden(key, card["week"], card["file"])}'
                   '<input type="hidden" name="mode" value="agent">'
                   '<button type="submit" class="secondary">에이전트로 확인</button></form>')
    note = ("규칙은 근거를 모으고 남은 질문을 정한다. 저장소 받기와 보안 검사에 몇 분 걸릴 수 있다."
            + (" 에이전트는 20분까지 걸릴 수 있다." if agent else ""))
    return out + [f'<span class="note">{_e(note)}</span></div>']


HOWTO = ('<div class="wide howto"><h4>시범으로 올리는 법</h4><ol>'
         "<li>'자동 확인'을 누른다. 근거를 모으고 규칙으로 남은 질문을 정한다.</li>"
         "<li>작업 페이지 '결과 읽기'의 할 일을 한다.</li>"
         "<li>근거 폼에 적고 '저장하고 규칙으로 확인'을 누른다.</li></ol>"
         '<p class="note">다섯 질문이 모두 예가 되면 판정은 자동으로 시범이 된다.</p></div>')


def _row(entry: dict, card: dict | None, key: str, busy: bool, agent: bool = False, rules_state: dict | None = None,
         evidence: dict | None = None) -> list[str]:
    verdict = entry["verdict"]
    line = (card or {}).get("one_liner") or entry.get("what", "")
    week = entry.get("week") or "초기 목록"
    url = (card or {}).get("url") or entry.get("url", "")
    source = (f'<a href="{_e(url)}" target="_blank" rel="noopener noreferrer">{_e(url)}</a>' if url.startswith(("http://", "https://")) else _e(url) or "없음")
    skill = '<span class="skill-badge">스킬로 바로 사용</span>' if skill_repo(evidence) else ""
    human = entry["judged_by"] == "사람" or not entry["criteria"]
    left = [SHORT_QUESTION[c["id"]] for c in CRITERIA[:5] if entry["criteria"].get(c["id"]) != "예"]
    left_line = (f'<span class="row-left">남은 질문: {_e(", ".join(left))}</span>'
                 if verdict == "연구" and not human and left else "")
    out = [f'<details class="item v-{_e(verdict)}"><summary class="row">{_badge(verdict)}'
           f'<span class="row-name"><span class="row-title">{_e(entry["name"]).replace("/", "/<wbr>")}</span>{skill}</span>'
           f'<span class="row-sum"><span class="row-line">{_e(line)}</span>{left_line}</span>'
           f'<span class="row-meta">{_e(week)}</span><span class="row-go" aria-hidden="true"></span></summary>',
           '<div class="item-body">', *([HOWTO] if verdict == "연구" and not human else []),
           '<div><h4>카드 요약</h4><dl class="facts">',
           f'<dt>제목</dt><dd>{_e(entry["name"])}</dd>',
           f"<dt>판정</dt><dd>{_badge(verdict)} <span class=\"note\">{_e(entry['judged_by'])} 판정</span></dd>",
           f"<dt>주차</dt><dd>{_e(week)}</dd>", f"<dt>한 줄 요약</dt><dd>{_e(line)}</dd>",
           f"<dt>판정 이유</dt><dd>{_e(entry.get('reason', ''))}</dd>", f"<dt>출처</dt><dd>{source}</dd>", "</dl></div>",
           "<div>"]
    plan = None if human else next_steps(entry["criteria"])
    if human:
        out.append('<h4>다음 단계</h4><p class="note">사람이 정한 판정이라 자동 확인하지 않는다.</p>')
    elif plan["now"] == "시범":
        if card is None:
            out.append('<h4>다음 단계</h4><p class="note">이 항목의 카드를 찾지 못했다.</p>')
        elif busy:
            out.append('<h4>다음 단계</h4><p class="note">다른 작업이 도는 동안은 결과를 적을 수 없다.</p>')
        else:
            out += _proof_form(key, card)
    else:
        out.append("<h4>다음 단계</h4>")
        if plan["blocked"]:
            out.append(f'<p class="note">올릴 수 없다: {_e(plan["blocked"])}</p>')
        elif plan["next"]:
            out.append(f'<p>{_badge(plan["now"])} <span class="arrow">→</span> {_badge(plan["next"])}</p>')
        else:
            out.append('<p class="note">더 올릴 단계가 없다.</p>')
        if plan["steps"]:
            out.append('<ol class="todo">')
            for step in plan["steps"]:
                needed = NEEDED_ITEMS.get(step["id"]) or (step["todo"],)
                out.append(f'<li><b>질문 {step["number"]} \'{_e(step["question"])}\'</b>의 답이 지금 \'{_e(step["current"])}\'이다. '
                           f"\'{_e(step['needed'])}\'가 되려면 아래를 모두 확인해야 한다.<ul>"
                           + "".join(f"<li>{_e(item)}</li>" for item in needed) + "</ul></li>")
            out.append("</ol>")
        if plan["now"] == "연구":
            if card is None:
                out.append('<p class="note">이 항목의 카드를 찾지 못했다.</p>')
            elif busy:
                out.append('<p class="note">다른 작업이 도는 동안은 누를 수 없다.</p>')
            else:
                out += _rule_actions(key, card, agent, rules_state)
    out.append("</div>")
    if not human and plan["now"] == "연구" and card is not None:
        rules_ok = not (rules_state or {}).get("error")
        out += ['<div class="wide evidence-grid">', f"<div><h4>근거 ({_e(card['week'])}/evidence/"
                f"{_e(Path(card['file']).stem)}.yaml)</h4>{_evidence_table(evidence or {})}</div>", "<div><h4>근거 폼</h4><p class=\"note\">운영자가 적는 근거다.</p>"]
        out += (['<p class="note">다른 작업이 도는 동안은 적을 수 없다.</p>'] if busy
                else _evidence_form(key, card, evidence or {}, rules_ok))
        out += ["</div>", "</div>"]
    if verdict == "시범":
        out += _prompts(entry["name"], url, _fit_text((card or {}).get("body", "")))
    return out + ["</div>", "</details>"]


def _short_command(command: str, limit: int = 40) -> str:
    """The program's file name and its arguments, cut to `limit` characters."""
    program, _, rest = command.strip().partition(" ")
    text = re.split(r"[\\/]", program.strip("\"'"))[-1] + (" " + rest if rest else "")
    return text if len(text) <= limit else text[:limit - 1] + "…"


def _job_link(job: dict, key: str) -> str:
    return f'<a href="/job/{_e(job["id"])}?k={quote(key)}">{_e(job["title"])}</a>'


def render_admin(entries: list[dict], cards: list[dict], key: str, jobs: list[dict], agent: str = "",
                 rules_state: dict | None = None, evidence: dict | None = None) -> str:
    """The first page: one section per next step, each entry a row that opens to its card summary and actions.

    `rules_state`: {"label": ...} or {"error": ...} for the rules file. `evidence`: (week, file) → evidence dict.
    """
    evidence = evidence or {}
    by_title = {(c["week"], c["title"].casefold()): c for c in cards}
    running = next((j for j in jobs if j["status"] == "running"), None)
    groups = {"promote": [e for e in entries if e["verdict"] == "연구"],
              "proof": [e for e in entries if e["verdict"] == "시범"],
              "other": [e for e in entries if e["verdict"] not in ("연구", "시범")]}
    leads = {"promote": "AI가 판정한 연구 항목은 자동 확인으로 근거를 모으고 규칙으로 남은 질문을 정한다. "
                        "판정은 서버가 다시 계산한다.",
             "proof": "업무에 써 본 뒤 체크리스트를 고른다. 고른 항목으로 효과 있음과 효과 없음이 정해지고 카드에 남는다.",
             "other": "채택, 참고, 보류 항목이다. 자동으로 올릴 단계가 없거나 막힌 이유가 있다."}
    main = []
    if running:
        main.append(f'<p class="banner"><span class="state s-run">확인 중</span>작업 중: {_job_link(running, key)}</p>')
    for section, label in NAV[:3]:
        group = groups[section]
        main += [f'<section id="{section}" data-route>', f"<h2>{_e(label)}</h2>", f'<p class="lead">{_e(leads[section])}</p>']
        if section == "promote" and rules_state and rules_state.get("error"):
            main.append(f'<div class="error-box"><h4>규칙 파일 오류 ({_e(RULES_FILE)})</h4><p>{_e(rules_state["error"])}</p>'
                        '<p class="note">파일을 고칠 때까지 자동 확인을 쓸 수 없다. 고친 뒤 이 화면을 새로 고친다.</p></div>')
        if not group:
            main.append('<p class="empty">해당하는 항목이 없다.</p>')
        verdicts = ("채택", "참고", "보류") if section == "other" else (group[0]["verdict"],) if group else ()
        for verdict in verdicts:
            members = [e for e in group if e["verdict"] == verdict]
            if not members:
                continue
            if section == "other":
                main.append(f'<h3 class="group-head">{_badge(verdict)}<span class="group-count">{len(members)}건</span></h3>')
            main.append('<div class="rows">')
            for entry in members:
                card = by_title.get((entry["week"], entry["name"].casefold()))
                main += _row(entry, card, key, running is not None, bool(agent), rules_state,
                             evidence.get((card["week"], card["file"])) if card else None)
            main.append("</div>")
        main.append("</section>")
    main += ['<section id="jobs" data-route>', "<h2>작업 기록</h2>",
             '<p class="lead">이 화면을 켠 뒤 돌린 자동 확인만 보인다. 화면을 닫으면 이 목록은 비지만 기록 파일은 컴퓨터에 남는다(admin-runs 폴더).</p>']
    if jobs:
        main.append('<div class="rows"><table class="jobs"><tr><th>항목</th><th>상태</th><th>판정</th><th>시작</th></tr>')
        for job in reversed(jobs):
            result = job["result"]
            moved = bool(result and result.get("after") and result["after"] != (result.get("before") or job.get("before")))
            state = (("run", "확인 중") if job["status"] == "running"
                     else ("ok", "끝남(판정 바뀜)" if moved else "끝남(판정 변화 없음)") if result["ok"] else ("fail", "실패"))
            verdicts = f"{job.get('before') or (result or {}).get('before', '')} → {(result or {}).get('after') or '그대로'}"
            started = time.strftime("%H:%M:%S", time.localtime(job["started"])) if job.get("started") else ""
            main.append(f'<tr><td>{_job_link(job, key)}</td><td><span class="state s-{state[0]}">{state[1]}</span></td>'
                        f"<td>{_e(verdicts if job['status'] == 'done' else '')}</td><td>{_e(started)}</td></tr>")
        main.append("</table></div>")
    else:
        main.append('<p class="empty">아직 작업이 없다.</p>')
    main.append("</section>")
    counts = {key_: len(group) for key_, group in groups.items()} | {"jobs": len(jobs)}
    foot = ""
    if rules_state:
        foot += (f"<p>자동 확인 규칙: <code>{_e(rules_state['label'])}</code></p>" if rules_state.get("label")
                 else "<p>자동 확인 규칙: 파일 오류</p>")
    foot += (f'<p>에이전트로 확인: <code title="{_e(agent)}">{_e(_short_command(agent))}</code></p>'
             if agent else "")
    return _page("AX 레이더 운영자 화면", "", main, counts, foot=foot)


def _seconds(value: float | None) -> str:
    if value is None:
        return ""
    if value < 60:
        return f"{value:.1f}초"
    return f"{int(value // 60)}분 {int(value % 60)}초"


def _stage_time(stage: dict) -> str:
    if stage["status"] == "run" and stage.get("since") is not None:
        return _seconds(time.monotonic() - stage["since"])
    return _seconds(stage.get("seconds"))


def _log_tail(run_dir: str | None, name: str = "agent.log") -> list[str]:
    if not run_dir:
        return []
    return _tail(Path(run_dir) / name)


def _command_block(record: dict) -> str:
    """One command of a step: the command in a copyable code block, its exit code and seconds, and its output tail."""
    code = record.get("code")
    shown = "시간 제한으로 끝남" if code is None else f"종료 코드 {code}"
    seconds = record.get("seconds")
    meta = shown + (f" · {_seconds(seconds)}" if isinstance(seconds, (int, float)) else "")
    tail = "\n".join(str(line) for line in record.get("tail") or []) or "출력 없음"
    return (f'<div class="cmd">{_code(str(record.get("cmd", "")))}<p class="cmd-meta">{_e(meta)}</p>'
            f'<pre class="tail">{_e(tail)}</pre></div>')


def _step_word(result: object) -> str:
    """The word shown for a step result: 실행함 for a run that finished (older runs stored 통과), 일부만 검사함 for a partial scan."""
    return STEP_WORDS.get(str(result), str(result))


def _step_cell(result: object) -> str:
    word = _step_word(result)
    return f'<span class="step-partial">{_e(word)}</span>' if word == PARTIAL_STEP else _e(word)


def _step_details(steps: list[dict]) -> list[str]:
    """One closed <details> per step that ran a program; a step with no command has nothing to open."""
    out = []
    for step in steps:
        commands = [c for c in step.get("commands") or [] if isinstance(c, dict)]
        if commands:
            out.append(f'<details class="step-detail"><summary>{_e(step["step"])} · {_e(_step_word(step["result"]))}</summary>'
                       f'<div class="step-body">{"".join(_command_block(c) for c in commands)}</div></details>')
    return out


def _agent_details(command: str, log: list[str]) -> str:
    return ('<details class="step-detail"><summary>에이전트 실행 · 명령과 로그 끝</summary><div class="step-body">'
            f'<div class="cmd">{_code(command) if command else ""}'
            f'<pre class="tail">{_e(chr(10).join(log)) if log else "아직 실행 기록 없음"}</pre></div>'
            "</div></details>")


def _result_text(job: dict, stages: list[dict], steps: list[dict]) -> str:
    result = job["result"]
    lines = ["AX 레이더 자동 확인 결과", f"도구: {job['title']}",
             f"판정: {result['before'] or job.get('before', '')} → {result['after'] or '바뀌지 않음'}",
             f"결과: {_outcome_line(result['ok'], result['before'] or job.get('before', ''), result['after'])} {result['message']}",
             "단계:"]
    lines += [f"- {s['name']}: {STATE_TEXT[s['status']]}" + (f" ({_stage_time(s)})" if _stage_time(s) else "")
              for s in stages]
    for title, values in (("바뀐 답", result.get("answers")), ("되돌린 파일", result.get("restored")),
                          ("목록에만 적은 파일", result.get("outside"))):
        lines.append(f"{title}: " + (", ".join(values) if values else "없음"))
    if steps:
        lines.append("근거 수집 항목:" if job.get("mode") == "rules" else "에이전트 확인 항목:")
        lines += [f"- {s['step']}: {_step_word(s['result'])}" + (f" ({s['note']})" if s["note"] else "") for s in steps]
    rules = result.get("rules")
    if rules:
        lines.append(f"규칙 파일: {rules['label']}")
        lines += [f"- 정한 답: {f['question']} {f['answer']} ({f['id']}: {f['reason']})" for f in rules["fired"]]
        lines.append("맞은 규칙: " + (", ".join(c["id"] for c in rules["checked"] if c["matched"]) or "없음"))
        for question, hints in rules["missing"].items():
            lines.append(f"- 부족한 근거({_question_name(question)}):")
            for hint in hints:
                lines += _hint_lines(hint)
    for todo in result.get("todo") or []:
        lines.append(f"할 일: {todo}")
    for warning in result.get("warnings") or []:
        lines.append(f"경고: {warning}")
    return "\n".join(lines)


def _question_name(question: str) -> str:
    """"질문 5 결격 사유" for a question id; the id itself when it is not one of the six."""
    ids = [c["id"] for c in CRITERIA]
    return f"질문 {ids.index(question) + 1} {SHORT_QUESTION[question]}" if question in ids else question


def _field_name(field: str) -> str:
    return safety.plain(field)


RULE_HINT = re.compile(r"([\w-]+)\((예|아니오)\): (.*?)(?: - (.*))?", re.S)  # what rules._hints writes for one rule
HINT_PARTS = ("저장소를 받지 못해 확인 못한 근거 ", "확인 못한 근거 ", "없는 근거 ", "맞지 않은 근거 ")
FINDINGS_HINT = re.compile(r"(보안 검사 지적 \d+건을 .*?)\(scan\.top\)(?:: (.*?))?\. (정적 검사의 오탐일 수 있어 .*)", re.S)
SIGNALS_HINT = re.compile(r"(코드에서 밖으로 나가는 신호를 찾아 자동 규칙이 정하지 않는다): (.*?)\. (사내 자료가 실제로 .*)", re.S)


def _item(text: str, *more: str) -> str:
    return f"<li>{_e(text)}" + "".join(f'<span class="more">{line}</span>' for line in more) + "</li>"


def _hint_item(hint: str) -> str:
    """One hint of a question as one list item: a rule line gives its missing text and, small, the evidence names;
    a sentence that carries findings or signals gives the sentence and one item per finding."""
    found = RULE_HINT.fullmatch(hint)
    if found:
        rule, answer, parts, text = found.groups()
        small = [f"규칙 <code>{_e(rule)}</code>({_e(answer)})"]
        for part in parts.split("; "):
            label = next((l for l in HINT_PARTS if part.startswith(l)), "")
            names = [_field_name(f) for f in part[len(label):].split(", ")]
            small.append(f"{_e(label.strip() or '근거')}: {_e(' / '.join(names))}")
        return _item(text or "필요한 근거가 모자라다", " · ".join(small))
    found = FINDINGS_HINT.fullmatch(hint)
    if found:
        head, findings, tail = found.groups()
        return (f"<li>{_e(head)}.<span class=\"more\">{_e(safety.plain('scan.top'))}</span><ul>"
                + "".join(f"<li>{_e(f)}</li>" for f in (findings or "").split("; ") if f) + f"</ul>"
                f'<span class="more">{_e(tail)}</span></li>')
    found = SIGNALS_HINT.fullmatch(hint)
    if found:
        head, signals, tail = found.groups()
        shown = [f"분석기가 찾은 표시 {len(sig[len('분석기가 찾은 표시 '):].split(', '))}개" if sig.startswith("분석기가 찾은 표시 ") else sig
                 for sig in signals.split("; ")]
        return (f"<li>{_e(head)}.<ul>" + "".join(f"<li>{_e(sig)}</li>" for sig in shown) + "</ul>"
                f'<span class="more">{_e(tail)}</span></li>')
    return _item(hint.replace("(scan.top)", ""))


def _hint_lines(hint: str) -> list[str]:
    """One hint as plain text lines for the copyable result: no "; " run, one line per rule and per finding."""
    found = RULE_HINT.fullmatch(hint)
    if found:
        rule, answer, parts, text = found.groups()
        return [f"  · {text or '필요한 근거가 모자라다'} ({rule}({answer}): {' / '.join(parts.split('; '))})"]
    found = FINDINGS_HINT.fullmatch(hint) or SIGNALS_HINT.fullmatch(hint)
    if found:
        head, items, tail = found.groups()
        return [f"  · {head}.", *[f"    - {item}" for item in (items or "").split("; ") if item], f"    {tail}"]
    return [f"  · {hint}"]


def _missing_block(missing: dict) -> str:
    ids = [c["id"] for c in CRITERIA if c["id"] in missing] + [q for q in missing if q not in SHORT_QUESTION]
    body = "".join(f'<h5>{_e(_question_name(q))}</h5><ul class="missing">' + "".join(_hint_item(h) for h in missing[q]) + "</ul>"
                   for q in ids)
    return fold(f"부족한 근거와 얻는 방법({len(ids)}개 질문)", body,
                '<p class="note">근거 폼은 처음 화면의 항목을 펼쳐 적는다.</p>')


def _rule_table(rules: dict) -> str:
    checked = rules["checked"]
    hits = sum(bool(item["matched"]) for item in checked)
    rows = ['<table class="rule-table stack"><tr class="head"><th>규칙</th><th>질문</th><th>답</th><th>결과</th><th>안 맞은 조건</th></tr>']
    for item in checked:
        state = '<span class="hit">맞음</span>' if item["matched"] else '<span class="miss">안 맞음</span>'
        failed = ("<ul>" + "".join(f"<li>{_e(_field_name(f))}</li>" for f in item["failed"]) + "</ul>") if item["failed"] else "없음"
        rows.append(f'<tr><td data-label="규칙"><code class="rule-id">{_e(item["id"])}</code></td>'
                    f'<td data-label="질문">{_e(_question_name(item["question"]))}</td><td data-label="답">{_e(item["answer"])}</td>'
                    f'<td data-label="결과">{state}</td><td data-label="안 맞은 조건">{failed}</td></tr>')
    if not checked:
        rows.append('<tr><td colspan="5" class="note">모름인 질문이 없어 본 규칙이 없다.</td></tr>')
    rows.append("</table>")
    return fold(f"규칙 자세히 · 맞은 규칙 {hits}개 / 본 규칙 {len(checked)}개",
                f'<p class="note">규칙 파일: <code>{_e(rules["label"])}</code></p>', "".join(rows))


def _rule_report(result: dict) -> list[str]:
    """The rule part of a rule job's result: answers set, missing evidence, rules checked, warnings, evidence."""
    rules = result["rules"]
    out = []
    if rules["fired"]:
        out.append("<div><h4>규칙이 정한 답</h4><ul class=\"todo\">" + "".join(
            f"<li>{_e(_question_name(f['question']))}: {_e(f['answer'])} <code>{_e(f['id'])}</code> · {_e(f['reason'])}</li>"
            for f in rules["fired"]) + "</ul></div>")
    if rules["missing"]:
        out.append(_missing_block(rules["missing"]))
    out.append(_rule_table(rules))
    if result.get("todo"):
        out.append('<div class="guide"><h4>사람이 할 일</h4><ul>'
                   + "".join(f"<li>{_e(t)}</li>" for t in result["todo"]) + "</ul></div>")
    if result.get("warnings"):
        out.append('<div class="guide"><h4>경고(판정에는 쓰지 않음)</h4><ul>'
                   + "".join(f"<li>{_e(w)}</li>" for w in result["warnings"]) + "</ul></div>")
    out.append(fold("근거", _evidence_table(result.get("evidence") or {})))
    return out


# ---- reading a finished check: the five questions in plain words ----

ANSWER_MARK = {"예": ("ok", "✔"), "아니오": ("read", "✖"), "모름": ("unknown", "?")}  # a line is q-<tone>, its chip s-<tone>
CHANGED_ANSWER = re.compile(r"질문 (\d+) ")
HINT_RULE = re.compile(r"[\w-]+\((?:예|아니오)\): ")


def _parts(evidence: dict) -> tuple[dict, dict, dict, dict, dict]:
    return tuple(evidence.get(name) if isinstance(evidence.get(name), dict) else {}
                 for name in ("repo", "scan", "deps", "net", "operator"))


def _is_partial(scan: dict) -> bool:
    """A skill scan ran but did not finish (the rules' `scan.complete 아니오`)."""
    return scan.get("complete") == "아니오"


def _unseen(scan: dict) -> str:
    """The files the checker did not fully inspect, as the sentence names them."""
    files = [str(path) for path in scan.get("partial_files") or [] if isinstance(path, str)]
    name = safety.plain("scan.partial_files")
    return f"{name}({', '.join(files)})" if files else name + "(어느 파일인지 근거에 없다. 근거 자세히의 검사 지적에서 찾는다)"


def _unseen_sentence(scan: dict, tail: str) -> str:
    return f" {_unseen(scan)}{tail}."


def _clean_gaps(evidence: dict) -> list[tuple[str, str]]:
    """Why 알려진 결격 사유 is still open, as (kind, plain sentence): meta, last_commit, review, scan."""
    repo, scan, deps, net, operator = _parts(evidence)
    gaps = []
    # The rules' own pick: a value the rules do not accept falls back to the automatic one.
    if (rule_pick(operator, repo, "archived", ("예", "아니오")) is None
            or rule_pick(operator, repo, "advisories", ("있음", "없음")) is None):
        gaps.append(("meta", safety.meta_unknown_text(repo)))
    if safety._day(repo.get("last_commit")) is None:  # a date, a YAML timestamp or an ISO string, as the rules read it
        gaps.append(("last_commit", "마지막 갱신 날짜를 모른다."))
    if deps.get("applies") not in ("예", "아니오"):
        gaps.append(("deps", safety.DEPS_UNKNOWN))
    causes = safety.review_causes(evidence)  # the same sentences as the safety rows
    if operator.get("scan_reviewed") is None and causes:
        gaps.append(("review", "사람이 아직 보안 검토를 하지 않았다. " + " ".join(causes)))
    if (scan.get("applies") == "예" and scan.get("complete") != "예" and repo.get("kind") not in (None, "none")
            and not operator.get("scan_tool")):
        gaps.append(("scan", "보안 검사를 끝까지 하지 못했다." + (_unseen_sentence(scan, "은 사람이 읽어야 한다")
                                                          if _is_partial(scan) else "")))
    return gaps


def _plain_hint(hints: list[str]) -> str:
    """The first hint as a plain sentence: a rule line gives only its `missing` text."""
    for hint in hints:
        if not HINT_RULE.match(hint):
            return hint
        if " - " in hint:
            return hint.split(" - ", 1)[1]
    return ""


def _open_reason(question: str, evidence: dict, hints: list[str]) -> str:
    repo, _, _, net, operator = _parts(evidence)
    if question == "usable":
        return "카드에 실제로 돌려 본 기록(trial.verified)이 없다. 자동 확인은 받은 코드를 돌리지 않는다."
    if question == "fit":
        return "업무에 맞는지는 사람이 정한다. 자동 확인은 이 질문을 정하지 않는다."
    if question == "data":
        row = safety.net_row(net, operator)  # the same sentence as the safety row
        if row["state"] in ("read", "unknown"):
            return row["text"]
    if question == "source":
        license_ = repo.get("license")
        if not license_ or license_ == LICENSE_UNKNOWN:
            return "라이선스를 확인하지 못했다."
        return f"라이선스({license_})가 규칙이 자동으로 정하는 목록에 없어 사람이 읽어야 한다."
    if question == "clean":
        gaps = _clean_gaps(evidence)
        if gaps:
            return " ".join(text if text.endswith(".") else text + "." for _, text in gaps)
    criterion = next(c for c in CRITERIA if c["id"] == question)
    return _plain_hint(hints) or criterion["unknown"]


def _todo(text: str, url: str, names: tuple[str, ...] = (), place: str = "", write: str = "", form: str = "") -> str:
    """One to-do with a small line for where to look ("어디서 보나") and one for where to write ("어디에 적나")."""
    where, writes = _where(url, names, place), _write_where(write, form)
    return (f"<li>{_e(text)}" + (f'<span class="where">어디서 보나: {where}</span>' if where else "")
            + (f'<span class="where">어디에 적나: {writes}</span>' if writes else "") + "</li>")


def _partial_todo(scan: dict, elsewhere: bool, url: str, form: str) -> str:
    """The to-do for a skill scan that saw only a part: read what it did not see, say yes if nothing is wrong, and only
    then the other route (a scan finished elsewhere)."""
    review = safety.plain("operator.scan_reviewed")
    text = (f"보안 검사가 일부만 봤다. 직접 읽을 것: {_unseen(scan)}. 근거 자세히의 {safety.plain('scan.top')}도 함께 "
            f"본다. 실제 문제가 없으면 근거 폼의 '{review}'에 예, 실제 문제면 아니오를 적는다.")
    if elsewhere:
        text += (f" 그 대신 이 PC 밖에서 끝까지 한 보안 검사 결과가 있으면 근거 폼의 "
                 "'다른 곳에서 한 보안 검사'에 적어도 된다.")
    return _todo(text, url, ("repo", "security"), write="", form=form)


def _question_todos(question: str, evidence: dict | None, url: str, form: str) -> list[str]:
    """Numbered things to do for one open question, each with where to look; evidence None: general to-dos only."""
    if question == "usable":
        return [_todo("카드의 '시작하는 법'과 '바로 써 보기' 명령을 승인된 PC에서 직접 돌려 본다. 내려받은 스크립트를 "
                      "바로 실행하는 명령은 쓰지 않는다.", url, ("repo",)),
                _todo("돌려서 됐으면 카드 머리말의 trial.verified에 돌린 날짜와 결과를 적고 다시 판정한다. 돌려 보지 "
                      "않은 것은 적지 않는다.", url, write="카드 머리말(trial 블록)"),
                _todo("에이전트에게 맡기려면 운영자 화면을 켠 터미널에서 ax-radar admin --agent \"<명령>\"으로 다시 켜고 "
                      "'에이전트로 확인'을 누른다.", url)]
    if question == "fit":
        return [_todo("카드의 '이런 분께' 절을 읽고 직군 업무 설명(CONTEXT.md)과 견준다.", url,
                      place="카드의 '이런 분께' 절 · 직군 업무 설명(CONTEXT.md)"),
                _todo("구체적인 업무 하나를 댈 수 있으면 카드의 fit 답을 예로, 댈 수 없으면 아니오로 고치고 판정 이유를 "
                      "함께 적는다. 그다음 ax-radar judge --week <주차>로 다시 판정한다.", url, write="카드 머리말(criteria)")]
    if question == "data":
        return [_todo("README에서 사용 통계(telemetry)와 외부 서비스 접속 설명을 찾고, 근거 자세히의 외부 전송 줄을 읽는다.",
                      url, ("repo",)),
                _todo("사내 자료가 밖으로 나가지 않으면 근거 폼의 '사내 자료 반출'에 없음, 나가면 있음을 적는다. 애매하면 "
                      "있음으로 적는다.", url, form=form)]
    if question == "source":
        return [_todo("LICENSE 파일에서 라이선스 이름과 업무 사용 조건을 읽는다.", url, ("license", "repo")),
                _todo("업무 사용을 막지 않으면 카드의 source 답을 예로, 막으면 아니오로 고치고 다시 판정한다. 확인한 "
                      "주소는 근거 폼의 '확인한 출처 주소'에 남긴다.", url, form=form)]
    todos = []
    gaps = _clean_gaps(evidence) if evidence is not None else []
    kinds = [kind for kind, _ in gaps]
    scan = _parts(evidence or {})[1]
    # A partial scan: reading what the checker did not see comes first, the other route second, in one to-do.
    partial = _is_partial(scan) and ("review" in kinds or "scan" in kinds)
    for kind, _ in gaps:
        if partial and kind in ("review", "scan"):
            if kind == ("review" if "review" in kinds else "scan"):
                todos.append(_partial_todo(scan, "scan" in kinds, url, form))
            continue
        if kind == "meta":
            reason = _parts(evidence or {})[0].get("meta_error")
            todos.append(_todo((f"자동으로 읽지 못함: {reason}. " if reason else "")
                               + "저장소 이름 위의 'This repository has been archived' 띠와 Security 탭의 보안 공지를 "
                               "보고 근거 폼의 '보관 여부'와 '고쳐지지 않은 보안 공지'에 적는다.", url,
                               ("repo", "security", "advisories"), form=form))
        elif kind == "deps":
            todos.append(_todo("OSV-Scanner를 저장소 밖에 설치해 PATH에 두고 자동 확인을 다시 한다. 설치할 수 없으면 의존성을 "
                               "사람이 읽고 근거 폼의 '보안 검토(사람)'에 적는다.", url, ("repo",), form=form))
        elif kind == "last_commit":
            todos.append(_todo("저장소 첫 화면에서 마지막 커밋 날짜를 본다. 자동 확인을 다시 하면 근거 수집이 읽는다.", url,
                               ("repo",)))
        elif kind == "review":
            todos.append(_todo(f"근거 자세히와 처음 화면의 근거 표에서 {safety.plain('scan.top')}, {safety.plain('deps.top')}, "
                               "외부 전송 신호와 분석기가 찾은 표시를 읽는다. 실제 문제가 없으면 근거 폼의 '보안 검토(사람)'에 예, "
                               "실제 문제면 아니오를 적는다.", url, ("repo", "security"), form=form))
        elif kind == "scan":
            todos.append(_todo("이 PC 밖에서 끝까지 한 보안 검사 결과가 있으면 근거 폼의 '다른 곳에서 한 보안 검사'에 적는다.",
                               url, ("repo",), form=form))
    if not todos:
        todos.append(_todo(CHECK_TODO["clean"] + ". 본 것을 근거 폼에 적는다.", url, ("repo", "security"), form=form))
    return todos + [_todo("근거 폼에 적었으면 '저장하고 규칙으로 확인'을 눌러 다시 확인한다.", url, write="", form=form)]


def _evidence_detail(evidence: dict, url: str, note: str = "") -> str:
    """The folded "근거 자세히": the same four checks and sentences as the reader page's "안전한가"."""
    report = safety.summarize(evidence, url)
    level = report["level"]
    rows = "".join(f'<li class="check"><span class="status s-{row["state"]}">{_e(safety.STATE_LABELS[row["state"]])}'
                   f'</span><b class="check-name">{_e(row["name"])}</b><p class="check-text">{_e(row["text"])}</p>'
                   + (f'<p class="check-numbers">{_e(row["numbers"])}</p>' if row["numbers"] else "")
                   + (fold(f"분석기가 찾은 표시 {len(row['tags'])}개 보기", '<ul class="tag-list">' + "".join(
                       f"<li>{_e(tag)}</li>" for tag in row["tags"]) + "</ul>") if row.get("tags") else "") + "</li>"
                   for row in sorted(report["rows"], key=lambda row: ("read", "unknown", "ok", "na").index(row["state"])))
    return ('<details class="fold read-detail"><summary>근거 자세히</summary><div class="fold-body">'
            + (f'<p class="t-aux">{_e(note)}</p>' if note else "")
            + f'<p class="safety-line"><span class="status s-{level}">{_e(safety.LABELS[level])}</span>'
            f"<span>{_e(report['headline'])}</span></p>"
            f'<ul class="checks">{rows}</ul><p class="check-limit">{_e(safety.LIMITS)}</p></div></details>')


def _result_reading(job: dict, key: str) -> list[str]:
    """"결과 읽기" for a finished check: one conclusion, the five questions, numbered to-dos, folded evidence."""
    result = job["result"]
    criteria = result.get("criteria")
    if not result.get("ok") or not isinstance(criteria, dict):
        return []
    evidence = result.get("evidence") if isinstance(result.get("evidence"), dict) else {}
    url = str(result.get("url") or "")
    rules = result.get("rules") or {}
    fired = {item["question"]: item for item in rules.get("fired") or []}
    missing = rules.get("missing") or {}
    form = f"/?k={quote(key)}#promote"
    by_rules = job.get("mode") == "rules"
    # The agent flow's evidence file is an older rule run's (or none): it does not say what the agent checked.
    changed = {CRITERIA[int(m.group(1)) - 1]["id"] for line in result.get("answers") or []
               if (m := CHANGED_ANSWER.match(str(line))) and 1 <= int(m.group(1)) <= len(CRITERIA)}
    before, after = result.get("before") or job.get("before") or "", result.get("after") or ""
    ids = [c["id"] for c in CRITERIA[:5]]
    answers = {qid: value if isinstance(value := criteria.get(qid), str) and value in ANSWER_MARK else "모름"
               for qid in ids}
    open_ids = [qid for qid in ids if answers[qid] == "모름"]
    done = len(ids) - len(open_ids)
    verdict = f"{after} 유지" if after == before or not before else f"{before} → {after}"
    count = f"질문 {len(ids)}개 모두 확인" if not open_ids else f"질문 {len(ids)}개 중 {done}개 확인, {len(open_ids)}개 남음"
    out = ['<section class="read-result" aria-label="결과 읽기">', '<h3 class="t-subtitle">결과 읽기</h3>',
           f'<p class="read-line t-title">{_e(verdict)}. {_e(count)}</p>', '<ul class="questions">']
    for criterion in CRITERIA[:5]:
        qid, answer = criterion["id"], answers[criterion["id"]]
        tone, mark = ANSWER_MARK[answer]
        if qid in fired:
            why = f"이번에 정함: {fired[qid]['reason']}"
        elif qid in changed and not by_rules:
            why = "이번에 에이전트가 정함. 이유는 카드의 '판정과 근거' 절에 있다."
        elif answer != "모름":
            why = "카드에 이미 적힌 답이다."
        elif by_rules or qid in ("usable", "fit"):
            why = "남은 이유: " + _open_reason(qid, evidence, missing.get(qid) or [])
        else:
            why = f"남은 이유: 에이전트가 확인하지 못했다({criterion['unknown']})."
        out.append(f'<li class="question q-{tone}"><span class="q-mark" aria-hidden="true">{mark}</span>'
                   f'<span class="q-text">{_e(criterion["question"])}</span>'
                   f'<span class="status s-{tone}">{_e(answer)}</span><span class="q-why">{_e(why)}</span></li>')
    out.append("</ul>")
    if open_ids:
        out.append('<div class="next-todos"><h4>남은 질문마다 할 일</h4>')
        for criterion in CRITERIA[:5]:
            if criterion["id"] in open_ids:
                out.append(f'<div class="todo-group"><h5>{_e(criterion["question"])}</h5><ol class="todo-steps">'
                           + "".join(_question_todos(criterion["id"], evidence if by_rules else None, url, form))
                           + "</ol></div>")
        out.append("</div>")
    else:
        out.append('<p class="note">남은 질문이 없다.</p>')
    if by_rules:
        out.append(_evidence_detail(evidence, url))
    elif evidence:
        collected = _parts(evidence)[0].get("collected")
        out.append(_evidence_detail(evidence, url, "근거 파일은 자동 확인이 모은 것이다"
                                    + (f"(수집한 날 {collected})" if collected else "")
                                    + ". 에이전트가 확인한 것은 들어 있지 않다."))
    out.append("</section>")
    return out


def _batchim(word: str) -> bool:
    return bool(word) and "가" <= word[-1] <= "힣" and (ord(word[-1]) - 0xAC00) % 28 != 0


def _outcome_line(ok: bool, before: str, after: str) -> str:
    """The result band in one plain sentence."""
    if not ok:
        return "작업이 실패했다."
    if before and after and before != after:
        return f"판정이 {before}에서 {after}{'으로' if _batchim(after) else '로'} 바뀌었다."
    verdict = before or after
    return f"작업이 끝났다. 판정은 그대로 {verdict}{'이다' if _batchim(verdict) else '다'}." if verdict else "작업이 끝났다."


def render_job(job: dict, key: str, recheck: bool | None = None) -> str:
    """The job page: a step rail with each stage's status and time, the stage in view, and the result when done.

    `recheck`: whether the item is still an AI-judged 연구 entry, so the same check can run again (default: the job
    failed).
    """
    result = job["result"]
    running = job["status"] == "running" or result is None
    by_rules = job.get("mode") == "rules"
    does, guide = (RULE_STAGE_DOES, RULE_STAGE_GUIDE) if by_rules else (STAGE_DOES, STAGE_GUIDE)
    stages = job.get("stages") or [{"name": n, "status": "wait", "since": None, "seconds": None}
                                   for n in (RULE_STAGES if by_rules else STAGES)]
    finished = sum(s["status"] in ("ok", "fail", "skip") for s in stages)
    statuses = [s["status"] for s in stages]
    if running:
        now = statuses.index("run") if "run" in statuses else statuses.index("wait") if "wait" in statuses else 0
    else:
        now = statuses.index("fail") if "fail" in statuses else len(stages) - 1
    steps = result["steps"] if result else _read_steps(Path(job["run_dir"]) / "steps.json") if job.get("run_dir") else []
    before = job.get("before") or (result or {}).get("before", "")
    main = [f'<header class="job-head"><p class="eyebrow">{"자동 확인" if by_rules else "에이전트로 확인"}</p>',
            f"<h2>{_e(job['title'])}</h2>",
            f'<p class="goal">지금 {_badge(before) if before else ""} <span class="arrow">→</span> 목표 '
            f'{_badge(job.get("target") or "시범")}</p></header>', *([] if running else _result_reading(job, key)),
            '<div class="wizard">',
            '<aside class="rail-box" aria-label="단계">',
            f'<p class="rail-count"><b>{finished}/{len(stages)}</b>단계 끝</p>',
            f'<progress max="{len(stages)}" value="{finished}">{finished}/{len(stages)}</progress>', '<ol class="rail">']
    for index, stage in enumerate(stages):
        mark = ' class="now" aria-current="step"' if index == now else ""
        main.append(f'<li{mark}><span class="rail-name">{_e(stage["name"])}</span>'
                    f'<span class="state s-{stage["status"]}">{STATE_TEXT[stage["status"]]}</span>'
                    f'<span class="rail-time">{_e(_stage_time(stage))}</span>')
        if index == 1 and steps:
            main.append('<ul class="sub">' + "".join(f"<li>{_e(s['step'])}: {_e(_step_word(s['result']))}</li>" for s in steps) + "</ul>")
        main.append("</li>")
    main += ["</ol>", "</aside>", '<div class="panel">']
    stage = stages[now]
    main += [f'<div><p class="eyebrow">{now + 1}단계 / {len(stages)} · {STATE_TEXT[stage["status"]]}</p>',
             f'<h3>{_e(stage["name"])}</h3><p class="note">{_e(does[now])}</p></div>']
    if running:
        main.append('<div class="busy" role="progressbar" aria-label="진행 중"><i></i></div>')
        main.append('<p class="note">2초마다 새로 고친다. '
                    + (f"저장소 받기는 {CLONE_TIMEOUT // 60}분, 보안 검사는 {SCAN_TIMEOUT // 60}분까지 걸릴 수 있다.</p>"
                       if by_rules else "20분까지 걸릴 수 있다.</p>"))
    else:
        ok = result["ok"]
        was = result["before"] or before
        kind = "no" if not ok else "same" if result["after"] in ("", was) else "yes"  # green only when something changed
        main.append(f'<p class="outcome {kind}">{_e(_outcome_line(ok, was, result["after"]))}'
                    f'<span class="outcome-note">{_e(result["message"])}</span></p>')
        if stage["status"] == "fail":
            main.append(f'<div class="guide"><h4>무엇을 하면 되나</h4>{render_text(guide[now])}</div>')
    if not running:
        if result.get("answers") or result.get("restored") or result.get("outside"):
            main.append('<div class="lists">')
            for title, values, empty in (("바뀐 답", result.get("answers"), "없다"),
                                         ("되돌린 파일", result.get("restored"), "없다"),
                                         ("목록에만 적은 파일", result.get("outside"), "없다")):
                items = "".join(f"<li>{_e(v)}</li>" for v in values or [])
                main.append(f"<div><h4>{title}</h4>" + (f"<ul>{items}</ul>" if items else f'<p class="note">{empty}</p>') + "</div>")
            main.append("</div>")
        if result.get("outside"):
            main.append('<p class="guide">카드 밖에서 바뀐 파일이다. 되돌리지 않았으니 git으로 확인하고 되돌린다.</p>')
        if result.get("rules"):
            main += _rule_report(result)
        rows = "".join(f'<tr><td data-label="단계">{_e(s["name"])}</td>'
                       f'<td data-label="상태"><span class="state s-{s["status"]}">{STATE_TEXT[s["status"]]}</span></td>'
                       f'<td data-label="걸린 시간">{_e(_stage_time(s))}</td></tr>' for s in stages)
        main.append(fold("단계별 결과", '<table class="result-table stack"><tr class="head"><th>단계</th><th>상태</th>'
                         f"<th>걸린 시간</th></tr>{rows}</table>"))
    if steps:
        rows = "".join(f'<tr><td data-label="단계">{_e(s["step"])}</td><td data-label="결과">{_step_cell(s["result"])}</td>'
                       f'<td data-label="메모">{_e(s["note"])}</td></tr>' for s in steps)
        main.append(fold("근거 수집 항목" if by_rules else "에이전트 확인 항목",
                         f'<table class="stack"><tr class="head"><th>단계</th><th>결과</th><th>메모</th></tr>{rows}</table>',
                         open_=running))
    elif not running:
        main.append('<p class="note">단계 기록이 없다.</p>')
    record = [] if by_rules else [_agent_details(job.get("command") or "", _log_tail(job.get("run_dir")))]
    record += _step_details(steps)
    if by_rules:
        log = _log_tail(job.get("run_dir"), "run.log")
        record += [f"<div><h4>실행 기록(마지막 {LOG_LINES}줄)</h4>",
                   f'<pre class="log" role="log">{_e(chr(10).join(log)) if log else "아직 실행 기록 없음"}</pre></div>']
    main.append(fold("개발자용 실행 기록", *record, open_=running or not (result or {}).get("ok", True)))
    if not running:
        main += [f'<pre id="result-text" hidden>{_e(_result_text(job, stages, steps))}</pre>',
                 '<div class="actions"><button type="button" class="secondary" id="copy-result" hidden>결과 복사</button>',
                 f'<a class="{"primary" if result["ok"] else "secondary"}" href="/?k={quote(key)}">처음 화면으로</a>']
        if recheck is None:
            recheck = not result["ok"]
        if recheck and job.get("week") and job.get("file"):
            main.append(f'<form method="post" action="/promote">{_hidden(key, job["week"], job["file"])}'
                        f'<input type="hidden" name="mode" value="{"rules" if by_rules else "agent"}">'
                        '<button type="submit" class="primary">같은 항목 다시 확인</button></form>')
        else:
            main.append('<button type="button" class="secondary" disabled>같은 항목 다시 확인</button>'
                        f'<span class="note">연구 항목이 아니라 다시 확인할 것이 없다. '
                        f'<a href="/?k={quote(key)}#proof">시범 → 채택</a>에서 결과를 적는다.</span>')
        main.append("</div>")
    main += ["</div>", "</div>"]
    return _page("작업 중" if running else "작업 결과", "jobs", main, refresh=running, home=f"/?k={quote(key)}")


# ---- the server ----

def operator_values(form: Mapping[str, list[str]]) -> dict:
    """The operator's evidence from the form, checked; empty fields are left out. Raises ValueError (Korean)."""
    values: dict = {}
    for field, choices in OPERATOR_CHOICES.items():
        value = form.get(field, [""])[0].strip()
        if value:
            if value not in choices:
                raise ValueError(f"{OPERATOR_LABELS[field]} 값이 잘못됨: {' 또는 '.join(choices)}")
            values[field] = value
    link = form.get("source_link", [""])[0].strip()
    if link:
        if not re.fullmatch(r"https?://[^\s<>\"']{1,500}", link):
            raise ValueError("출처 주소는 http:// 또는 https://로 시작해야 함")
        values["source_link"] = link
    tool = form.get("scan_tool", [""])[0].strip()
    if tool:
        if len(tool) > 80 or not tool.isprintable():
            raise ValueError(f"{OPERATOR_LABELS['scan_tool']}는 한 줄 80자까지 적음")
        values["scan_tool"] = tool
    when = form.get("scan_date", [""])[0].strip()
    if when:
        try:
            if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", when):
                raise ValueError
            values["scan_date"] = date.fromisoformat(when)
        except ValueError:
            raise ValueError("검사한 날은 YYYY-MM-DD로 적음") from None
    note = form.get("scan_review_note", [""])[0].strip()
    if note:
        if len(note) > 300 or not note.isprintable():
            raise ValueError(f"{OPERATOR_LABELS['scan_review_note']}는 한 줄 300자까지 적음")
        values["scan_review_note"] = note
    for field in OPERATOR_COUNTS:
        value = form.get(field, [""])[0].strip()
        if value:
            if not re.fullmatch(r"[0-9]{1,6}", value):
                raise ValueError(f"{OPERATOR_LABELS[field]}는 0 이상의 정수로 적음")
            values[field] = int(value)
    return values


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
    jobs = Jobs(root)

    def authorized(given: str) -> bool:
        return secrets.compare_digest(given.encode("utf-8"), key.encode("utf-8"))

    def card_from(form: Mapping[str, list[str]]) -> tuple[Path | None, str]:
        week, name = (form.get(field, [""])[0] for field in ("week", "file"))
        if not WEEK_NAME.fullmatch(week) or not FILE_NAME.fullmatch(name):
            return None, "카드를 가리키는 값이 잘못됨"
        path = root / "issues" / week / "cards" / name
        return (path, "") if path.is_file() else (None, "카드를 찾지 못함")

    def promote(form, query: Mapping[str, list[str]] | None = None) -> tuple[int, str, str, tuple]:
        mode = (form.get("mode") or (query or {}).get("mode") or [""])[0] or ("agent" if agent_argv else "rules")
        if mode not in ("rules", "agent"):
            return 400, TEXT, "확인 방식이 잘못됨\n", ()
        if mode == "agent" and not agent_argv:
            return 400, TEXT, "에이전트를 주지 않고 켠 화면이다. ax-radar admin --agent \"<명령>\"으로 켜야 쓸 수 있음\n", ()
        path, problem = card_from(form)
        if path is None:
            return 400, TEXT, problem + "\n", ()
        loaded: dict = {}

        def prepare() -> str:
            card = _read_card(path)
            entry = _entry(root, card["title"])
            if entry is None or entry["verdict"] != "연구" or entry["judged_by"] != "AI":
                raise ValueError("AI가 판정한 연구 항목만 자동 확인할 수 있음")
            fields = {"title": card["title"], "before": entry["verdict"],
                      "target": next_steps(entry["criteria"])["next"] or "시범", "mode": mode,
                      "week": path.parent.parent.name, "file": path.name, "run_dir": None}
            if mode == "agent":
                return {**fields, "command": shlex.join(agent_argv)}
            try:
                loaded["rules"] = load_rules(root / RULES_FILE)
            except RulesError as error:
                raise ValueError(f"규칙 파일 오류({RULES_FILE}): {error}") from None
            return {**fields, "command": None, "stage_names": RULE_STAGES}

        def work(job_id: str, progress) -> dict:
            run_dir = root / "admin-runs" / job_id
            jobs.get(job_id)["run_dir"] = str(run_dir)
            if mode == "rules":
                return run_rules(root, path, loaded["rules"], run_dir, now=now, progress=progress)
            return run_promote(root, path, agent_argv, zone, run_dir, now=now, progress=progress)

        job, problem = jobs.start(prepare, work)
        if job is None:
            if problem == "busy":
                return 409, TEXT, "다른 작업이 돌고 있음\n", ()
            if problem == "locked":
                return 409, TEXT, LOCK_BUSY + "\n", ()
            return 400, TEXT, problem + "\n", ()
        return 303, TEXT, "", (("Location", f"/job/{job['id']}?k={quote(key)}"),)

    def proof(form) -> tuple[int, str, str, tuple]:
        path, problem = card_from(form)
        if path is None:
            return 400, TEXT, problem + "\n", ()
        given = form.get("c", [])
        if any(value not in ("1", "2", "3", "4", "5") for value in given):
            return 400, TEXT, "체크리스트 값이 잘못됨\n", ()
        checked = {int(value) for value in given}
        if not checked:
            return 400, TEXT, "체크한 항목이 없음\n", ()
        with jobs.lock:
            if jobs.running() is not None:
                return 409, TEXT, "다른 작업이 돌고 있음\n", ()
            run_lock = take_run_lock(root, "admin")
            if run_lock is None:
                return 409, TEXT, LOCK_BUSY + "\n", ()
            saved = _guarded(root)
            try:
                entry = _entry(root, _read_card(path)["title"])
                if entry is None or entry["verdict"] != "시범" or entry["judged_by"] != "AI":
                    raise ValueError("AI가 판정한 시범 항목만 결과를 적을 수 있음")
                record_proof(root, path, proof_result(checked), proof_note(checked, form.get("note", [""])[0]),
                             (now or datetime.now().astimezone()).date())
                _apply_week(root, path.parent.parent.name, now)
            except Exception as error:
                _restore(root, saved)
                lines = str(error).splitlines()
                shown = lines[0] if lines and isinstance(error, ValueError) else "예상하지 못한 오류"
                return 400, TEXT, f"오류: {shown}\n", ()
            finally:
                release_run_lock(run_lock)
        return 303, TEXT, "", (("Location", f"/?k={quote(key)}#proof"),)

    def evidence(form) -> tuple[int, str, str, tuple]:
        path, problem = card_from(form)
        if path is None:
            return 400, TEXT, problem + "\n", ()
        try:
            values = operator_values(form)
        except ValueError as error:
            return 400, TEXT, f"{error}\n", ()
        if not values:
            return 400, TEXT, "적은 값이 없음\n", ()
        values["date"] = (now or datetime.now().astimezone()).date()
        with jobs.lock:
            if jobs.running() is not None:
                return 409, TEXT, "다른 작업이 돌고 있음\n", ()
            run_lock = take_run_lock(root, "admin")
            if run_lock is None:
                return 409, TEXT, LOCK_BUSY + "\n", ()
            try:
                entry = _entry(root, _read_card(path)["title"])
                if entry is None or entry["verdict"] != "연구" or entry["judged_by"] != "AI":
                    raise ValueError("AI가 판정한 연구 항목만 근거를 적을 수 있음")
                write_operator_evidence(evidence_path(root.resolve(), path.resolve()), values)
            except Exception as error:
                lines = str(error).splitlines()
                return 400, TEXT, f"오류: {lines[0] if lines and isinstance(error, ValueError) else '근거 파일을 쓰지 못함'}\n", ()
            finally:
                release_run_lock(run_lock)
        if form.get("then", [""])[0] == "rules":
            return promote({**form, "mode": ["rules"]})
        return 303, TEXT, "", (("Location", f"/?k={quote(key)}#promote"),)

    def rules_state() -> dict:
        try:
            return {"label": f"{RULES_FILE} v{load_rules(root / RULES_FILE)['version']}"}
        except RulesError as error:
            return {"error": str(error)}

    def all_evidence(cards: list[dict]) -> dict:
        out = {}
        for card in cards:
            try:
                out[(card["week"], card["file"])] = read_evidence(root / "issues" / card["week"] / "evidence"
                                                                  / (Path(card["file"]).stem + ".yaml"))
            except Exception:  # a broken evidence file must not break the page
                out[(card["week"], card["file"])] = {}
        return out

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
            if from_cookie:
                return (*guide[:3], (("Set-Cookie", f"{COOKIE}=; Max-Age=0; HttpOnly; SameSite=Strict; Path=/"),))
            return denied
        extra: tuple = ()
        if method == "GET":
            if not from_cookie:
                extra = (("Set-Cookie", f"{COOKIE}={key}; HttpOnly; SameSite=Strict; Path=/"),)
            if path == "/":
                cards = _all_cards(root)
                return 200, HTML, render_admin(load_radar(root / "radar.yaml"), cards, key, jobs.items,
                                             shlex.join(agent_argv) if agent_argv else "", rules_state(),
                                             all_evidence(cards)), extra
            if path.startswith("/job/") and JOB_ID.fullmatch(path[5:]) and jobs.get(path[5:]):
                job = jobs.get(path[5:])
                try:
                    entry = _entry(root, job["title"])
                except (OSError, ValueError):  # radar.yaml is being rewritten or was hand-broken
                    entry = None
                still_open = entry is not None and entry["verdict"] == "연구" and entry["judged_by"] == "AI"
                return 200, HTML, render_job(job, key, still_open), extra
            return 404, TEXT, "찾을 수 없음\n", ()
        origin = headers.get("Origin")
        if origin != f"http://127.0.0.1:{port}" and (origin is not None or from_cookie):
            return foreign
        if path == "/promote":
            return promote(form, parse_qs(split.query))
        if path == "/proof":
            return proof(form)
        if path == "/evidence":
            return evidence(form)
        return 404, TEXT, "찾을 수 없음\n", ()

    return make_app_server("127.0.0.1", port, app, HEADERS)


def run_admin(ctx, port: int, agent: str | None) -> int:
    """Open the operator page on 127.0.0.1 until Ctrl+C. Without `agent` only the rule check is offered."""
    argv = shlex.split(agent, posix=sys.platform != "win32") if agent else []
    argv = [part[1:-1] if len(part) > 1 and part[0] == part[-1] and part[0] in "\"'" else part for part in argv]
    key = secrets.token_urlsafe(24)
    try:
        server = make_admin_server(ctx.root, key, argv, _zone(ctx.root), None, port)
    except OSError as error:
        lines = str(error).strip().splitlines()
        raise ValueError(f"서버를 열 수 없음: 127.0.0.1:{port} ({lines[0] if lines else type(error).__name__})") from None
    print(f"운영자 화면: http://127.0.0.1:{server.server_address[1]}/?k={key} (멈추려면 Ctrl+C)", flush=True)
    try:
        print(f"자동 확인: 규칙({RULES_FILE} v{load_rules(ctx.root / RULES_FILE)['version']})", flush=True)
    except RulesError as error:
        print(f"자동 확인: 규칙 파일 오류({RULES_FILE}): {error}", flush=True)
    print(META_ON_NOTICE if network_allowed() else META_OFF_NOTICE, flush=True)
    print(f"에이전트로 확인: {agent}" if argv else '에이전트로 확인: 쓰지 않음(--agent "<명령>"으로 켠다)', flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0
