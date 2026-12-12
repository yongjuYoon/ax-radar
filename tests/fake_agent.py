"""A stand-in for the operator's coding agent. Reads the prompt on stdin; the mode is argv[1]: ok, slow, stray, broken, idle, proof, decided."""
import json
import re
import subprocess
import sys
import time
from pathlib import Path

mode = sys.argv[1]
prompt = sys.stdin.buffer.read().decode("utf-8")
card = Path(re.search(r"^카드: (.+)$", prompt, re.MULTILINE).group(1).strip())
steps = Path(re.search(r"^단계 기록: (.+)$", prompt, re.MULTILINE).group(1).strip())

if mode == "idle":
    sys.exit(0)
if mode == "slow":  # like ok, after a few seconds of output: for looking at the job page while it runs
    for number in range(1, 61):
        print(f"확인 중 {number}: 1차 출처와 저장소를 읽는다", flush=True)
        time.sleep(0.15)
data = card.read_bytes()
if mode == "broken":
    card.write_bytes(data.replace(b"---", b"xxx", 1))
else:
    card.write_bytes(data.replace("  clean: 모름".encode(), "  clean: 예".encode()))
if mode == "proof":
    card.write_bytes(card.read_bytes().replace("  proof: 모름".encode(), "  proof: 예".encode()))
if mode == "decided":
    card.write_bytes(card.read_bytes().replace("  usable: 예".encode(), "  usable: 아니오".encode()))
if mode == "outside":
    Path("notes.txt").write_bytes(b"changed by the agent\n")
if mode == "commit":
    for command in (["git", "add", "-A"], ["git", "commit", "-q", "-m", "agent commit"]):
        subprocess.run(command, check=True)
if mode == "linger":
    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    steps.parent.mkdir(parents=True, exist_ok=True)
    (steps.parent / "grandchild.pid").write_text(str(child.pid), encoding="utf-8")
    time.sleep(60)
if mode == "stray":
    other = card.parent / "second.md"
    other.write_bytes(other.read_bytes() + b"\nstray\n")
    Path("radar.yaml").write_bytes(Path("radar.yaml").read_bytes() + b"# stray\n")
    (card.parent / "third.md").write_bytes(b"new file\n")
steps.parent.mkdir(parents=True, exist_ok=True)
steps.write_text(json.dumps([{"step": "질문 5 clean", "result": "통과", "note": "갱신 확인"}], ensure_ascii=False),
                 encoding="utf-8")
