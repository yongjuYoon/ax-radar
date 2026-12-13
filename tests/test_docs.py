import re

import pytest

from helpers import ROOT

REQUIRED = {
    "AGENTS.md": [
        "## 개발 절차", "## 외부 전송 금지", "docs/process/DEVELOPMENT.md", "docs/egress.md",
        "tools/process_gate.py", "AX_RADAR_ALLOW_NETWORK", "ax-radar egress-check", "ax-radar site",
        "ax-radar serve", "docs/superpowers/records/",
        "ax-radar judge", "ax-radar digest", "judged_by: 사람", "## 도구 기록", "docs/tool-log/README.md",
        "python tools/clone_setup.py", "정본", "주석은 남지 않는다",
        "ax-radar admin", "바로 써 보기", "127.0.0.1", "그 주차 안에", "skills/radar-promote/SKILL.md",
        "사내 데이터", "공개 자료를 읽으러 웹에 접속하는 것은 된다", "git clone", "--no-llm", "rules/promote.yaml",
        "ax-radar check-all", "OSV-Scanner",
    ],
    "README.md": [
        "ax-radar serve", "--host 0.0.0.0", "ax-radar site", "ax-radar egress-check",
        "AX_RADAR_ALLOW_NETWORK=1", "공개 구역", "사내 구역", "docs/egress.md",
        "docs/process/DEVELOPMENT.md", "git config core.hooksPath .githooks", "스태프", "마케팅",
        "ax-radar judge", "ax-radar digest", "python tools/clone_setup.py --zone public", "판정 기준",
        "주간 브리핑", "MIT", "LICENSE", "훅이 꺼져 있으면", "이번 주 소개 카드", "판정 기준 보기",
        "docs/tool-log/README.md", "tools/session_start.sh", ".claude/settings.json", "점검을 돌리지 못함",
        "ax-radar admin", "바로 써 보기", "127.0.0.1", "그 주차 안에",
        "사내 데이터", "공개 자료를 읽으러 웹에 접속하는 것은 된다", "rules/promote.yaml", "issues/<주차>/evidence/<slug>.yaml",
        "git clone", "--no-llm", "within_days", "older_than_days", "matches", "첫 번째로 맞는 규칙", "80%", "1800초",
        "`--agent`는 선택", "clean-ok-operator-scan",
        "ax-radar check-all", "--jobs", "--only", "uv tool install skillspector", "winget install Google.OSVScanner",
        "Application Inspector", ".NET 10", "deps.runtime_critical", "net.model_sdks", "net.truncated", "net.doc_mentions",
        "repo.kind", "repo.skills", "data-local-auto", "v1.1", "check-all-<시각>/summary.json",
    ],
    "docs/process/DEVELOPMENT.md": [
        "feature", "fix", "docs/superpowers/specs/", "docs/superpowers/plans/",
        "docs/superpowers/records/TEMPLATE.md", "tools/process_gate.py",
        "git config core.hooksPath .githooks",
        "claude plugin install superpowers@claude-plugins-official --scope project",
        "python -m pytest -q", "플러그인을 쓸 수 없을 때", "docs/superpowers/",
        "새로 더해져야", "기준 커밋을 찾을 수 없음", "python tools/clone_setup.py", "docs/tool-log/",
    ],
    "docs/egress.md": [
        "git remote set-url --push origin DISABLED", "ax-radar egress-check", "AX_RADAR_ALLOW_NETWORK",
        "GITHUB_TOKEN", "OSV.dev", "코드로 막을 수 없는 것", "ax-radar serve --host 0.0.0.0",
        "tests/test_egress_audit.py", ".claude/settings.json", "공개 호스트로 가는 푸시 주소 없음",
        "설정 포함 규칙", "허용 목록 경고망", "워크트리나 서브모듈",
        "python tools/clone_setup.py", "axradar.zone", "주소를 직접 적는 푸시", "다른 이름의 원격",
        "푸시 막음", "푸시 막기 실패", "푸시 주소 확인 실패", "점검을 돌리지 못함",
        "푸시 풂", "구역 기록", "git 저장소가 아님: 설정을 바꾸지 않음", "git을 찾지 못함", "설정 스크립트 오류",
        "`env`와 `permissions`를 더하지 않는다", "tools/session_start.sh",
        "운영자 화면", "--agent", "사내 데이터", "SkillSpector", "git clone", "공개 자료 읽기 허용",
        "OSV-Scanner", "api.osv.dev", "Application Inspector", "밖으로 보내지 않는다", "ax-radar check-all",
    ],
    "skills/radar-promote/SKILL.md": [
        "사내 데이터", "rules/promote.yaml", "evidence", "within_days", "older_than_days", "matches", "missing",
        "첫 번째로 맞는 규칙", "80%", "1800초", "scan_code_critical",
        "v1.1", "deps", "net", "repo.kind", "model_sdks", "data-local-auto", "ax-radar check-all",
    ],
}

NO_WEB_BAN = ["AGENTS.md", "README.md", "docs/egress.md", "skills/radar-card/SKILL.md", "skills/radar-triage/SKILL.md",
              "skills/radar-promote/SKILL.md", "ax_radar/admin.py"]


@pytest.mark.parametrize("name", NO_WEB_BAN)
def test_in_house_rule_blocks_data_not_the_web(name):
    text = read(name)
    assert "웹을 열지 않는다" not in text and "웹을 열 수 없고" not in text and "웹을 열 수 없다" not in text
    assert "웹을 열지 말라고" not in text


def test_agents_names_the_four_outbound_paths():
    text = read("AGENTS.md")
    assert "밖으로 접속하는 곳은 넷이다" in text and "밖으로 접속하는 곳은 셋이다" not in text
    assert "OSV-Scanner" in text
    readme = read("README.md")
    assert "밖으로 접속하는 곳은 넷이다" in readme and "밖으로 접속하는 곳은 셋이다" not in readme
    assert "위 \"자동 확인 규칙과 근거 파일\"에 적은 셋뿐이다" not in readme
    assert "밖으로 접속하는 코드는 `ax_radar/collect.py`의 `fetch_url`뿐이다" not in text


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


RETIRED_DOCS = ["README.md", "AGENTS.md", "CONTEXT.md", "skills/radar-triage/SKILL.md", "skills/radar-card/SKILL.md",
                "docs/process/DEVELOPMENT.md", "docs/egress.md"]


@pytest.mark.parametrize("name", RETIRED_DOCS)
def test_docs_do_not_use_retired_words(name):
    text = read(name)
    assert not re.search(r"\d호|첫 호|호별", text)
    assert "잠정" not in text.replace("(잠정)", "")
    assert "판정표" not in text
