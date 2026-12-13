"""Stand-ins for `git`, `skillspector`, `osv-scanner` and Application Inspector in the rule check.

argv[1] names the tool; the rest are its arguments. Behaviour comes from environment variables so a test can set it
with monkeypatch:
FAKE_TOOLS_LOG (calls are appended, one JSON list per line; a clone also appends ["env", {...}] with the git
variables it saw), FAKE_GIT (ok | fail | slow), FAKE_REPO (what the clone holds: skill = SKILL.md at the root,
skills = skills/a and skills/b, plugin = plugin.json and skills/c, multi = skills/a, skills/b and plugins/p/skills/c,
many = 40 skills under skills/, rootdirs = a, b and skills/c, marketplace = marketplace.json and plugins/p/skills/c, emptyskills = an empty
skills/a folder, plain = none), FAKE_NET (text of an app.js the clone also holds),
FAKE_LICENSE (text of the LICENSE file; empty for none), FAKE_COMMIT (output of `git log -1 --format=%cI`),
FAKE_STRAY (a path the clone also writes, to play a tool that changes files it should not), FAKE_SCAN (path of a
JSON file written to standard output as is), FAKE_SCAN_MODE (ok | slow), FAKE_SCAN_EXIT (exit code after the report),
FAKE_NOISE (a number of long lines SkillSpector writes to standard error first),
FAKE_OSV (path of the OSV-Scanner JSON report; `{"results": []}` when unset), FAKE_OSV_EXIT (its exit code),
FAKE_OSV_MODE (ok | nopkg: nothing on standard output and exit 128, as the real tool does without lockfiles),
FAKE_APPINSPECTOR (path of the Application Inspector JSON report), FAKE_APPINSPECTOR_EXIT (its exit code),
REAL_GIT (the real git; any other git command is passed to it).
"""
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

GIT_VARIABLES = ("GIT_TERMINAL_PROMPT", "GCM_INTERACTIVE", "GIT_ASKPASS", "SSH_ASKPASS", "GIT_LFS_SKIP_SMUDGE")
MIT = "MIT License\n\nCopyright (c) 2026\n\nPermission is hereby granted, free of charge, to any person obtaining a copy\n"
SKILLS = {"skill": [""], "skills": ["skills/a", "skills/b"], "plugin": ["skills/c"],
          "multi": ["skills/a", "skills/b", "plugins/p/skills/c"], "many": [f"skills/s{i:02d}" for i in range(40)],
          "marketplace": ["plugins/p/skills/c"], "rootdirs": ["a", "b", "skills/c"]}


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
    for rel in SKILLS.get(kind, []):
        (dest / rel).mkdir(parents=True, exist_ok=True)
        (dest / rel / "SKILL.md").write_text("---\nname: x\n---\n", encoding="utf-8")
    if kind == "emptyskills":
        (dest / "skills" / "a").mkdir(parents=True)
    if kind in ("plugin", "marketplace"):
        (dest / ".claude-plugin").mkdir()
        name = "plugin.json" if kind == "plugin" else "marketplace.json"
        (dest / ".claude-plugin" / name).write_text("{}", encoding="utf-8")
    if os.environ.get("FAKE_NET"):
        (dest / "app.js").write_text(os.environ["FAKE_NET"], encoding="utf-8")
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
    for index in range(int(os.environ.get("FAKE_NOISE", "0"))):
        print(f"noise {index:03d} <b>\x1b[31mred\x1b[0m " + "y" * 500, file=sys.stderr)
    print("scanning...", file=sys.stderr)
    sys.stdout.buffer.write(report)
    sys.stdout.flush()
    sys.exit(int(os.environ.get("FAKE_SCAN_EXIT", "0")))
if tool == "osv-scanner" and args[:2] == ["scan", "source"]:
    record([tool, *args])
    print("Scanning dir ...", file=sys.stderr)
    if os.environ.get("FAKE_OSV_MODE") == "nopkg":
        print("No package sources found, --help for usage information.", file=sys.stderr)
        sys.exit(128)
    path = os.environ.get("FAKE_OSV")
    sys.stdout.buffer.write(Path(path).read_bytes() if path else b'{"results": []}')
    sys.stdout.flush()
    sys.exit(int(os.environ.get("FAKE_OSV_EXIT", "0")))
if tool in ("ApplicationInspector.CLI", "appinspector") and args[:1] == ["analyze"]:
    record([tool, *args])
    print("[INF] Analyze command completed")
    if os.environ.get("FAKE_APPINSPECTOR"):
        shutil.copyfile(os.environ["FAKE_APPINSPECTOR"], args[args.index("-o") + 1])
    sys.exit(int(os.environ.get("FAKE_APPINSPECTOR_EXIT", "0")))
print(f"fake {tool}: unexpected arguments {args}", file=sys.stderr)
sys.exit(2)
