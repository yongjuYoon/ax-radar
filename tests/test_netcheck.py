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
    assert scan_tree(tmp_path)["telemetry"] == ["PostHog", "Plausible", "Sentry"] or \
        scan_tree(tmp_path)["telemetry"] == sorted(["PostHog", "Plausible", "Sentry"])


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
