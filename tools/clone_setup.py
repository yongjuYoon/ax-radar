"""Set up this clone: hooks path, sealed push address for public remotes, egress check.

Standard library only. It must run before the package is installed, so it carries its
own copy of the public-host rules in ax_radar/egress.py (a test pins the two together).
It always exits 0 so a session start hook never blocks a session.
"""
import argparse
import os
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlparse

PUBLIC_GIT_HOSTS = ("github.com", "gitlab.com", "bitbucket.org")
SEALED = "DISABLED"
ZONES = ("public", "internal")



def remote_host(url: str) -> str:
    """Lowercase host of a git address, or "" when it has no readable host."""
    url = url.strip()
    if "://" in url:
        try:
            return (urlparse(url).hostname or "").lower().rstrip(".")
        except ValueError:
            return ""
    head, colon, _ = url.partition(":")
    host = head.rpartition("@")[2]  # the text after the last @ before the first colon
    if colon and "/" not in head and len(host) > 1 and not url[len(head) + 1:].startswith("//"):
        return host.lower().rstrip(".")  # one letter would be a Windows drive
    return ""


def is_public(host: str) -> bool:
    return any(host == public or host.endswith("." + public) for public in PUBLIC_GIT_HOSTS)


def _git(root: Path, *args: str) -> subprocess.CompletedProcess:
    """Run git in `root`. Raises OSError when git cannot be executed."""
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace")


def _first_line(text: str) -> str:
    lines = text.strip().splitlines()
    return lines[0].strip() if lines else ""


def _own_repo(root: Path) -> tuple[bool, str]:
    """(True, "") when `root` is the top of its own repository, else (False, git's first error line)."""
    done = _git(root, "rev-parse", "--show-toplevel")
    if done.returncode != 0 or not done.stdout.strip():
        return False, _first_line(done.stderr)
    try:
        return os.path.samefile(done.stdout.strip(), root), ""
    except OSError:
        return False, ""


def _push_urls(root: Path, name: str) -> list[str] | None:
    """Push addresses of a remote, or None when git cannot report them."""
    done = _git(root, "remote", "get-url", "--push", "--all", name)
    return done.stdout.split() if done.returncode == 0 else None


def _seal(root: Path, name: str) -> None:
    _git(root, "config", "--unset-all", f"remote.{name}.pushurl")
    _git(root, "config", "--add", f"remote.{name}.pushurl", SEALED)


def _check_interpreter(root: Path) -> str:
    """The repository's own virtual-environment Python when it exists, else the running one."""
    for relative in (".venv/Scripts/python.exe", ".venv/bin/python"):
        candidate = root / relative
        if candidate.is_file():
            return str(candidate)
    return sys.executable


def _run_egress_check(root: Path) -> str:
    fallback = '점검을 돌리지 못함: pip install -e ".[dev]" 뒤에 ax-radar egress-check'
    try:
        done = subprocess.run([_check_interpreter(root), "-m", "ax_radar", "--root", str(root), "egress-check"],
                              capture_output=True, text=True, encoding="utf-8", errors="replace")
    except OSError:
        return fallback
    if done.returncode not in (0, 1) or not done.stdout.strip():
        return fallback
    return done.stdout.rstrip("\n")


def _setup(args, root: Path) -> None:
    try:
        own, reason = _own_repo(root)
    except OSError:
        print("git을 찾지 못함: 설정을 바꾸지 않음")
        return
    if not own:
        print("git 저장소가 아님: 설정을 바꾸지 않음" + (f" ({reason})" if reason else ""))
        return

    done: list[str] = []
    stored = _git(root, "config", "--local", "axradar.zone").stdout.strip()
    if args.zone and args.zone != stored:
        _git(root, "config", "--local", "axradar.zone", args.zone)
        done.append(f"구역 기록: {args.zone}")
    zone = args.zone or (stored if stored in ZONES else "internal")

    if _git(root, "config", "core.hooksPath").stdout.strip() != ".githooks":
        _git(root, "config", "core.hooksPath", ".githooks")
        done.append("훅 경로 맞춤: .githooks")

    for name in _git(root, "remote").stdout.split():
        urls = _push_urls(root, name)
        if urls is None:
            done.append(f"푸시 주소 확인 실패: {name}")
        elif zone == "internal":
            public = [host for host in dict.fromkeys(remote_host(url) for url in urls) if is_public(host)]
            if public:
                _seal(root, name)
                if _push_urls(root, name) == [SEALED]:
                    done.append(f"푸시 막음: {name} → {public[0]} (공개 구역이면 python3 tools/clone_setup.py --zone public, Windows는 python tools/clone_setup.py --zone public)")
                else:
                    done.append(f"푸시 막기 실패: {name} (git 설정을 쓰지 못함)")
        elif _git(root, "config", "--get-all", f"remote.{name}.pushurl").stdout.split() == [SEALED]:
            _git(root, "config", "--unset-all", f"remote.{name}.pushurl")
            done.append(f"푸시 풂: {name}")

    print("\n".join(done) if done else f"설정 확인: 바꿀 것 없음 (구역 {zone})")
    print(_run_egress_check(root))
    print("개발 절차: docs/process/DEVELOPMENT.md")
    print("도구 기록: docs/tool-log/README.md")


def main(argv=None, root=None) -> int:
    try:
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8")
        parser = argparse.ArgumentParser(prog="clone_setup.py")
        parser.add_argument("--zone", choices=ZONES)
        args = parser.parse_args(argv)
        _setup(args, Path(root) if root is not None else Path(__file__).resolve().parent.parent)
    except SystemExit:
        raise
    except Exception as error:  # a session hook must never block a session
        message = _first_line(str(error))
        print(f"설정 스크립트 오류: {type(error).__name__}: {message}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
