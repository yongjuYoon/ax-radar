"""Stand-ins for `git` and `skillspector` in the rule check. argv[1] names the tool; the rest are its arguments.

Behaviour comes from environment variables so a test can set it with monkeypatch:
FAKE_TOOLS_LOG (calls are appended, one JSON list per line), FAKE_GIT (ok | fail), FAKE_LICENSE (first line of the
LICENSE file; empty for none), FAKE_COMMIT (output of `git log -1 --format=%cI`), FAKE_SCAN (path of a JSON file
written to standard output as is).
"""
import json
import os
import sys
from pathlib import Path

tool, args = sys.argv[1], sys.argv[2:]
if os.environ.get("FAKE_TOOLS_LOG"):
    with open(os.environ["FAKE_TOOLS_LOG"], "a", encoding="utf-8") as log:
        log.write(json.dumps([tool, *args], ensure_ascii=False) + "\n")

if tool == "git" and args[:1] == ["clone"]:
    if os.environ.get("FAKE_GIT", "ok") == "fail":
        print("fatal: repository not found", file=sys.stderr)
        sys.exit(128)
    dest = Path(args[-1])
    dest.mkdir(parents=True)
    (dest / "README.md").write_text("fake\n", encoding="utf-8")
    license_line = os.environ.get("FAKE_LICENSE", "MIT License")
    if license_line:
        (dest / "LICENSE").write_text(f"{license_line}\n\nCopyright (c) 2026\n", encoding="utf-8")
    sys.exit(0)
if tool == "git" and "log" in args:
    print(os.environ.get("FAKE_COMMIT", "2026-12-01T10:00:00+09:00"))
    sys.exit(0)
if tool == "skillspector" and args[:1] == ["scan"]:
    report = Path(os.environ["FAKE_SCAN"]).read_bytes()
    if "--output" in args:  # the real tool refuses --output on Windows; the report is read from stdout
        print("Error: Safe file output is unsupported on this platform.", file=sys.stderr)
        sys.exit(1)
    print("scanning...", file=sys.stderr)
    sys.stdout.buffer.write(report)
    sys.exit(0)
print(f"fake {tool}: unexpected arguments {args}", file=sys.stderr)
sys.exit(2)
