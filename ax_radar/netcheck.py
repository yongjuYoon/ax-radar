"""Data-out check: look through a downloaded source tree for telemetry, external model APIs and other external hosts.

Reads text files only and never touches the network. The result is evidence, not a verdict. Only code and
configuration count as signals; docs and tests do not (what docs name is listed apart as `doc_mentions`). For a skill
or plugin the markdown is the program, so SKILL.md, markdown under commands/, agents/, hooks/ and prompts/ folders, and
any markdown in a folder that holds a SKILL.md count as code.
"""
import re
import time
from pathlib import Path

SKIP_DIRS = {".git", "node_modules", "vendor", "dist"}
SKIP_FILES = {"package-lock.json", "go.sum", "yarn.lock", "pnpm-lock.yaml", "poetry.lock", "cargo.lock"}
TEST_DIRS = {"test", "tests", "__tests__", "testdata"}
SPEC_DIRS = {"spec", "specs"}  # tests only at the top level or under a test folder
DOC_DIRS = {"docs", "doc", "documentation"}
DOC_EXTS = {".md", ".mdx", ".rst", ".txt", ".adoc"}
MARKDOWN_EXTS = {".md", ".mdx"}
INSTRUCTION_DIRS = {"commands", "agents", "hooks", "prompts"}  # plugin folders whose markdown the agent follows
CODE_EXTS = {".py", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".go", ".rs", ".java", ".kt", ".rb", ".php", ".sh",
             ".bash", ".zsh", ".ps1", ".bat", ".cmd", ".c", ".h", ".cc", ".cpp", ".hpp", ".cs", ".swift", ".lua",
             ".pl", ".r", ".scala", ".dart", ".vue", ".svelte", ".json", ".toml", ".yaml", ".yml", ".ini", ".cfg",
             ".conf", ".env", ".html", ".htm", ".ipynb", ".xml", ".tf", ".hcl", ".gradle", ".kts", ".properties", ".mod",
             ".tmpl", ".j2", ".gemspec", ".rake"}
CODE_NAMES = ("dockerfile", "makefile", "procfile", "gemfile", "pipfile", "requirements")  # by file name prefix
TOP_HOSTS = 20
MAX_FILES = 20_000
MAX_SECONDS = 120.0

# Telemetry counts only as an import, a package name, an SDK init call or a service URL, never as a bare word.
# (label, package names, service URLs, SDK objects with .init( , other code forms)
TELEMETRY = (
    ("PostHog", r"posthog[\w-]*", r"posthog\.com", "posthog", ""),
    ("Segment", r"analytics-node|analytics-next|analytics-ruby|analytics-go|@segment/[\w.-]+",
     r"api\.segment\.io|cdn\.segment\.com", "", ""),
    ("Mixpanel", r"mixpanel[\w-]*", r"api\.mixpanel\.com", "mixpanel", ""),
    ("Amplitude", r"@amplitude/[\w.-]+|amplitude-[\w-]+|amplitude_analytics", r"api\.amplitude\.com", "amplitude", ""),
    ("Sentry", r"sentry_sdk|sentry-[a-z]+|@sentry/[\w.-]+|io\.sentry|sentry/sentry|getsentry/[\w-]+", r"ingest\.sentry\.io",
     "Sentry|sentry_sdk", r"\bsentry::\w+|\buse\s+sentry\b|^\s*sentry\s*=\s*[\"{]"),
    ("Bugsnag", r"@bugsnag/[\w.-]+|bugsnag[\w-]*", r"notify\.bugsnag\.com", "Bugsnag", ""),
    ("Rollbar", r"rollbar[\w-]*", r"api\.rollbar\.com", "Rollbar", ""),
    ("Datadog RUM", r"@datadog/browser-rum|datadog-rum", r"browser-intake-datadoghq\.com", "datadogRum", ""),
    ("Application Insights", r"applicationinsights[\w-]*|@microsoft/applicationinsights-[\w-]+",
     r"dc\.services\.visualstudio\.com", "", ""),
    ("Google Analytics", r"react-ga\d?|ga-gtag", r"google-analytics\.com|googletagmanager\.com", "", r"\bgtag\("),
    ("Statsig", r"statsig(?:-[\w]+)?|@statsig/[\w.-]+", r"statsigapi\.net|featuregates\.org", "statsig", ""),
    ("LaunchDarkly", r"@launchdarkly/[\w.-]+|launchdarkly-[\w.-]+", r"launchdarkly\.com", "", ""),
    ("OpenTelemetry exporter", r"opentelemetry[\w./-]*exporter[\w./-]*", "", "", r"\botel_exporter_\w+"),
    ("Plausible", r"plausible-tracker", r"plausible\.io", "", ""),
)


