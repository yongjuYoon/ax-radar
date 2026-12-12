"""A stand-in for the operator's coding agent. Reads the prompt on stdin; the mode is argv[1]: ok, stray, broken, idle."""
import json
import re
import sys
from pathlib import Path

mode = sys.argv[1]
prompt = sys.stdin.buffer.read().decode("utf-8")
card = Path(re.search(r"^카드: (.+)$", prompt, re.MULTILINE).group(1).strip())
steps = Path(re.search(r"^단계 기록: (.+)$", prompt, re.MULTILINE).group(1).strip())

if mode == "idle":
    sys.exit(0)
data = card.read_bytes()
if mode == "broken":
    card.write_bytes(data.replace(b"---", b"xxx", 1))
else:
    card.write_bytes(data.replace("  clean: 모름".encode(), "  clean: 예".encode()))
if mode == "stray":
    other = card.parent / "second.md"
    other.write_bytes(other.read_bytes() + b"\nstray\n")
    Path("radar.yaml").write_bytes(Path("radar.yaml").read_bytes() + b"# stray\n")
    (card.parent / "third.md").write_bytes(b"new file\n")
steps.parent.mkdir(parents=True, exist_ok=True)
steps.write_text(json.dumps([{"step": "질문 5 clean", "result": "통과", "note": "갱신 확인"}], ensure_ascii=False),
                 encoding="utf-8")
