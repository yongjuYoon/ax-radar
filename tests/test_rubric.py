import itertools

import pytest

from ax_radar.rubric import (
    ANSWERS,
    CRITERIA,
    CHECK_TODO,
    CRITERIA_IDS,
    RULE_CONDITIONS,
    RULES,
    VERDICT_INFO,
    VERDICT_SHORT,
    check_criteria,
    decide,
    next_steps,
)
from ax_radar.vocab import VERDICTS

ALL_YES = dict.fromkeys(CRITERIA_IDS, "예")


def answers(**changes):
    return {**ALL_YES, "proof": "모름", **changes}


def test_criteria_ids_and_order():
    assert CRITERIA_IDS == ("usable", "fit", "data", "source", "clean", "proof")
    assert [c["id"] for c in CRITERIA] == list(CRITERIA_IDS)
    assert all(c["question"] and c["yes"] and c["no"] and c["unknown"] for c in CRITERIA)


def test_verdict_info_covers_every_verdict_in_order():
    assert tuple(VERDICT_INFO) == VERDICTS
    assert all(len(v) == 2 and all(v) for v in VERDICT_INFO.values())


@pytest.mark.parametrize(
    "changes, verdict, rule",
    [
        ({"usable": "아니오", "data": "아니오"}, "참고", 1),
        ({"data": "아니오", "usable": "모름"}, "보류", 2),
        ({"source": "아니오"}, "보류", 3),
        ({"clean": "아니오"}, "보류", 4),
        ({"source": "아니오", "clean": "아니오"}, "보류", 3),
        ({"clean": "아니오", "proof": "아니오"}, "보류", 4),
        ({"fit": "아니오", "usable": "모름"}, "참고", 6),
        ({"fit": "아니오", "clean": "모름"}, "참고", 6),
        ({"proof": "아니오"}, "보류", 5),
        ({"fit": "아니오", "data": "모름"}, "참고", 6),
        ({"clean": "모름"}, "연구", 7),
        ({"usable": "모름"}, "연구", 7),
        ({"proof": "예", "clean": "모름"}, "연구", 7),
        ({"proof": "예"}, "채택", 8),
        ({}, "시범", 9),
    ],
)
def test_decide_rules(changes, verdict, rule):
    got = decide(answers(**changes))
    assert got[:2] == (verdict, rule)
    assert got[2] == {n: s for n, _, s in RULES}[rule]


def test_decide_covers_every_combination():
    for combo in itertools.product(ANSWERS, repeat=6):
        criteria = dict(zip(CRITERIA_IDS, combo))
        if check_criteria(criteria):
            continue
        assert decide(criteria)[0] in VERDICTS


def test_rule_text_matches_design():
    assert RULES[0] == (1, "참고", "지금 쓸 물건이 아니라 알아 둘 자료다")
    assert RULES[8] == (9, "시범", "쓸 조건을 갖췄다. 작게 써 보고 결과를 기록한다")


@pytest.mark.parametrize(
    "value, fragment",
    [
        (None, "criteria가 없음"),
        ("예", "맵이어야 함"),
        ({**ALL_YES, "extra": "예"}, "알 수 없는 질문: extra"),
        ({k: "예" for k in CRITERIA_IDS if k != "clean"}, "빠진 질문: clean"),
        ({**ALL_YES, "fit": "yes"}, "fit: 예, 아니오, 모름 중 하나여야 함"),
        ({**ALL_YES, "fit": "모름"}, "proof가 예나 아니오이면 usable과 fit은 예여야 함"),
        (
            {**ALL_YES, "proof": "아니오", "usable": "아니오"},
            "proof가 예나 아니오이면 usable과 fit은 예여야 함",
        ),
    ],
)
def test_check_criteria_problems(value, fragment):
    assert any(fragment in p for p in check_criteria(value))


def test_check_criteria_accepts_valid():
    assert check_criteria(answers()) == []
    assert check_criteria(ALL_YES) == []


def test_decide_rejects_invalid():
    with pytest.raises(ValueError):
        decide({"usable": "예"})


CONDITION_TEXTS = {
    1: "질문 1의 답이 아니오", 2: "질문 3의 답이 아니오", 3: "질문 4의 답이 아니오", 4: "질문 5의 답이 아니오",
    5: "질문 6의 답이 아니오", 6: "질문 2의 답이 아니오", 7: "질문 1~5 가운데 모름이 있다", 8: "질문 6의 답이 예",
    9: "위의 어느 것도 아니다",
}
SINGLE_TRIGGERS = {1: ("usable", "아니오"), 2: ("data", "아니오"), 3: ("source", "아니오"), 4: ("clean", "아니오"),
                   5: ("proof", "아니오"), 6: ("fit", "아니오"), 8: ("proof", "예")}


