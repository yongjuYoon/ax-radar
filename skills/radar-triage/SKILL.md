---
name: radar-triage
description: Use when the AX radar inbox has untriaged items that need Korean summaries, job tags and relevance scores before the weekly issue is built.
---

# radar-triage

## 개요

수집한 항목에 한국어 요약, 종류, 직군, 관련도를 붙인다. 채택이나 시범 같은 판정은 하지 않는다. 판정은 사람이 한다.

## 순서

1. `CONTEXT.md`를 읽는다. 직군과 관심사의 기준이 여기 있다.
2. `ax-radar inbox --limit 50 --out inbox.json`을 실행한다. 0건이면 여기서 끝낸다.
3. 항목마다 기록을 만들어 `triage.json`에 JSON 배열로 쓴다.
4. `ax-radar triage-apply triage.json`을 실행한다. 오류가 나오면 그 기록을 고쳐 파일 전체를 다시 적용한다. 하나라도 틀리면 전체가 거부된다.
5. 받은 항목이 0건이 될 때까지 2~4를 되풀이한다.
6. `ax-radar issue`를 실행하고 후보 수를 알린다.

## 기록 형식

| 필드 | 값 |
| --- | --- |
| `id` | inbox의 값 그대로 |
| `summary_ko` | 한국어 한두 문장, 200자 이내 |
| `kind` | 도구, 스킬, 사례, 기능, 연구 중 하나 |
| `tags` | 기구, 공정, 설비, 로봇, SW, 공통 중 하나 이상 |
| `relevance` | 0~5 정수 |
| `reason` | 관련도의 근거, 200자 이내 |
| `installable` | 설치하거나 실행하는 것이면 true |
| `model` | 선택. 분류에 쓴 모델 이름 |

## 관련도 기준

| 점수 | 기준 |
| --- | --- |
| 5 | 이번 달 안에 써 볼 수 있고 효과를 잴 방법이 보인다 |
| 4 | 쓸 수 있으나 준비(보안 검토, 데이터, 환경)가 필요하다 |
| 3 | 방향은 맞지만 당장 쓸 곳이 분명하지 않다 |
| 2 | 알아 두면 좋은 동향이다 |
| 1 | 관련이 약하다 |
| 0 | 무관하거나 광고, 채용, 실적 발표다 |

## 규칙

- 제목과 요약만으로 판단한다. 관련도 4 이상으로 보이는데 정보가 모자랄 때만 원문을 연다. 토큰을 아낀다.
- 과장 문구를 옮기지 않는다.
- 자체 보고 수치는 "자체 보고"라고 적는다.
- 별 수는 부풀릴 수 있다. 별 수만으로 관련도를 올리지 않는다. 새로 생긴 저장소는 `reason`에 "신생 저장소"라고 적는다.
- `data/*.jsonl`을 직접 고치지 않는다.
- 내부 정보를 쓰지 않는다.

## 모델

분류는 가벼운 모델로 충분하다.

## 흔한 실수

- 허용되지 않은 `kind`나 `tags` 값을 쓴다.
- 이미 분류한 id를 다시 넣는다.
- 요약을 영어로 쓴다.
- 200자를 넘긴다.

## 완성 예시

inbox 항목 하나다.

```json
{
  "id": "0123456789ab",
  "source": "Example Blog",
  "title": "Introducing a skill scanner for agents",
  "url": "https://example.com/skill-scanner",
  "published": "2026-12-10",
  "summary": "A scanner that checks agent skills before they are installed.",
  "collected_at": "2026-12-11T21:17:00Z"
}
```

이에 대한 기록 하나다.

```json
{
  "id": "0123456789ab",
  "summary_ko": "에이전트 스킬을 설치하기 전에 검사하는 스캐너를 소개한다.",
  "kind": "도구",
  "tags": ["SW", "공통"],
  "relevance": 4,
  "reason": "외부 스킬을 들이기 전 검사 단계로 쓸 수 있으나 보안 검토가 필요하다.",
  "installable": true
}
```
