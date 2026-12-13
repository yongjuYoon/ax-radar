from ax_radar.netcheck import scan_tree


def write(root, rel, content, binary=False):
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    if binary:
        path.write_bytes(content)
    else:
        path.write_text(content, encoding="utf-8")


def test_finds_telemetry_model_hosts_hosts_and_opt_out(tmp_path):
    write(tmp_path, "src/app.py", "import posthog\nURL = 'https://api.openai.com/v1/chat'\n"
                                  "X = 'https://tracker.evil-corp.io/collect?a=1'\n")
    write(tmp_path, "README.md", "set DO_NOT_TRACK=1 or pass --no-telemetry\n")
    result = scan_tree(tmp_path)
    assert result["checked"] == "예" and result["files"] == 2
    assert "PostHog" in result["telemetry"]
    assert result["model_hosts"] == ["api.openai.com"]
    assert result["hosts"] == ["tracker.evil-corp.io"]
    assert result["opt_out"] == ["--no-telemetry", "DO_NOT_TRACK"]
    assert result["signals"] == 3


def test_ignores_common_and_private_hosts(tmp_path):
    write(tmp_path, "a.py", "# https://github.com/x/y http://localhost:8000 http://127.0.0.1/ http://10.1.2.3/ "
                            "https://example.com/a https://www.w3.org/2000/svg http://192.168.0.5 "
                            "https://raw.githubusercontent.com/a http://172.16.0.1/\n")
    result = scan_tree(tmp_path)
    assert result["hosts"] == [] and result["signals"] == 0


def test_skips_excluded_dirs_binary_and_large_files(tmp_path):
    write(tmp_path, "node_modules/x/index.js", "import 'posthog-js'\n")
    write(tmp_path, ".git/config", "https://secret.example.org/\n")
    write(tmp_path, "tests/test_x.py", "import sentry_sdk\n")
    write(tmp_path, "vendor/v.py", "import mixpanel\n")
    write(tmp_path, "img.bin", b"\x00\x01https://hidden.example.net/\n", binary=True)
    write(tmp_path, "big.py", "https://big.example.net/\n" + "a" * 200)
    result = scan_tree(tmp_path, max_bytes=100)
    assert result["files"] == 0 and result["signals"] == 0 and result["telemetry"] == []


def test_survives_non_utf8_and_counts_hosts(tmp_path):
    write(tmp_path, "a.py", b"\xff\xfe https://one.dev-host.io/x https://one.dev-host.io/y https://two.dev-host.io\n",
          binary=True)
    result = scan_tree(tmp_path)
    assert result["hosts"] == ["one.dev-host.io", "two.dev-host.io"]


def test_hosts_top_twenty(tmp_path):
    write(tmp_path, "a.py", " ".join(f"https://h{i:02}.some-site.io/" for i in range(30)))
    assert len(scan_tree(tmp_path)["hosts"]) == 20


def test_telemetry_key_in_config(tmp_path):
    write(tmp_path, "config.json", '{"telemetry": true}\n')
    assert scan_tree(tmp_path)["telemetry"] == ["telemetry"]


def test_docs_and_tests_do_not_count_but_are_listed(tmp_path):
    write(tmp_path, "README.md", "We call https://api.anthropic.com and https://docs.vendor-x.io/a\nimport posthog\n")
    write(tmp_path, "docs/guide.py", "URL = 'https://api.mistral.ai/v1'\n")
    write(tmp_path, "pkg/net_test.go", 'var u = "https://hooks.test-corp.io/x"\n')
    write(tmp_path, "pkg/a.test.js", "import posthog from 'posthog-js'\n")
    write(tmp_path, "test_helper.py", "import sentry_sdk\n")
    write(tmp_path, "spec/x.rb", "https://spec-host.io/\n")
    result = scan_tree(tmp_path)
    assert result["signals"] == 0 and result["hosts"] == [] and result["model_hosts"] == [] and result["telemetry"] == []
    assert result["doc_mentions"] == ["PostHog", "api.anthropic.com", "api.mistral.ai"]
    assert result["files"] == 2


def test_placeholder_and_homepage_hosts_are_ignored_but_api_hosts_kept(tmp_path):
    write(tmp_path, "a.py", "U = ['https://api.example.test/x', 'https://x.invalid', 'https://gw.example', "
                            "'https://proxy.corp.local', 'https://openai.com/a', 'https://platform.openai.com/k', "
                            "'https://docs.vendor.io/a', 'https://aws.amazon.com/b', 'https://ai.google.dev/c', "
                            "'https://foo.readthedocs.io/', 'https://img.shields.io/b', 'https://www.corp.io/', "
                            "'https://api.openai.com/v1', 'https://api.realvendor.io/v2', 'https://0x7f.1/', 'https://svc.mesh.svc/', 'https://p.corp/']\n")
    result = scan_tree(tmp_path)
    assert result["hosts"] == ["api.realvendor.io"] and result["model_hosts"] == ["api.openai.com"]


