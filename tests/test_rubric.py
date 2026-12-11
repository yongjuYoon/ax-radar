import itertools

import pytest

from ax_radar.rubric import (
    ANSWERS,
    CRITERIA,
    CRITERIA_IDS,
    RULES,
    VERDICT_INFO,
    check_criteria,
    decide,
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