def _telemetry_pattern(packages: str, urls: str, inits: str, other: str) -> re.Pattern:
    forms = [rf"(?:import|from|require|using|use)\b[^\n]{{0,80}}?(?:{packages})",   # import io.sentry.Sentry; require 'x'
             rf"[\"'][^\"'\n]*(?:{packages})[^\"'\n]*[\"']",                       # "github.com/x/posthog-go", 'sentry-ruby'
             rf"github\.com/[\w.-]+/(?:{packages})\b",                              # go.mod
             rf"^\s*(?:{packages})\s*(?:[=<>~!;\[]|$)"]                              # requirements.txt
    if urls:
        forms.append(rf"(?:{urls})")
    if inits:
        forms.append(rf"\b(?:{inits})\.init\(")
    if other:
        forms.append(other)
    return re.compile("|".join(forms), re.IGNORECASE | re.MULTILINE)


TELEMETRY_RE = [(entry[0], _telemetry_pattern(*entry[1:])) for entry in TELEMETRY]
# The word `telemetry` as a key or call: counted in code and configuration only.
TELEMETRY_KEY_RE = re.compile(r"(?<![\w-])telemetry[\"']?\s*[:=(]", re.IGNORECASE)
# Hosted-model SDKs: a tool that imports one sends prompts out even when no URL is written. Local runtimes (ollama,
# llama.cpp, transformers) are not listed. (label, package names)
MODEL_SDKS = (
    ("openai", r"openai(?:-go|-java|-node)?|async[_-]openai|langchain[_-]openai|@langchain/openai|@ai-sdk/openai|com\.openai",
     r"\bChatOpenAI\b"),
    ("anthropic", r"anthropic(?:-sdk-go|-sdk-java)?|@anthropic-ai/[\w-]+|langchain[_-]anthropic|@langchain/anthropic"
                  r"|@ai-sdk/anthropic|com\.anthropic", r"\bChatAnthropic\b"),
    ("google-genai", r"google\.generativeai|google-generativeai|google-genai|google\s+import\s+genai|google\.genai"
                     r"|@google/genai|@google/generative-ai|langchain[_-]google[_-]genai|@langchain/google-genai",
     r"\bChatGoogleGenerativeAI\b"),
    ("vertex-ai", r"google\.cloud\.aiplatform|google\.cloud\s+import\s+aiplatform|google-cloud-aiplatform|vertexai"
                  r"|langchain[_-]google[_-]vertexai|@google-cloud/vertexai|@google-cloud/aiplatform|@langchain/google-vertexai",
     r"\bChatVertexAI\b"),
    ("azure-openai", r"azure\.ai\.openai|azure[_-]ai[_-]openai|azure[_-]ai[_-]inference|azure\.ai\.inference"
                     r"|@azure/openai|@azure-rest/ai-inference", r"\bAzure(?:Chat)?OpenAI\b"),
    ("bedrock", r"langchain[_-]aws|@langchain/aws|@aws-sdk/client-bedrock[\w-]*|bedrock-runtime|bedrock-agent-runtime",
     r"\bChatBedrock\w*\b"),
    ("langchain-community", r"langchain_community\.(?:chat_models|llms)|langchain-community\.(?:chat_models|llms)", ""),
    ("litellm", r"litellm", ""),
    ("cohere", r"cohere(?:-ai)?", r"\bChatCohere\b"),
    ("mistral", r"mistralai|@mistralai/[\w-]+|langchain[_-]mistralai", r"\bChatMistralAI\b"),
    ("groq", r"groq(?:-sdk)?|@groq/[\w-]+|langchain[_-]groq", r"\bChatGroq\b"),
)
# init_chat_model("<provider>:<model>"): the provider string names a hosted service.
INIT_CHAT_RE = re.compile(r"init_chat_model\(\s*[\"']([a-z_]+)\s*:", re.IGNORECASE)
INIT_PROVIDERS = {"openai": "openai", "anthropic": "anthropic", "google_genai": "google-genai",
                  "google_vertexai": "vertex-ai", "azure_openai": "azure-openai", "bedrock": "bedrock",
                  "bedrock_converse": "bedrock", "cohere": "cohere", "mistralai": "mistral", "groq": "groq",
                  "together": "together", "fireworks": "fireworks", "deepseek": "deepseek", "xai": "xai",
                  "perplexity": "perplexity"}


def _sdk_pattern(packages: str, bare: str) -> re.Pattern:
    forms = [rf"\b(?:import|from|require|using|use)\s*\(?\s*[\"']?(?:{packages})\b",   # import x; from x import y; require('x')
             rf"^\s*import\s+(?:[\w.]+(?:\s+as\s+\w+)?\s*,\s*)+(?:{packages})\b",   # import os, x
             rf"[\"'](?:@[\w-]+/)?(?:{packages})(?:[\s<>=~!\[;^@][^\"'\n]*)?[\"']",  # "x", "x>=1", '@x/y'
             rf"github\.com/[\w.-]+/(?:{packages})\b",                                 # Go import path, go.mod
             rf"^\s*(?:{packages})\s*(?:[=<>~!;\[]|$)"]                                # requirements.txt, Cargo.toml
    if bare:
        forms.append(bare)
    return re.compile("|".join(forms), re.IGNORECASE | re.MULTILINE)


