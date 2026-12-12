"""Stand-ins for `git` and `skillspector` in the rule check. argv[1] names the tool; the rest are its arguments.

Behaviour comes from environment variables so a test can set it with monkeypatch:
FAKE_TOOLS_LOG (calls are appended, one JSON list per line; a clone also appends ["env", {...}] with the git
variables it saw), FAKE_GIT (ok | fail | slow), FAKE_REPO (skill | skills | plugin | plain: what the clone holds),
FAKE_LICENSE (text of the LICENSE file; empty for none), FAKE_COMMIT (output of `git log -1 --format=%cI`),
FAKE_STRAY (a path the clone also writes, to play a tool that changes files it should not), FAKE_SCAN (path of a
JSON file written to standard output as is), FAKE_SCAN_MODE (ok | slow), FAKE_SCAN_EXIT (exit code after the report),
REAL_GIT (the real git; any other git command is passed to it).
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

GIT_VARIABLES = ("GIT_TERMINAL_PROMPT", "GCM_INTERACTIVE", "GIT_ASKPASS", "SSH_ASKPASS", "GIT_LFS_SKIP_SMUDGE")
MIT = "MIT License\n\nCopyright (c) 2026\n\nPermission is hereby granted, free of charge, to any person obtaining a copy\n"


def record(entry):
    if os.environ.get("FAKE_TOOLS_LOG"):
        with open(os.environ["FAKE_TOOLS_LOG"], "a", encoding="utf-8") as log:
            log.write(json.dumps(entry, ensure_ascii=False) + "\n")


tool, args = sys.argv[1], sys.argv[2:]

if tool == "git" and "clone" in args:
    record([tool, *args])
    record(["env", {name: os.environ.get(name) for name in GIT_VARIABLES}])
    mode = os.environ.get("FAKE_GIT", "ok")
    if mode == "fail":
        print("fatal: repository not found", file=sys.stderr)
        sys.exit(128)
    if mode == "slow":
        time.sleep(60)
    dest = Path(args[-1])
    dest.mkdir(parents=True)
    (dest / "README.md").write_text("fake\n", encoding="utf-8")
    license_text = os.environ.get("FAKE_LICENSE", MIT)
    if license_text:
        (dest / "LICENSE").write_text(license_text, encoding="utf-8")
    kind = os.environ.get("FAKE_REPO", "skill")
    if kind == "skill":
        (dest / "SKILL.md").write_text("---\nname: x\n---\n", encoding="utf-8")
    elif kind == "skills":
        (dest / "skills" / "a").mkdir(parents=True)
    elif kind == "plugin":
        (dest / ".claude-plugin").mkdir()
        (dest / ".claude-plugin" / "plugin.json").write_text("{}", encoding="utf-8")
    (dest / ".git").mkdir()
    (dest / ".git" / "objects").mkdir()
    locked = dest / ".git" / "objects" / "pack.idx"
    locked.write_bytes(b"x")
    locked.chmod(0o444)  # git's objects are read-only; cleaning up must cope
    if os.environ.get("FAKE_STRAY"):
        Path(os.environ["FAKE_STRAY"]).write_text("changed by a tool\n", encoding="utf-8")
    sys.exit(0)
if tool == "git" and "log" in args and "-1" in args:
    record([tool, *args])
    print("warning: a line on stderr", file=sys.stderr)
    print(os.environ.get("FAKE_COMMIT", "2026-12-01T10:00:00+09:00"))
    sys.exit(0)
if tool == "git":
    sys.exit(subprocess.run([os.environ["REAL_GIT"], *args]).returncode)
if tool == "skillspector" and args[:1] == ["scan"]:
    record([tool, *args])
    report = Path(os.environ["FAKE_SCAN"]).read_bytes()
    if "--output" in args:  # the real tool refuses --output on Windows; the report is read from stdout
        print("Error: Safe file output is unsupported on this platform.", file=sys.stderr)
        sys.exit(1)
    if os.environ.get("FAKE_SCAN_MODE") == "slow":
        time.sleep(60)
    print("scanning...", file=sys.stderr)
    sys.stdout.buffer.write(report)
    sys.stdout.flush()
    sys.exit(int(os.environ.get("FAKE_SCAN_EXIT", "0")))
print(f"fake {tool}: unexpected arguments {args}", file=sys.stderr)
sys.exit(2)