def first_trigger(c):
    for number in range(1, 10):
        if number in SINGLE_TRIGGERS:
            key, answer = SINGLE_TRIGGERS[number]
            if c[key] == answer:
                return number
        elif number == 7:
            if any(c[k] == "모름" for k in CRITERIA_IDS[:5]):
                return 7
        else:
            return 9


def test_rule_conditions_text():
    assert RULE_CONDITIONS == CONDITION_TEXTS
    assert list(RULE_CONDITIONS) == [number for number, _, _ in RULES]


def test_changed_cells():
    by_id = {c["id"]: c for c in CRITERIA}
    assert by_id["fit"]["yes"] == "운영 문서(CONTEXT.md)에 적힌 직군 업무 가운데 구체적인 업무를 하나 이상 댈 수 있다"
    assert by_id["proof"]["unknown"] == "아직 써 보지 않았다. 써 본 기록이 없으면 AI는 언제나 이 답을 쓴다"


def test_rule_conditions_match_decide():
    checked = 0
    for combo in itertools.product(ANSWERS, repeat=len(CRITERIA_IDS)):
        c = dict(zip(CRITERIA_IDS, combo))
        if check_criteria(c):
            continue
        assert decide(c)[1] == first_trigger(c), c
        checked += 1
    assert checked > 0
    for number, (key, answer) in SINGLE_TRIGGERS.items():
        text = RULE_CONDITIONS[number]
        assert f"질문 {CRITERIA_IDS.index(key) + 1}" in text and answer in text


def test_verdict_short_covers_every_verdict():
    assert list(VERDICT_SHORT) == list(VERDICTS)
    assert VERDICT_SHORT == {"채택": "바로 쓴다", "시범": "작게 써 본다", "연구": "확인을 기다린다", "참고": "알아만 둔다",
                             "보류": "쓰지 않는다"}


def numbers(result):
    return [s["number"] for s in result["steps"]]


def test_check_todo_has_one_text_per_question():
    assert tuple(CHECK_TODO) == CRITERIA_IDS
    assert CHECK_TODO["usable"] == "1차 출처에서 지금 내려받거나 접속할 수 있는지 본다"
    assert CHECK_TODO["proof"] == "작은 업무 하나에 써 보고 결과를 적는다"


def test_next_steps_research():
    r = next_steps(answers(data="모름", clean="모름"))
    assert (r["now"], r["rule"], r["next"], r["blocked"]) == ("연구", 7, "시범", None)
    assert numbers(r) == [3, 5]
    assert all(s["needed"] == "예" and s["current"] == "모름" for s in r["steps"])
    assert [s["todo"] for s in r["steps"]] == [CHECK_TODO["data"], CHECK_TODO["clean"]]
    assert [s["id"] for s in r["steps"]] == ["data", "clean"]
    assert r["steps"][0]["question"] == CRITERIA[2]["question"]


def test_next_steps_pilot_and_adopt():
    r = next_steps(answers())
    assert (r["now"], r["next"], r["blocked"], numbers(r)) == ("시범", "채택", None, [6])
    assert r["steps"][0]["needed"] == "예" and r["steps"][0]["todo"] == CHECK_TODO["proof"]
    r = next_steps(answers(proof="예"))
    assert (r["now"], r["next"], r["blocked"], r["steps"]) == ("채택", None, None, [])


def test_next_steps_reference_rule_six():
    r = next_steps(answers(fit="아니오"))
    assert (r["now"], r["rule"], r["next"], r["blocked"], numbers(r)) == ("참고", 6, "시범", None, [2])
    r = next_steps(answers(fit="아니오", clean="모름"))
    assert (r["next"], numbers(r)) == ("연구", [2])


@pytest.mark.parametrize("changes, rule", [
    ({"usable": "아니오"}, 1), ({"data": "아니오"}, 2), ({"source": "아니오"}, 3), ({"clean": "아니오"}, 4),
    ({"proof": "아니오"}, 5),
])
def test_next_steps_blocked(changes, rule):
    r = next_steps(answers(**changes))
    assert (r["rule"], r["next"], r["steps"]) == (rule, None, [])
    assert r["blocked"] == RULES[rule - 1][2]


def test_next_steps_rejects_bad_criteria():
    with pytest.raises(ValueError):
        next_steps({"usable": "예"})


def test_next_steps_research_with_proof_already_yes_still_goes_to_pilot():
    r = next_steps(answers(data="모름", proof="예"))
    assert (r["now"], r["next"]) == ("연구", "시범")