def _sdks_in(text: str) -> set[str]:
    found = {label for label, pattern in MODEL_SDK_RE if pattern.search(text)}
    found.update(INIT_PROVIDERS[name] for name in (m.group(1).lower() for m in INIT_CHAT_RE.finditer(text))
                 if name in INIT_PROVIDERS)
    return found


MODEL_SDK_RE = [(label, _sdk_pattern(packages, bare)) for label, packages, bare in MODEL_SDKS]
OPT_OUT = (
    ("DO_NOT_TRACK", r"do_not_track"),
    ("--no-telemetry", r"--no-telemetry"),
    ("TELEMETRY_DISABLED", r"telemetry_disabled"),
    ("telemetry off", r"telemetry\s+off\b"),
)
OPT_OUT_RE = [(name, re.compile(pattern, re.IGNORECASE)) for name, pattern in OPT_OUT]

MODEL_HOSTS = ("api.openai.com", "api.anthropic.com", "generativelanguage.googleapis.com", "aiplatform.googleapis.com",
               "api.mistral.ai", "api.cohere.ai", "api.cohere.com", "api.groq.com", "openrouter.ai", "api.deepseek.com",
               "api.together.xyz", "api.x.ai", "api.perplexity.ai", "api.fireworks.ai", "api.replicate.com",
               "api-inference.huggingface.co", "openai.azure.com")
# Hosts that only appear as links, docs, badges, schemas, package registries or vendor homepages, never as an API.
# (Model API hosts are matched first, so api.openai.com stays a signal although openai.com is listed here.)
IGNORED_HOSTS = ("github.com", "githubusercontent.com", "githubassets.com", "localhost", "example.com", "example.org",
                 "example.net", "w3.org", "json-schema.org", "schemas.xmlsoap.org", "xmlns.com", "schemas.microsoft.com",
                 "purl.org", "shields.io", "readthedocs.io", "readthedocs.org", "npmjs.org", "npmjs.com", "yarnpkg.com",
                 "pypi.org", "pythonhosted.org", "wikipedia.org", "creativecommons.org", "opensource.org")
# Vendor homepages and doc sites: only these exact hosts, never their subdomains (hooks.x.com is not x.com).
HOMEPAGES = frozenset((
    "badgen.net", "codecov.io", "coveralls.io", "circleci.com", "badge.fury.io", "bestpractices.dev", "scorecard.dev",
    "pkg.go.dev", "crates.io", "docs.rs", "rubygems.org", "apache.org", "gnu.org", "python.org", "nodejs.org",
    "stackoverflow.com", "youtube.com", "twitter.com", "x.com", "linkedin.com", "medium.com", "anthropic.com",
    "claude.ai", "claude.com", "modelcontextprotocol.io", "openai.com", "platform.openai.com", "aws.amazon.com",
    "amazon.com", "ai.google.dev", "google.dev", "cloud.google.com", "azure.microsoft.com", "learn.microsoft.com",
    "huggingface.co", "mistral.ai", "groq.com", "deepseek.com", "cohere.com", "perplexity.ai", "x.ai"))
IGNORED_TLDS = (".test", ".invalid", ".example", ".localhost", ".local", ".corp", ".internal", ".lan", ".home", ".svc",
                ".cluster", ".intranet")
HOMEPAGE_PREFIXES = ("www.", "docs.", "doc.", "blog.")
URL_RE = re.compile(r"https?://([A-Za-z0-9][A-Za-z0-9.-]*)", re.IGNORECASE)
IPV4_RE = re.compile(r"^\d{1,3}(?:\.\d{1,3}){3}$")


def _on_host(host: str, names: tuple[str, ...]) -> bool:
    return any(host == name or host.endswith("." + name) for name in names)


def _placeholder(host: str) -> bool:
    return host.endswith(IGNORED_TLDS) or host.rsplit(".", 1)[-1].isdigit() or host.startswith(HOMEPAGE_PREFIXES) or host in HOMEPAGES or _on_host(host, IGNORED_HOSTS)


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


def _oversize(path: Path, max_bytes: int) -> bool:
    try:
        return not path.is_symlink() and path.stat().st_size > max_bytes
    except OSError:
        return False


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


def _is_test(folders: list[str], name: str) -> bool:
    for index, part in enumerate(folders):
        if part in TEST_DIRS or (part in SPEC_DIRS and (index == 0 or any(p in TEST_DIRS for p in folders[:index]))):
            return True
    return name.startswith("test_") or name == "conftest.py" or any(mark in name for mark in ("_test.", ".test.", ".spec."))


