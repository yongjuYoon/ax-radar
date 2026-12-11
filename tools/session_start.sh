#!/bin/sh
# Claude Code SessionStart hook: sets this clone up. Never fails the session.
cd "$(dirname "$0")/.." || exit 0
py=""
for candidate in python python3 py; do
  if "$candidate" -c "" >/dev/null 2>&1; then
    py=$candidate
    break
  fi
done
if [ -z "$py" ]; then
  echo "복제본 설정을 돌릴 수 없음: python이 없음"
  exit 0
fi
"$py" tools/clone_setup.py
exit 0