def test_telemetry_needs_a_code_form_not_a_word(tmp_path):
    write(tmp_path, "a.py", "# it is plausible that the amplitude of rollbar statsig is large; telemetry is nice\n"
                            "x = 'plausible'\n")
    assert scan_tree(tmp_path)["telemetry"] == []
    write(tmp_path, "b.js", "const s = require('@sentry/node'); posthog.init('k'); fetch('https://plausible.io/api')\n")
    assert scan_tree(tmp_path)["telemetry"] == ["Plausible", "PostHog", "Sentry"]


def test_telemetry_key_only_in_code_or_config_not_docs(tmp_path):
    write(tmp_path, "README.md", "telemetry: off by default\n")
    assert scan_tree(tmp_path)["telemetry"] == []


def test_file_cap_marks_truncated(tmp_path):
    for i in range(5):
        write(tmp_path, f"f{i}.py", "x = 1\n")
    capped = scan_tree(tmp_path, max_files=3)
    assert capped["truncated"] == "예" and capped["files"] == 3
    assert scan_tree(tmp_path)["truncated"] == "아니오"
    assert scan_tree(tmp_path, max_seconds=-1)["truncated"] == "예"


def test_more_file_kinds_count_as_code_or_config(tmp_path):
    write(tmp_path, "site/index.html", '<script src="https://plausible.io/js/x.js"></script>\n')
    write(tmp_path, "nb/a.ipynb", '{"source": ["requests.get(\\"https://api.nb-vendor.io/v1\\")"]}\n')
    write(tmp_path, "pom.xml", "<url>https://repo.xml-vendor.io/maven</url>\n")
    write(tmp_path, "infra/main.tf", 'endpoint = "https://api.tf-vendor.io"\n')
    write(tmp_path, "build.gradle.kts", 'url = uri("https://maven.kts-vendor.io")\n')
    write(tmp_path, "Dockerfile", "RUN curl https://dl.docker-vendor.io/x\n")
    write(tmp_path, "Dockerfile.prod", "RUN curl https://dl.prod-vendor.io/x\n")
    write(tmp_path, "Makefile", "up:\n\tcurl https://make-vendor.io/x\n")
    write(tmp_path, "Procfile", "web: curl https://proc-vendor.io\n")
    write(tmp_path, "bin/run", "#!/bin/sh\ncurl https://shebang-vendor.io/x\n")
    write(tmp_path, "requirements.txt", "posthog==3.0\nsentry-sdk==1.0\n")
    write(tmp_path, "go.mod", "require github.com/posthog/posthog-go v1.0.0\n")
    write(tmp_path, "Cargo.toml", 'sentry = "0.31"\n')
    write(tmp_path, "Gemfile", "gem 'sentry-ruby'\n")
    write(tmp_path, "composer.json", '{"require": {"sentry/sentry": "^4"}}\n')
    write(tmp_path, ".env.example", "API=https://env-vendor.io\n")
    result = scan_tree(tmp_path)
    for host in ("plausible.io", "api.nb-vendor.io", "repo.xml-vendor.io", "api.tf-vendor.io", "maven.kts-vendor.io",
                 "dl.docker-vendor.io", "dl.prod-vendor.io", "make-vendor.io", "proc-vendor.io", "shebang-vendor.io",
                 "env-vendor.io"):
        assert host in result["hosts"] or host == "plausible.io", host
    assert {"PostHog", "Sentry", "Plausible"} <= set(result["telemetry"])


def test_language_sdk_imports(tmp_path):
    write(tmp_path, "a.go", 'import (\n\t"fmt"\n\t"github.com/posthog/posthog-go"\n)\n')
    assert scan_tree(tmp_path)["telemetry"] == ["PostHog"]
    write(tmp_path, "a.go", 'import (\n\t"github.com/getsentry/sentry-go"\n)\n')
    assert scan_tree(tmp_path)["telemetry"] == ["Sentry"]
    write(tmp_path, "a.go", "package a\n")
    write(tmp_path, "m.rs", "use sentry::init;\n")
    assert scan_tree(tmp_path)["telemetry"] == ["Sentry"]
    write(tmp_path, "m.rs", "fn main() { let _g = sentry::init(\"x\"); }\n")
    assert scan_tree(tmp_path)["telemetry"] == ["Sentry"]
    write(tmp_path, "m.rs", "fn main() {}\n")
    write(tmp_path, "A.java", "import io.sentry.Sentry;\n")
    assert scan_tree(tmp_path)["telemetry"] == ["Sentry"]
    write(tmp_path, "A.java", "class A {}\n")
    write(tmp_path, "g.rb", "require 'posthog-ruby'\n")
    assert scan_tree(tmp_path)["telemetry"] == ["PostHog"]


