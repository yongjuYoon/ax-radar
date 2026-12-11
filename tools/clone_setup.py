"""Set up this clone: hooks path, sealed push address for public remotes, egress check.

Standard library only. It must run before the package is installed, so it carries its
own copy of the public-host rules in ax_radar/egress.py (a test pins the two together).
It always exits 0 so a session start hook never blocks a session.
"""
import argparse
import os
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlparse

PUBLIC_GIT_HOSTS = ("github.com", "gitlab.com", "bitbucket.org")
SEALED = "DISABLED"
ZONES = ("public", "internal")

_SCP_LIKE = re.compile(r"^(?:[^@/:]+@)?([^@/:]+):(?!//)")


def remote_host(url: str) -> str:
    """Lowercase host of a git address, or "" when it has no readable host."""
    url = url.strip()
    if "://" in url:
        try:
            return (urlparse(url).hostname or "").lower().rstrip(".")
        except ValueError:
            return ""
    match = _SCP_LIKE.match(url)
    if match and len(match.group(1)) > 1:  # one letter is a Windows drive
        return match.group(1).lower().rstrip(".")
    return ""


def is_public(host: str) -> bool:
    return any(host == public or host.endswith("." + public) for public in PUBLIC_GIT_HOSTS)


def _git(root: Path, *args: str) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, encoding="utf-8")
    except OSError:
        return subprocess.CompletedProcess(args, 127, "", "git not found")


def _own_repo(root: Path) -> bool:
    done = _git(root, "rev-parse", "--show-toplevel")
    if done.returncode != 0 or not done.stdout.strip():
        return False
    try:
        return os.path.samefile(done.stdout.strip(), root)
    except OSError:
        return False


def _push_urls(root: Path, name: str) -> list[str]:
    done = _git(root, "remote", "get-url", "--push", "--all", name)
    return done.stdout.split() if done.returncode == 0 else []


def _seal(root: Path, name: str) -> None:
    _git(root, "config", "--unset-all", f"remote.{name}.pushurl")
    _git(root, "config", "--add", f"remote.{name}.pushurl", SEALED)


def _run_egress_check(root: Path) -> str:
    try:
        done = subprocess.run([sys.executable, "-m", "ax_radar", "--root", str(root), "egress-check"],
                              capture_output=True, text=True, encoding="utf-8")
    except OSError:
        done = None
    if done is None or done.returncode not in (0, 1):
        return '점검을 돌리지 못함: pip install -e ".[dev]" 뒤에 ax-radar egress-check'
    return done.stdout.rstrip("\n")


def main(argv=None, root=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(prog="clone_setup.py")
    parser.add_argument("--zone", choices=ZONES)
    args = parser.parse_args(argv)
    root = Path(root) if root is not None else Path(__file__).resolve().parent.parent

    if not _own_repo(root):
        print("git 저장소가 아님: 설정을 바꾸지 않음")
        return 0

    done: list[str] = []
    stored = _git(root, "config", "axradar.zone").stdout.strip()
    if args.zone and args.zone != stored:
        _git(root, "config", "axradar.zone", args.zone)
        done.append(f"구역 기록: {args.zone}")
    zone = args.zone or (stored if stored in ZONES else "internal")

    if _git(root, "config", "core.hooksPath").stdout.strip() != ".githooks":
        _git(root, "config", "core.hooksPath", ".githooks")
        done.append("훅 경로 맞춤: .githooks")

    for name in _git(root, "remote").stdout.split():
        urls = _push_urls(root, name)
        if zone == "internal":
            hosts = list(dict.fromkeys(remote_host(url) for url in urls))
            public = [host for host in hosts if is_public(host)]
            if public:
                _seal(root, name)
                done.append(f"푸시 막음: {name} → {public[0]} (공개 구역이면 python tools/clone_setup.py --zone public)")
        elif _git(root, "config", "--get-all", f"remote.{name}.pushurl").stdout.split() == [SEALED]:
            _git(root, "config", "--unset-all", f"remote.{name}.pushurl")
            done.append(f"푸시 풂: {name}")

    print("\n".join(done) if done else f"설정 확인: 바꿀 것 없음 (구역 {zone})")
    print(_run_egress_check(root))
    print("개발 절차: docs/process/DEVELOPMENT.md")
    print("도구 기록: docs/tool-log/README.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
