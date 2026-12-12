"""The instruction a visitor pastes into their own agent to install and check a tool."""

STEP_NAMES = ("사전 점검", "회사 규칙 점검", "결격 점검", "설치", "확인", "전송 점검", "등록", "보고")


def _one_line(text: str) -> str:
    return " ".join(str(text).split())


def agent_prompt(card: dict, verdict: str, open_questions: list[str]) -> str:
    """Korean instruction, independent of the agent kind. Uses only the card's own url and commands."""
    trial = card["trial"]
    where = f" ({_one_line(card['url'])})" if card["url"] else ""
    lines = [f"다음 도구를 내 PC에 설치하고 점검해 줘: {_one_line(card['title'])}{where}", ""]
    if verdict == "연구" and open_questions:
        lines += ["아직 확인이 남은 도구다. 남은 것:", *[f"- {q}" for q in open_questions], ""]
    lines += ["아래 여덟 단계를 순서대로 한다. 단계마다 한 일과 결과를 짧게 적는다. 어느 단계든 막히면 멈추고 알린다.", ""]
    lines += ["1. 사전 점검", "운영체제를 알린다. 아래가 있는지 하나씩 확인한다. 없으면 멈추고 알린다."]
    lines += [f"- {_one_line(need)}" for need in trial["needs"]] or ["- (먼저 있어야 하는 것 없음)"]
    lines += ["", "2. 회사 규칙 점검",
              "인터넷에서 내려받는 설치가 막힌 곳이면 멈추고 알린다.", "",
              "3. 결격 점검",
              "설치하기 전에 본다. 라이선스 파일과 종류, 마지막 갱신 날짜, 보관(archived) 처리 여부, 공개된 보안 권고를 "
              "확인하고 찾은 것과 못 찾은 것을 적는다. 하나라도 걸리면 멈추고 알린다. 설치하지 않는다.", "",
              "4. 설치", "아래 명령을 한 줄씩 순서대로 실행한다. 각 명령의 결과를 적는다. "
              "pip가 막히면(externally-managed-environment) 가상 환경을 만들어 그 안에 설치한다.", "",
              "```", *trial["setup"], "```", "",
              "5. 확인", "아래 명령을 실행해 설치됐음을 보인다.", "", "```", trial["check"].strip(), "```", "",
              "6. 전송 점검",
              "설치한 뒤 본다. 밖으로 자료를 보내는 기본 설정(사용 통계, 원격 호출)이 있는지 보고 "
              "찾은 것과 못 찾은 것을 적는다.", "",
              "7. 등록", "스킬이나 MCP 서버면 지금 쓰는 에이전트의 방식대로 등록한다. 방식을 모르면 등록하지 않고 알린다.", "",
              "8. 보고",
              "단계마다 `통과`, `실패`, `확인 못함`을 표로 낸다. 모두 통과면 \"설치 완료, 점검 완료\"라고 알리고 "
              "아래 예시 요청을 보여 준다. 예시 요청은 실행하지 말고 보여 주기만 한다.", "", "```", trial["prompt"].strip(), "```"]
    return "\n".join(lines) + "\n"