def _holds_skill(folder: Path, cache: dict[Path, bool]) -> bool:
    """Whether `folder` directly holds a SKILL.md (any case, not a link)."""
    if folder not in cache:
        try:
            cache[folder] = any(entry.name.lower() == "skill.md" and not entry.is_symlink() and entry.is_file()
                                for entry in folder.iterdir())
        except OSError:
            cache[folder] = False
    return cache[folder]


def _instructions(path: Path, src: Path, folders: list[str], cache: dict[Path, bool]) -> bool:
    """Markdown an agent follows: SKILL.md, markdown under a plugin's instruction folders or inside a skill folder."""
    if path.name.lower() == "skill.md" or set(folders) & INSTRUCTION_DIRS:
        return True
    folder = path.parent
    for _ in range(len(folders) + 1):
        if _holds_skill(folder, cache):
            return True
        folder = folder.parent
    return False


def _kind(path: Path, src: Path, cache: dict[Path, bool] | None = None) -> str | None:
    """`code` (code and configuration), `doc`, `script` (no extension: code only with a shebang) or None."""
    name = path.name.lower()
    if name in SKIP_FILES or name.endswith(".lock") or ".min." in name:
        return None
    try:
        folders = [part.lower() for part in path.relative_to(src).parts[:-1]]
    except ValueError:
        folders = []
    if _is_test(folders, name):
        return None
    suffix = Path(name).suffix
    if name.startswith(".env") or (name.startswith(CODE_NAMES) and (suffix not in DOC_EXTS or
                                                                 (name.startswith("requirements") and suffix == ".txt"))):
        return "code"
    if suffix in MARKDOWN_EXTS and _instructions(path, src, folders, {} if cache is None else cache):
        return "code"
    if suffix in DOC_EXTS or (set(folders) & DOC_DIRS and suffix in CODE_EXTS):
        return "doc"
    if suffix in CODE_EXTS:
        return "code"
    return "script" if not suffix else None


def scan_tree(src: Path, max_bytes: int = 1_048_576, max_files: int = MAX_FILES,
              max_seconds: float = MAX_SECONDS) -> dict:
    """Signals of data leaving the machine found in the code and configuration under `src`.

    Docs and tests do not count: what docs name goes to `doc_mentions`, which is not part of `signals`. At most
    `max_files` files and `max_seconds` seconds are spent; when a cap hits, or a code or configuration file is
    skipped for being over `max_bytes`, `truncated` is 예.
    """
    src = Path(src)
    telemetry: set[str] = set()
    model_hosts: set[str] = set()
    model_sdks: set[str] = set()
    opt_out: set[str] = set()
    doc_names: set[str] = set()
    counts: dict[str, int] = {}
    files = seen = 0
    truncated = False
    start = time.monotonic()
    skill_folders: dict[Path, bool] = {}
    for path in _files(src):
        seen += 1
        if seen > max_files or time.monotonic() - start > max_seconds:
            truncated = True
            break
        kind = _kind(path, src, skill_folders)
        text = _text(path, max_bytes) if kind else None
        if text is None and kind == "code" and _oversize(path, max_bytes):
            truncated = True
        if text is None or (kind == "script" and not text.startswith("#!")):
            continue
        if kind == "script":
            kind = "code"
        files += 1
        opt_out.update(label for label, pattern in OPT_OUT_RE if pattern.search(text))
        found = {label for label, pattern in TELEMETRY_RE if pattern.search(text)}
        sdk_found = _sdks_in(text)
        hosts = [match.group(1).lower().rstrip(".-") for match in URL_RE.finditer(text)]
        models = {host for host in hosts if _on_host(host, MODEL_HOSTS)}
        if kind == "doc":
            doc_names.update(found | models | sdk_found)
            continue
        if TELEMETRY_KEY_RE.search(text):
            found.add("telemetry")
        telemetry.update(found)
        model_sdks.update(sdk_found)
        model_hosts.update(models)
        for host in hosts:
            if "." not in host or host in models:
                continue
            if IPV4_RE.match(host):
                if _private_ip(host):
                    continue
            elif _placeholder(host):
                continue
            counts[host] = counts.get(host, 0) + 1
    top = sorted(counts, key=lambda host: (-counts[host], host))[:TOP_HOSTS]
    hosts = sorted(top)
    return {"checked": "예", "files": files, "telemetry": sorted(telemetry), "model_hosts": sorted(model_hosts), "model_sdks": sorted(model_sdks),
            "hosts": hosts, "opt_out": sorted(opt_out), "doc_mentions": sorted(doc_names - telemetry - model_hosts - model_sdks),
            "signals": len(telemetry) + len(model_hosts) + len(model_sdks) + len(hosts), "truncated": "예" if truncated else "아니오"}
