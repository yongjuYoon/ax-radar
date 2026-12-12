"""Process gate: fail when protected files changed without a development record or tests.

Usage: python3 tools/process_gate.py <base> <head>
"""
import re
import subprocess
import sys
from collections.abc import Callable

OPERATIONAL_DIRS = ("data/", "issues/", "docs/superpowers/", "docs/tool-log/")
OPERATIONAL_FILES = ("RADAR.md", "radar.yaml", "sources.yaml", "CONTEXT.md", "README.md")
RECORDS_DIR = "docs/superpowers/records/"
LANES = ("feature", "fix")


def is_protected(path: str) -> bool:
    return not (path.startswith(OPERATIONAL_DIRS) or path in OPERATIONAL_FILES)


def parse_front(text: str) -> dict[str, str] | None:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None
    try:
        end = next(i for i in range(1, len(lines)) if lines[i].strip() == "---")
    except StopIteration:
        return None
    front: dict[str, str] = {}
    for line in lines[1:end]:
        match = re.match(r"^([A-Za-z_][\w-]*):(.*)$", line)
        if match:
            front[match.group(1)] = match.group(2).strip().strip("\"'").strip()
    return front


def _summary(paths: list[str]) -> str:
    return f"{sorted(paths)[0]} 등 {len(paths)}개"


def _is_record(status: str, path: str) -> bool:
    return (path.startswith(RECORDS_DIR) and path.endswith(".md")
            and path != RECORDS_DIR + "TEMPLATE.md" and status != "D")


def _is_new_record(status: str, path: str) -> bool:
    return status == "A" and _is_record(status, path)


def check(changed: list[tuple[str, str]], read: Callable[[str], str | None]) -> list[str]:
    problems: list[str] = []
    protected = [path for _, path in changed if is_protected(path)]
    records = sorted(path for status, path in changed if _is_record(status, path))
    new_records = [path for status, path in changed if _is_new_record(status, path)]
    if protected and not new_records:
        problems.append(f"개발 기록이 없음: 보호 경로가 바뀌었다 ({_summary(protected)})")
    for path in records:
        front = parse_front(read(path) or "")
        if front is None:
            problems.append(f"{path}: 머리말을 읽을 수 없음")
            continue
        if front.get("lane") not in LANES:
            problems.append(f"{path}: lane: feature 또는 fix여야 함")
        for key in ("review", "tests"):
            if not front.get(key):
                problems.append(f"{path}: {key}: 비어 있음")
        if front.get("lane") == "feature":
            for key in ("spec", "plan"):
                value = front.get(key)
                if not value:
                    problems.append(f"{path}: {key}: 비어 있음")
                elif read(value) is None:
                    problems.append(f"{path}: {key}: 파일이 없음: {value}")
    code = [path for _, path in changed
            if path.startswith(("ax_radar/", "tools/")) and path.endswith(".py")]
    tests = [path for status, path in changed if path.startswith("tests/") and status != "D"]
    if code and not tests:
        problems.append(f"테스트 변경이 없음: 코드가 바뀌었다 ({_summary(code)})")
    return problems


def git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-c", "core.quotepath=false", *args],
                          capture_output=True, text=True, encoding="utf-8")


def resolve_base(base: str, head: str) -> str | None:
    if base.strip("0") and git("cat-file", "-e", f"{base}^{{commit}}").returncode == 0:
        return base
    merged = git("merge-base", "origin/main", head)
    if merged.returncode == 0:
        found = merged.stdout.strip()
        current = git("rev-parse", head)
        if found and current.returncode == 0 and found != current.stdout.strip():
            return found
    return None


def parse_name_status(output: str) -> list[tuple[str, str]]:
    """Parse `git diff -z --name-status` output: status and path alternate, NUL-separated."""
    fields = output.split("\0")
    return [(fields[i][:1], fields[i + 1]) for i in range(0, len(fields) - 1, 2) if fields[i]]


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("사용법: process_gate.py <base> <head>", file=sys.stderr)
        return 2
    head = argv[1]
    if argv[0].strip("0") and git("cat-file", "-e", f"{argv[0]}^{{commit}}").returncode != 0:
        print(f"절차 위반: 기준 커밋을 찾을 수 없음: {argv[0]}", file=sys.stderr)
        return 1
    base = resolve_base(argv[0], head)
    if base is None:
        print("절차 검사 건너뜀: 기준 커밋이 없음")
        return 0
    merged = git("merge-base", base, head)
    start = merged.stdout.strip() if merged.returncode == 0 and merged.stdout.strip() else base
    diff = git("diff", "-z", "--name-status", "--no-renames", start, head)
    if diff.returncode != 0:
        print(f"절차 위반: 변경 목록을 읽을 수 없음: {diff.stderr.strip()}", file=sys.stderr)
        return 1
    changed = parse_name_status(diff.stdout)

    def read(path: str) -> str | None:
        if git("cat-file", "-t", f"{head}:{path}").stdout.strip() != "blob":
            return None
        shown = git("show", f"{head}:{path}")
        return shown.stdout if shown.returncode == 0 else None

    problems = check(changed, read)
    for problem in problems:
        print(f"절차 위반: {problem}", file=sys.stderr)
    if problems:
        return 1
    print("절차 검사 통과")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