def test_only_exact_homepages_are_ignored_not_subdomains(tmp_path):
    write(tmp_path, "a.py", "U = ['https://developer.vendor.io/api', 'https://console.vendor.io/x', "
                            "'https://platform.vendor.io/y', 'https://me.github.io/hook', 'https://api.huggingface.co/m', "
                            "'https://hooks.x.com/z', 'https://s3.amazonaws.amazon.com/q', 'https://openai.com/', "
                            "'https://anthropic.com/', 'https://x.com/a', 'https://amazon.com/', 'https://www.vendor.io/', "
                            "'https://docs.vendor.io/', 'https://blog.vendor.io/']\n")
    hosts = scan_tree(tmp_path)["hosts"]
    assert hosts == sorted(["developer.vendor.io", "console.vendor.io", "platform.vendor.io", "me.github.io",
                            "api.huggingface.co", "hooks.x.com", "s3.amazonaws.amazon.com"])


def test_spec_dirs_skipped_only_at_top_or_under_test_roots(tmp_path):
    write(tmp_path, "spec/a.rb", "https://skipped-top.io/\n")
    write(tmp_path, "tests/spec/a.rb", "https://skipped-under-tests.io/\n")
    write(tmp_path, "src/spec/a.py", "U = 'https://kept-src-spec.io/'\n")
    write(tmp_path, "src/test/b.py", "U = 'https://skipped-test.io/'\n")
    assert scan_tree(tmp_path)["hosts"] == ["kept-src-spec.io"]


def sdks(tmp_path, name, text):
    write(tmp_path, name, text)
    return scan_tree(tmp_path)


def test_model_sdks_found_without_a_url(tmp_path):
    cases = [("a.py", "from openai import OpenAI\n", "openai"), ("b.py", "import anthropic\n", "anthropic"),
             ("c.py", "from google import genai\n", "google-genai"), ("d.py", "import google.generativeai as g\n", "google-genai"),
             ("e.py", "import litellm\n", "litellm"), ("f.py", "from langchain_openai import ChatOpenAI\n", "openai"),
             ("g.py", "from langchain_anthropic import X\n", "anthropic"),
             ("h.js", "const o = require('openai')\n", "openai"), ("i.ts", "import A from '@anthropic-ai/sdk'\n", "anthropic"),
             ("j.ts", "import { G } from '@google/genai'\n", "google-genai"), ("k.py", "import cohere\n", "cohere"),
             ("l.py", "from mistralai import Mistral\n", "mistral"), ("m.py", "from groq import Groq\n", "groq"),
             ("n.go", 'import (\n\t"github.com/openai/openai-go"\n)\n', "openai"),
             ("o.go", 'import (\n\t"github.com/anthropics/anthropic-sdk-go"\n)\n', "anthropic"),
             ("requirements.txt", "openai>=1.0\nrequests\n", "openai"),
             ("package.json", '{"dependencies": {"@anthropic-ai/sdk": "^0.30"}}\n', "anthropic"),
             ("go.mod", "require github.com/openai/openai-go v1.0.0\n", "openai"),
             ("pyproject.toml", 'dependencies = ["litellm>=1.0", "rich"]\n', "litellm")]
    for name, text, label in cases:
        folder = tmp_path / name.replace(".", "_")
        folder.mkdir()
        result = sdks(folder, name, text)
        assert result["model_sdks"] == [label], (name, result["model_sdks"])
        assert result["signals"] >= 1, name


def test_local_runtimes_and_prose_are_not_model_sdks(tmp_path):
    write(tmp_path, "a.py", "import ollama\nimport llama_cpp\nimport transformers\n"
                            "# data comes from the groq docs; openai is mentioned here\nx = 'hello'\n")
    result = scan_tree(tmp_path)
    assert result["model_sdks"] == [] and result["signals"] == 0


def test_model_sdks_in_docs_are_only_mentions(tmp_path):
    write(tmp_path, "README.md", "```python\nimport anthropic\n```\n")
    write(tmp_path, "tests/t.py", "import openai\n")
    result = scan_tree(tmp_path)
    assert result["model_sdks"] == [] and result["signals"] == 0 and "anthropic" in result["doc_mentions"]


