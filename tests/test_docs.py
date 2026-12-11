import pytest

from helpers import ROOT

REQUIRED = {
    "AGENTS.md": [
        "## 개발 절차", "## 외부 전송 금지", "docs/process/DEVELOPMENT.md", "docs/egress.md",
        "tools/process_gate.py", "AX_RADAR_ALLOW_NETWORK", "ax-radar egress-check", "ax-radar site",
        "ax-radar serve", "docs/superpowers/records/",
    ],
    "README.md": [
        "ax-radar serve", "--host 0.0.0.0", "ax-radar site", "ax-radar egress-check",
        "AX_RADAR_ALLOW_NETWORK=1", "공개 구역", "사내 구역", "docs/egress.md",
        "docs/process/DEVELOPMENT.md", "git config core.hooksPath .githooks", "스태프", "마케팅",
    ],
    "docs/process/DEVELOPMENT.md": [
        "feature", "fix", "docs/superpowers/specs/", "docs/superpowers/plans/",
        "docs/superpowers/records/TEMPLATE.md", "tools/process_gate.py",
        "git config core.hooksPath .githooks",
        "claude plugin install superpowers@claude-plugins-official --scope project",
        "python -m pytest -q", "플러그인을 쓸 수 없을 때", "docs/superpowers/",
        "새로 더해져야", "기준 커밋을 찾을 수 없음",
    ],
    "docs/egress.md": [
        "git remote set-url --push origin DISABLED", "ax-radar egress-check", "AX_RADAR_ALLOW_NETWORK",
        "GITHUB_TOKEN", "OSV.dev", "코드로 막을 수 없는 것", "ax-radar serve --host 0.0.0.0",
        "tests/test_egress_audit.py", ".claude/settings.json", "공개 호스트로 가는 푸시 주소 없음",
        "설정 포함 규칙", "허용 목록 경고망", "워크트리나 서브모듈",
    ],
}


def read(name):
    return (ROOT / name).read_bytes().decode("utf-8")


@pytest.mark.parametrize("name", REQUIRED)
def test_document_has_required_phrases(name):
    text = read(name)
    for phrase in REQUIRED[name]:
        assert phrase in text, f"{name} lacks {phrase!r}"


def test_agents_md_stays_short():
    assert len(read("AGENTS.md").splitlines()) <= 80


@pytest.mark.parametrize("name", REQUIRED)
def test_document_has_no_cr_and_no_image_syntax(name):
    text = read(name)
    assert "\r" not in text
    assert "![" not in text
