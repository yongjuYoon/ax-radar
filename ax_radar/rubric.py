"""Verdict rubric: six questions, an ordered rule table and what each verdict means."""

from ax_radar.vocab import VERDICTS

ANSWERS = ("예", "아니오", "모름")

CRITERIA = (
    {
        "id": "usable",
        "question": "지금 쓸 수 있는 물건인가",
        "yes": "지금 내려받거나 접속해서 쓸 수 있는 도구, 기능, 스킬, 모델이다(공개 프리뷰 포함)",
        "no": "글, 사례, 방법론, 목록이나 비교 사이트처럼 읽는 자료다. 또는 아직 나오지 않았다",
        "unknown": "출처에서 확인하지 못했다",
    },
    {
        "id": "fit",
        "question": "업무에 쓸 곳이 있는가",
        "yes": "운영 문서(CONTEXT.md)에 적힌 직군 업무 가운데 구체적인 업무를 하나 이상 댈 수 있다",
        "no": "댈 수 없다",
        "unknown": "무엇을 하는 것인지 확인하지 못했다",
    },
    {
        "id": "data",
        "question": "사내 자료를 밖으로 보내지 않고 쓸 수 있는가",
        "yes": "내 PC나 사내 서버에서만 돈다. 또는 사내 자료를 넣지 않는 용도만으로 충분히 쓸모가 있다",
        "no": "쓰려면 사내 자료(문서, 코드, 회의 내용, 프롬프트)를 외부 서비스로 보내야 한다",
        "unknown": "자료가 어디로 가는지 확인하지 못했다",
    },
    {
        "id": "source",
        "question": "출처와 이용 조건이 확인되는가",
        "yes": "만든 곳이 분명하고, 라이선스나 이용 조건을 1차 출처에서 확인했으며 업무 사용을 막지 않는다",
        "no": "만든 곳이 불분명하다. 또는 조건이 업무 사용을 막는다",
        "unknown": "확인하지 못했다",
    },
    {
        "id": "clean",
        "question": "알려진 결격 사유가 없는가",
        # `yes` is the one-sentence form; the reader page shows `yes_lead` and the three `yes_items` as a list.
        "yes_lead": "셋을 모두 확인했다",
        "yes_items": (
            "최근 1년 안에 갱신됐고 보관(더 이상 고치지 않는 상태) 처리되지 않았다",
            "고쳐지지 않은 보안 문제나 악성 사례 보고가 없다",
            "스킬, 플러그인, MCP 서버라면 보안 검사 결과를 읽었고 실제 문제가 없다",
        ),
        "yes": (
            "셋을 모두 확인했다: 최근 1년 안에 갱신됐고 보관(더 이상 고치지 않는 상태) 처리되지 않았다. "
            "고쳐지지 않은 보안 문제나 악성 사례 보고가 없다. "
            "스킬, 플러그인, MCP 서버라면 보안 검사 결과를 읽었고 실제 문제가 없다"
        ),
        "no": "셋 가운데 하나라도 어긋난다",
        "unknown": "하나라도 확인하지 못했다(스킬, 플러그인, MCP 서버인데 검사 전인 경우 포함)",
    },
    {
        "id": "proof",
        "question": "사내에서 써 보고 효과를 확인했는가",
        "yes": "시범 결과가 기록돼 있고 효과가 있었다",
        "no": "써 봤지만 효과가 없었다",
        "unknown": "아직 써 보지 않았다. 써 본 기록이 없으면 AI는 언제나 이 답을 쓴다",
    },
)

CRITERIA_IDS = tuple(c["id"] for c in CRITERIA)

# (number, verdict, reason sentence); the first matching rule wins.
RULES = (
    (1, "참고", "지금 쓸 물건이 아니라 알아 둘 자료다"),
    (2, "보류", "사내 자료를 밖으로 보내야만 쓸 수 있다"),
    (3, "보류", "출처나 이용 조건에 문제가 있다"),
    (4, "보류", "알려진 결격 사유가 있다"),
    (5, "보류", "써 봤지만 효과가 없었다"),
    (6, "참고", "업무에 쓸 곳을 아직 찾지 못했다"),
    (7, "연구", "쓰기 전에 확인할 것이 남았다"),
    (8, "채택", "사내에서 써 보고 효과를 확인했다"),
    (9, "시범", "쓸 조건을 갖췄다. 작게 써 보고 결과를 기록한다"),
)

# rule number -> the condition in words a reader can follow; questions are numbered by CRITERIA order.
RULE_CONDITIONS = {
    1: "질문 1의 답이 아니오",
    2: "질문 3의 답이 아니오",
    3: "질문 4의 답이 아니오",
    4: "질문 5의 답이 아니오",
    5: "질문 6의 답이 아니오",
    6: "질문 2의 답이 아니오",
    7: "질문 1~5 가운데 모름이 있다",
    8: "질문 6의 답이 예",
    9: "위의 어느 것도 아니다",
}

