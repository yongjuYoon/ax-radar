# AGENTS.md

## 이 저장소가 하는 일

공개 소스의 AI 도구와 사례를 매일 모으고, 에이전트가 분류하고, 사람이 판정한다. 결과는 주간 카드와 판정표(`RADAR.md`)로 남긴다.

## 주간 작업

먼저 `CONTEXT.md`를 읽는다. 그다음 작업에 맞는 스킬을 읽고 따른다.

- 분류: `skills/radar-triage/SKILL.md`
- 카드: `skills/radar-card/SKILL.md`

## 명령

```
pip install -e ".[dev]"
python -m pytest -q
```

- `ax-radar collect`: 소스에서 새 항목을 모은다.
- `ax-radar inbox`: 분류하지 않은 항목을 JSON으로 낸다.
- `ax-radar triage-apply`: 분류 JSON을 검증하고 저장한다.
- `ax-radar issue`: 주간 이슈 README를 만든다.
- `ax-radar render`: `radar.yaml`로 `RADAR.md`를 만든다.

## 규칙

- `data/*.jsonl`은 명령으로만 바꾼다.
- `RADAR.md`와 `issues/*/README.md`는 생성물이다. `radar.yaml`과 카드를 고친 뒤 다시 만든다.
- `radar.yaml`은 사람이 시킬 때만 고친다.
- 테스트는 네트워크를 쓰지 않는다.
- 비밀값과 내부 정보를 넣지 않는다.
- 사람이 읽는 글은 한국어로 쓴다. 식별자와 커밋 메시지는 영어로 쓴다.
