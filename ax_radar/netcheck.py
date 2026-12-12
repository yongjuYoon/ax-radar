"""Data-out check: look through a downloaded source tree for telemetry, external model APIs and other external hosts.

Reads text files only and never touches the network. The result is evidence, not a verdict.
"""
import re
from pathlib import Path

SKIP_DIRS = {".git", "node_modules", "vendor", "dist", "test", "tests", "__tests__", "testdata"}
SKIP_FILES = {"package-lock.json", "go.sum", "yarn.lock", "pnpm-lock.yaml", "poetry.lock", "cargo.lock"}
TOP_HOSTS = 20

TELEMETRY = (
    ("PostHog", r"posthog"),
    ("Segment", r"analytics-node|segment\.io|cdn\.segment\.com|@segment/|analytics\.js"),
    ("Mixpanel", r"mixpanel"),
    ("Amplitude", r"amplitude"),
    ("Sentry", r"sentry[_-]sdk|@sentry/|sentry\.io|sentry_dsn"),
    ("Bugsnag", r"bugsnag"),
    ("Rollbar", r"rollbar"),
    ("Datadog RUM", r"datadog[-/]rum|@datadog/browser-rum|dd_rum|datadogrum"),
    ("Application Insights", r"applicationinsights|application\s+insights"),
    ("Google Analytics", r"google-analytics|googletagmanager|\bgtag\b|\bga\(\s*['\"]create"),
    ("Statsig", r"statsig"),
    ("LaunchDarkly", r"launchdarkly"),
    ("OpenTelemetry exporter", r"otel_exporter|opentelemetry[\w.-]*exporter|\botlp\b"),
    ("Plausible", r"plausible"),
    ("telemetry", r"(?<![\w-])telemetry[\"']?\s*[:=(]"),
)
TELEMETRY_RE = [(name, re.compile(pattern, re.IGNORECASE)) for name, pattern in TELEMETRY]
OPT_OUT = (
    ("DO_NOT_TRACK", r"do_not_track"),
    ("--no-telemetry", r"--no-telemetry"),
    ("TELEMETRY_DISABLED", r"telemetry_disabled"),
    ("telemetry off", r"telemetry\s+off\b"),
)
OPT_OUT_RE = [(name, re.compile(pattern, re.IGNORECASE)) for name, pattern in OPT_OUT]

MODEL_HOSTS = ("api.openai.com", "api.anthropic.com", "generativelanguage.googleapis.com", "api.mistral.ai",
               "api.cohere.ai", "api.cohere.com", "api.groq.com", "openrouter.ai", "api.deepseek.com",
               "api.together.xyz", "api.x.ai", "api.perplexity.ai", "api.fireworks.ai", "api.replicate.com",
               "api-inference.huggingface.co", "openai.azure.com")
# Hosts that only appear as links, docs, badges, schemas or package registries.
IGNORED_HOSTS = ("github.com", "githubusercontent.com", "github.io", "githubassets.com", "localhost", "example.com",
                 "example.org", "example.net", "w3.org", "json-schema.org", "schemas.xmlsoap.org", "xmlns.com",
                 "schemas.microsoft.com", "purl.org", "shields.io", "npmjs.org", "npmjs.com", "yarnpkg.com",
                 "pypi.org", "pythonhosted.org", "readthedocs.io", "wikipedia.org", "creativecommons.org",
                 "opensource.org", "apache.org", "gnu.org", "python.org", "nodejs.org", "stackoverflow.com",
                 "youtube.com", "twitter.com", "x.com", "linkedin.com", "medium.com", "docs.anthropic.com",
                 "anthropic.com", "claude.ai", "code.claude.com", "modelcontextprotocol.io")
URL_RE = re.compile(r"https?://([A-Za-z0-9][A-Za-z0-9.-]*)", re.IGNORECASE)
IPV4_RE = re.compile(r"^\d{1,3}(?:\.\d{1,3}){3}$")


def _on_host(host: str, names: tuple[str, ...]) -> bool:
    return any(host == name or host.endswith("." + name) for name in names)


def _private_ip(host: str) -> bool:
    parts = [int(part) for part in host.split(".")]
    if any(part > 255 for part in parts):
        return True
    a, b = parts[0], parts[1]
    return a in (0, 10, 127) or (a == 169 and b == 254) or (a == 172 and 16 <= b <= 31) or (a == 192 and b == 168)


def _text(path: Path, max_bytes: int) -> str | None:
    """File text, or None for a symlink, an oversize file, a binary file or one that cannot be read."""
    try:
        if path.is_symlink() or path.stat().st_size > max_bytes:
            return None
        data = path.read_bytes()
    except OSError:
        return None
    if b"\x00" in data[:8192]:
        return None
    return data.decode("utf-8", errors="replace")


def _files(src: Path):
    """Regular files under `src`, in name order; links are not followed and skipped folders are not entered."""
    stack = [src]
    while stack:
        folder = stack.pop()
        try:
            entries = sorted(folder.iterdir(), reverse=True)
        except OSError:
            continue
        for entry in entries:
            if entry.is_symlink():
                continue
            if entry.is_dir():
                if entry.name.lower() not in SKIP_DIRS:
                    stack.append(entry)
            elif entry.is_file():
                yield entry


def scan_tree(src: Path, max_bytes: int = 1_048_576) -> dict:
    """Signals of data leaving the machine found in the text files under `src`."""
    telemetry: set[str] = set()
    model_hosts: set[str] = set()
    opt_out: set[str] = set()
    counts: dict[str, int] = {}
    files = 0
    for path in _files(Path(src)):
        name = path.name
        if name.lower() in SKIP_FILES or name.lower().endswith(".lock"):
            continue
        text = _text(path, max_bytes)
        if text is None:
            continue
        files += 1
        telemetry.update(label for label, pattern in TELEMETRY_RE if pattern.search(text))
        opt_out.update(label for label, pattern in OPT_OUT_RE if pattern.search(text))
        for match in URL_RE.finditer(text):
            host = match.group(1).lower().rstrip(".-")
            if "." not in host:
                continue
            if _on_host(host, MODEL_HOSTS):
                model_hosts.add(host)
            elif IPV4_RE.match(host):
                if not _private_ip(host):
                    counts[host] = counts.get(host, 0) + 1
            elif not _on_host(host, IGNORED_HOSTS):
                counts[host] = counts.get(host, 0) + 1
    top = sorted(counts, key=lambda host: (-counts[host], host))[:TOP_HOSTS]
    hosts = sorted(top)
    return {"checked": "예", "files": files, "telemetry": sorted(telemetry), "model_hosts": sorted(model_hosts),
            "hosts": hosts, "opt_out": sorted(opt_out), "signals": len(telemetry) + len(model_hosts) + len(hosts)}
