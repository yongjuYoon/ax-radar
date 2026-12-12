import re

from ax_radar.rubric import CRITERIA
from ax_radar.trial import STEP_NAMES, agent_prompt

FENCE = "`" * 3
CARD = {"title": "Datasette", "url": "https://example.com/datasette",
        "trial": {"needs": ["Python 3.10 이상", "git"], "setup": ["uv tool install datasette", "datasette --help"],
                  "check": "datasette --version", "prompt": "이 CSV를 열어 열 이름을 알려 줘."}}


def test_step_names():
    assert STEP_NAMES == ("사전 점검", "회사 규칙 점검", "결격 점검", "설치", "확인", "전송 점검", "등록", "보고")


def test_prompt_has_the_eight_steps_in_order():
    text = agent_prompt(CARD, "시범", [])
    positions = [text.index(f"{n}. {name}") for n, name in enumerate(STEP_NAMES, start=1)]
    assert positions == sorted(positions)
    assert len(set(positions)) == 8


def test_disqualifiers_are_checked_before_installing_and_transfer_defaults_after():
    text = agent_prompt(CARD, "시범", [])
    before = text[text.index("3. 결격 점검"):text.index("4. 설치")]
    for word in ["라이선스", "마지막 갱신", "보관", "보안 권고", "하나라도 걸리면 멈추고 알린다"]:
        assert word in before
    after = text[text.index("6. 전송 점검"):text.index("7. 등록")]
    assert "사용 통계" in after and "원격 호출" in after
    assert "사용 통계" not in before and "uv tool install" not in before


def test_install_step_mentions_the_externally_managed_environment():
    text = agent_prompt(CARD, "시범", [])
    install = text[text.index("4. 설치"):text.index("5. 확인")]
    assert "externally-managed-environment" in install and "가상 환경" in install


def test_whitespace_runs_in_title_url_and_needs_collapse():
    card = {**CARD, "title": "A  \u00a0 B", "url": "https://example.com/x",
            "trial": {**CARD["trial"], "needs": ["git   2.30\u3000 이상"]}}
    text = agent_prompt(card, "시범", [])
    assert text.splitlines()[0].startswith("다음 도구를 내 PC에 설치하고 점검해 줘: A B (")
    assert "- git 2.30 이상" in text.splitlines()


def test_prompt_carries_commands_needs_title_and_url():
    text = agent_prompt(CARD, "시범", [])
    lines = text.splitlines()
    for command in ["uv tool install datasette", "datasette --help", "datasette --version"]:
        assert command in lines
    pre = text[text.index("1. 사전 점검"):text.index("2. 회사 규칙 점검")]
    assert "Python 3.10 이상" in pre and "git" in pre
    assert "Datasette" in text[:200] and "https://example.com/datasette" in text[:200]


def test_prompt_report_step():
    report = agent_prompt(CARD, "시범", [])
    report = report[report.rindex("8. 보고"):]
    for word in ["통과", "실패", "확인 못함", "설치 완료, 점검 완료"]:
        assert word in report


def test_prompt_ends_with_the_example_request_and_invents_no_address():
    text = agent_prompt(CARD, "시범", [])
    assert text.rstrip().splitlines()[-2] == "이 CSV를 열어 열 이름을 알려 줘."
    assert re.findall(r"https?://[^\s)]+", text) == ["https://example.com/datasette"]


def test_research_card_lists_the_open_questions_near_the_top():
    questions = [f"질문 3({CRITERIA[2]['question']})", "질문 5(알려진 결격 사유가 없는가)"]
    text = agent_prompt(CARD, "연구", questions)
    assert "아직 확인이 남은 도구" in text[:300]
    assert all(q in text[:500] for q in questions)
    assert "아직 확인이 남은 도구" not in agent_prompt(CARD, "시범", [])
    assert "아직 확인이 남은 도구" not in agent_prompt(CARD, "연구", [])


def test_example_prompt_is_fenced_and_not_run():
    text = agent_prompt(CARD, "시범", [])
    tail = text[text.rindex("8. 보고"):]
    assert "실행하지 말고 보여 주기만 한다" in tail
    assert tail.rstrip().endswith(FENCE)
    assert f"{FENCE}\n이 CSV를 열어 열 이름을 알려 줘.\n{FENCE}" in tail


def test_empty_url_prints_no_parentheses():
    assert "()" not in agent_prompt({**CARD, "url": ""}, "시범", [])


def test_step_two_has_no_extra_wait_line():
    assert "답을 기다린다" not in agent_prompt(CARD, "시범", [])