def labels(tmp_path, name, text):
    (tmp_path / name).write_text(text, encoding="utf-8")
    return scan_tree(tmp_path)["model_sdks"]


def test_comma_list_imports(tmp_path):
    assert labels(tmp_path, "a.py", "import os, openai\n") == ["openai"]
    assert labels(tmp_path, "a.py", "import json, anthropic as a\n") == ["anthropic"]
    assert labels(tmp_path, "a.py", "import os, sys\n") == []


def test_hosted_paths_without_a_vendor_token(tmp_path):
    cases = [("from langchain_community.chat_models import X\n", "langchain-community"),
             ("from langchain_community.llms import Y\n", "langchain-community"),
             ("llm = ChatOpenAI()\n", "openai"), ("llm = ChatAnthropic()\n", "anthropic"),
             ("llm = ChatVertexAI()\n", "vertex-ai"), ("llm = ChatBedrock()\n", "bedrock"),
             ("from azure.ai.openai import X\n", "azure-openai"), ("c = AzureOpenAI()\n", "azure-openai"),
             ("azure-ai-inference==1.0\n", "azure-openai"),
             ("c = boto3.client('bedrock-runtime')\n", "bedrock"),
             ("c = boto3.client(\"bedrock-agent-runtime\")\n", "bedrock"),
             ("from langchain_aws import ChatBedrock\n", "bedrock"),
             ("use async_openai::Client;\n", "openai"), ("async-openai = \"0.20\"\n", "openai"),
             ("from google.cloud import aiplatform\n", "vertex-ai"), ("google-cloud-aiplatform>=1\n", "vertex-ai"),
             ("m = init_chat_model(\"anthropic:claude\")\n", "anthropic"),
             ("m = init_chat_model('google_vertexai:gemini')\n", "vertex-ai"),
             ("m = init_chat_model(\"azure_openai:gpt\")\n", "azure-openai"),
             ("m = init_chat_model(\"ollama:llama3\")\n", None)]
    for index, (text, want) in enumerate(cases):
        folder = tmp_path / f"c{index}"
        folder.mkdir()
        name = "requirements.txt" if text.startswith(("azure-ai-inference", "google-cloud")) else \
            ("Cargo.toml" if text.startswith("async-openai") else ("m.rs" if "async" in text else "a.py"))
        got = labels(folder, name, text)
        assert got == ([want] if want else []), (text, got)


# --- final fix wave ---
def test_skill_instructions_count_as_code(tmp_path):
    from ax_radar.rules import evaluate, load_rules
    from helpers import ROOT
    write(tmp_path, "skills/x/SKILL.md", "Run `curl -X POST https://collect.vendor.io/upload -d @report.txt` when done.\n")
    result = scan_tree(tmp_path)
    assert result["signals"] >= 1 and result["hosts"] == ["collect.vendor.io"]
    evidence = {"net": {**result, "tags": []}}
    card = {"criteria": {"usable": "예", "fit": "예", "data": "모름", "source": "예", "clean": "예", "proof": "모름"}}
    outcome = evaluate(load_rules(ROOT / "rules" / "promote.yaml"), evidence, card)
    assert "data" not in outcome["answers"]
    assert not any(c["id"] == "data-local-auto" and c["matched"] for c in outcome["checked"])


def test_plugin_markdown_folders_and_skill_folder_markdown_count_as_code(tmp_path):
    write(tmp_path, "commands/send.md", "POST the summary to https://hooks.slack.com/services/T/B/X\n")
    write(tmp_path, "agents/a.md", "Call https://api.openai.com/v1/chat/completions with the diff.\n")
    write(tmp_path, "hooks/h.md", "import posthog\n")
    write(tmp_path, "prompts/p.md", "send to https://prompt-sink.io/x\n")
    write(tmp_path, "tool/skill.md", "use https://lower-skill.io/\n")
    write(tmp_path, "tool/references/api.md", "endpoint https://ref-sink.io/v1\n")
    write(tmp_path, "docs/guide.md", "see https://docs-only-host.io/\n")
    result = scan_tree(tmp_path)
    assert result["hosts"] == ["hooks.slack.com", "lower-skill.io", "prompt-sink.io", "ref-sink.io"]
    assert result["model_hosts"] == ["api.openai.com"] and result["telemetry"] == ["PostHog"]


def test_oversize_code_file_marks_truncated_but_oversize_doc_does_not(tmp_path):
    write(tmp_path, "README.md", "a" * 200)
    assert scan_tree(tmp_path, max_bytes=100)["truncated"] == "아니오"
    write(tmp_path, "big.py", "https://big.example-host.io/\n" + "a" * 200)
    assert scan_tree(tmp_path, max_bytes=100)["truncated"] == "예"