# verdict -> (meaning, what the reader should do); key order follows vocab.VERDICTS.
_VERDICT_INFO = {
    "채택": ("사내에서 써 보고 효과를 확인했다", "해당 업무에 바로 쓴다"),
    "시범": (
        "쓸 조건은 갖췄지만 사내 결과는 아직 없다",
        "작은 일 하나에 써 보고 결과를 운영자에게 알린다",
    ),
    "연구": (
        "쓰기 전에 확인할 것이 남았다",
        "아직 쓰지 않는다. 확인이 끝나면 판정이 바뀐다",
    ),
    "참고": (
        "지금 쓸 물건이 아니거나 업무에 쓸 곳을 찾지 못했다",
        "이런 것이 있다는 것만 알아 둔다",
    ),
    "보류": (
        "사내 자료를 밖으로 보내야 하거나 결격 사유가 있다",
        "쓰지 않는다. 이유가 풀리면 다시 본다",
    ),
}
VERDICT_INFO = {v: _VERDICT_INFO[v] for v in VERDICTS}
# The action of each verdict in a few words, for the tiles and cards of the reader page.
VERDICT_SHORT = {"채택": "바로 쓴다", "시범": "작게 써 본다", "연구": "확인을 기다린다", "참고": "알아만 둔다",
                 "보류": "쓰지 않는다"}

_FIVE = ("usable", "fit", "data", "source", "clean")


def check_criteria(value: object) -> list[str]:
    """Return a list of problems with a criteria answer map (empty when valid)."""
    if value is None:
        return ["criteria가 없음"]
    if not isinstance(value, dict):
        return ["criteria는 맵이어야 함"]
    problems = []
    unknown = [str(k) for k in value if k not in CRITERIA_IDS]
    if unknown:
        problems.append("알 수 없는 질문: " + ", ".join(unknown))
    missing = [k for k in CRITERIA_IDS if k not in value]
    if missing:
        problems.append("빠진 질문: " + ", ".join(missing))
    for key in CRITERIA_IDS:
        if key in value and value[key] not in ANSWERS:
            problems.append(f"{key}: 예, 아니오, 모름 중 하나여야 함")
    if not problems and value["proof"] != "모름":
        if value["usable"] != "예" or value["fit"] != "예":
            problems.append("proof가 예나 아니오이면 usable과 fit은 예여야 함")
    return problems


def decide(criteria: dict[str, str]) -> tuple[str, int, str]:
    """Return (verdict, rule number, reason sentence); raise ValueError on bad input."""
    problems = check_criteria(criteria)
    if problems:
        raise ValueError("\n".join(problems))
    c = criteria
    matches = {
        1: c["usable"] == "아니오",
        2: c["data"] == "아니오",
        3: c["source"] == "아니오",
        4: c["clean"] == "아니오",
        5: c["proof"] == "아니오",
        6: c["fit"] == "아니오",
        7: any(c[k] == "모름" for k in _FIVE),
        8: c["proof"] == "예",
        9: True,
    }
    for number, verdict, sentence in RULES:
        if matches[number]:
            return verdict, number, sentence
    raise AssertionError("rule 9 always matches")


# question id -> what to check to turn the answer into 예 (shared by the operator page and the radar-promote skill).
CHECK_TODO = {
    "usable": "1차 출처에서 지금 내려받거나 접속할 수 있는지 본다",
    "fit": "CONTEXT.md의 직군 업무 가운데 쓸 곳 하나를 구체적으로 적는다",
    "data": "설정과 문서에서 자료가 어디로 가는지 본다. 기본으로 켜진 사용 통계와 원격 호출을 찾는다",
    "source": "만든 곳과 라이선스 파일을 1차 출처에서 확인한다",
    "clean": "최근 1년 안의 갱신, 보관 여부, 공개 보안 권고, 스킬·플러그인·MCP면 보안 검사 결과를 본다",
    "proof": "작은 업무 하나에 써 보고 결과를 적는다",
}


def _step(number: int, current: str) -> dict:
    criterion = CRITERIA[number - 1]
    return {"number": number, "id": criterion["id"], "question": criterion["question"], "current": current,
            "needed": "예", "todo": CHECK_TODO[criterion["id"]]}


def next_steps(criteria: dict[str, str]) -> dict:
    """What has to change to reach the next verdict: now, rule, next (or None), blocked reason (or None), steps."""
    now, rule, sentence = decide(criteria)
    result = {"now": now, "rule": rule, "next": None, "blocked": None, "steps": []}
    if now == "채택":
        return result
    if rule <= 5:
        result["blocked"] = sentence
        return result
    if rule == 6:
        steps = [_step(2, criteria["fit"])]
        changed = {**criteria, "fit": "예"}
    elif rule == 7:
        steps = [_step(n, "모름") for n, k in enumerate(CRITERIA_IDS[:5], start=1) if criteria[k] == "모름"]
        changed = {**criteria, **{s["id"]: "예" for s in steps}}
    else:
        steps = [_step(6, criteria["proof"])]
        changed = {**criteria, "proof": "예"}
    result["steps"] = steps
    result["next"] = "시범" if rule == 7 else decide(changed)[0]
    return result
