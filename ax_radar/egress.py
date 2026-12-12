"""Report whether a clone is sealed. Reads `.git/config` as text; never runs git."""
import re
from urllib.parse import urlparse

from ax_radar.collect import NETWORK_ENV

PUBLIC_GIT_HOSTS = ("github.com", "gitlab.com", "bitbucket.org")
TOKEN_ENVS = ("GITHUB_TOKEN", "GH_TOKEN")

_SECTION = re.compile(r'^\[\s*([^\s".\]]+)(?:\s+"(.*)"|\.([^\]]*))?\s*\]')
_KEY_VALUE = re.compile(r"^([A-Za-z][\w-]*)\s*=\s*(.*?)\s*$")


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


def git_sections(config_text: str) -> list[tuple[str, str, dict[str, list[str]]]]:
    sections: list[tuple[str, str, dict[str, list[str]]]] = []
    for raw in config_text.splitlines():
        line = raw.strip()
        if not line or line[0] in "#;":
            continue
        header = _SECTION.match(line)
        if header:
            sections.append((header.group(1).lower(), header.group(2) or header.group(3) or "", {}))
            continue
        pair = _KEY_VALUE.match(line)
        if pair and sections:
            value = pair.group(2)
            if len(value) >= 2 and value[0] == value[-1] == '"':
                value = value[1:-1]
            sections[-1][2].setdefault(pair.group(1).lower(), []).append(value)
    return sections


def check_egress(env: dict[str, str], git_config: str | None, has_git: bool) -> list[tuple[bool, str]]:
    lines: list[tuple[bool, str]] = []
    if env.get(NETWORK_ENV) == "1":
        # Reading public sources is allowed in-house too; this is not a path that sends internal data out.
        lines.append((False, f"[허용] 공개 자료 읽기 허용 변수: {NETWORK_ENV}=1 (공개 자료만 읽는다)"))
    else:
        lines.append((False, f"[막힘] 공개 자료 읽기 허용 변수: {NETWORK_ENV} 꺼짐"))
    tokens = [name for name in TOKEN_ENVS if env.get(name)]
    lines.extend((True, f"[열림] 토큰 변수: {name} 있음") for name in tokens)
    if not tokens:
        lines.append((False, "[막힘] 토큰 변수: 없음"))
    if not has_git:
        lines.append((False, "[막힘] 원격 저장소 푸시: git 저장소가 아님"))
        return lines
    if git_config is None:
        lines.append((True, "[열림] 원격 저장소 푸시: .git/config를 읽을 수 없어 확인하지 못함"))
        return lines
    opened: list[tuple[bool, str]] = []
    sections = git_sections(git_config)
    for _, name, values in sorted((s for s in sections if s[0] == "remote"), key=lambda s: s[1]):
        addresses = values.get("pushurl") or values.get("url", [])
        hosts = dict.fromkeys(remote_host(address) for address in addresses)
        opened.extend((True, f"[열림] 원격 저장소 푸시: {name} → {host}") for host in hosts if is_public(host))
    for kind, name, _ in sections:
        if kind == "url" and is_public(remote_host(name)):
            opened.append((True, f"[열림] 주소 바꿔 쓰기 규칙: {remote_host(name)}"))
    if any(kind in ("include", "includeif") and values.get("path") for kind, _, values in sections):
        opened.append((True, "[열림] 설정 포함 규칙: 포함된 파일을 확인하지 못함"))
    lines.extend(opened or [(False, "[막힘] 원격 저장소 푸시: 공개 호스트로 가는 푸시 주소 없음")])
    return lines
