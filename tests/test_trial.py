import re

from ax_radar.rubric import CRITERIA
from ax_radar.trial import STEP_NAMES, agent_prompt

FENCE = "`" * 3
CARD = {"title": "Datasette", "url": "https://example.com/datasette",
        "trial": {"needs": ["Python 3.10 이상", "git"], "setup": ["uv tool install datasette", "datasette --help"],
                  "check": "datasette --version", "prompt": "이 CSV를 열어 열 이름을 알려 줘."}}


def test_step_names():
    assert STEP_NAMES == ("사전 점검", "회사 규칙 점검", "설치", "확인", "결격 점검", "등록", "보고")


def test_prompt_has_the_seven_steps_in_order():
    text = agent_prompt(CARD, "시범", [])
    positions = [text.index(f"{n}. {name}") for n, name in enumerate(STEP_NAMES, start=1)]
    assert positions == sorted(positions)
    assert len(set(positions)) == 7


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
    report = report[report.rindex("7. 보고"):]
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
    tail = text[text.rindex("7. 보고"):]
    assert "실행하지 말고 보여 주기만 한다" in tail
    assert tail.rstrip().endswith(FENCE)
    assert f"{FENCE}\n이 CSV를 열어 열 이름을 알려 줘.\n{FENCE}" in tail


def test_empty_url_prints_no_parentheses():
    assert "()" not in agent_prompt({**CARD, "url": ""}, "시범", [])


def test_step_two_has_no_extra_wait_line():
    assert "답을 기다린다" not in agent_prompt(CARD, "시범", [])
