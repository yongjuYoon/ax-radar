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
- `ax-radar site`: 읽는 화면을 `site/index.html` 한 파일로 쓴다(git이 무시한다).
- `ax-radar serve`: 같은 화면을 HTTP로 내준다. 기본 `127.0.0.1:8000`이고 읽기 전용이다.
- `ax-radar egress-check`: 이 복제본에서 밖으로 나가는 경로가 막혀 있는지 본다. 부모 폴더로 올라가며 저장소를 찾고, `원격 저장소 푸시` 줄이 `git 저장소가 아님`이면 확인된 것이 아니다.

## 규칙

- `data/*.jsonl`은 명령으로만 바꾼다.
- `RADAR.md`와 `issues/*/README.md`는 생성물이다. `radar.yaml`과 카드를 고친 뒤 다시 만든다.
- `radar.yaml`은 사람이 시킬 때만 고친다.
- 테스트는 네트워크를 쓰지 않는다.
- 비밀값과 내부 정보를 넣지 않는다.
- 사람이 읽는 글은 한국어로 쓴다. 식별자와 커밋 메시지는 영어로 쓴다.

## 개발 절차

코드, 테스트, 스킬, 설정을 바꾸는 일은 `docs/process/DEVELOPMENT.md`를 따른다. 반드시 지킬 것은 다섯이다.

1. 기능 변경은 설계 문서(`docs/superpowers/specs/`)와 계획(`docs/superpowers/plans/`)을 먼저 쓴다.
2. 테스트를 먼저 쓰고 실패를 본 뒤 구현한다.
3. Task마다 리뷰를 받고, 마지막에 브랜치 전체 리뷰를 받는다.
4. 테스트가 통과한 출력 없이 끝났다고 말하지 않는다.
5. `docs/superpowers/records/`에 개발 기록을 남긴다.

Superpowers 플러그인이 있으면 그 스킬(brainstorming, writing-plans, subagent-driven-development, verification-before-completion)을 쓴다. 없으면 `DEVELOPMENT.md`를 손으로 따른다.
`tools/process_gate.py`가 CI와 푸시 전 훅에서 위 산출물이 있는지 검사한다. 검사를 끄거나 피하지 않는다.

## 외부 전송 금지

- 밖으로 접속하는 코드는 `ax_radar/collect.py`의 `fetch_url`뿐이다. `AX_RADAR_ALLOW_NETWORK=1`일 때만 돈다.
- 사내 구역(조직 안의 복제본)에서는 이 변수와 토큰 변수(`GITHUB_TOKEN`, `GH_TOKEN`)를 두지 않는다. 웹을 열지 않고, 조직이 승인한 모델만 쓰고, 공개 원격으로 푸시하지 않는다.
- 새 네트워크 코드, 새 의존성, 외부 자원을 부르는 화면을 더하지 않는다.
- `ax-radar egress-check`로 확인한다. 자세한 것은 `docs/egress.md`.
- 화면 서버(`serve`)는 들어오는 접속만 받으므로 막지 않는다.
