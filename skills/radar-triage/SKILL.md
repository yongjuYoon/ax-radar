---
name: radar-triage
description: Use when the AX radar inbox has untriaged items that need Korean summaries, job tags and relevance scores before the weekly issue is built.
---

# radar-triage

## 개요

수집한 항목에 한국어 요약, 종류, 직군, 관련도를 붙인다. 채택이나 시범 같은 판정은 하지 않는다. 판정은 사람이 한다.

독자는 셋이다. SW 개발자, SW 개발자가 아닌 엔지니어, 스태프(인사, 회계, 전략, 구매 같은 지원 업무)와 마케팅이다. 같은 항목이라도 독자에 따라 쓸모가 다르므로, 누가 바로 쓸 수 있는지를 기준으로 직군과 관련도를 정한다.

## 구역

이 저장소는 두 구역에서 쓴다. 공개 구역은 공개 저장소를 개인 PC에서 쓰는 경우다. 사내 구역은 조직 안에 복제해 쓰는 경우로 사내 데이터를 밖으로 보내지 않는다(공개 자료를 읽으러 웹에 접속하는 것은 된다). 분류는 두 구역 모두에서 같은 방식으로 한다.

- 분류는 받은 항목(`inbox.json`)과 `CONTEXT.md`만 보고 한다.
- 사내 구역에서는 조직이 승인한 모델만 쓴다.
- 사내 정보는 요약과 근거에 쓰지 않는다. 이 저장소는 공개 자료만 다루기 때문이다.

## 순서

1. `CONTEXT.md`를 읽는다. 직군과 관심사의 기준이 여기 있다.
2. `ax-radar inbox --limit 50 --out inbox.json`을 실행한다. 0건이면 여기서 끝낸다.
3. 항목마다 기록을 만들어 `triage.json`에 JSON 배열로 쓴다.
4. `ax-radar triage-apply triage.json`을 실행한다. 오류가 나오면 그 기록을 고쳐 파일 전체를 다시 적용한다. 하나라도 틀리면 전체가 거부된다.
5. 받은 항목이 0건이 될 때까지 2~4를 되풀이한다.
6. `ax-radar issue`를 실행해 주간 브리핑을 만들고 후보 수를 알린다. 화면(웹 페이지)은 따로 만들 필요가 없다. `ax-radar serve`가 요청마다 만든다. 파일이 필요한 사람이 있으면 `ax-radar site`를 실행해 `site/index.html`을 만든다.

## 기록 형식

| 필드 | 값 |
| --- | --- |
| `id` | inbox의 값 그대로 |
| `summary_ko` | 한국어 한두 문장, 200자 이내 |
| `kind` | 도구, 스킬, 사례, 기능, 연구 중 하나 |
| `tags` | 기구, 공정, 설비, 로봇, SW, 스태프, 마케팅, 공통 중 하나 이상 |
| `relevance` | 0~5 정수 |
| `reason` | 관련도의 근거, 200자 이내 |
| `installable` | 설치하거나 실행하는 것이면 true |
| `model` | 선택. 분류에 쓴 모델 이름 |

## 직군 고르는 기준

- `스태프`: 인사, 회계, 전략, 구매 같은 지원 업무에 바로 쓰이는 것.
- `마케팅`: 시장 조사, 콘텐츠, 고객 자료에 쓰이는 것.
- `공통`: 문서, 표, 발표 자료, 번역, 회의록처럼 누구나 쓰는 것.
- 개발 도구에는 `스태프`나 `마케팅`을 붙이지 않는다.

`reason`에는 "설치나 코딩 없이 쓸 수 있음" 또는 "설치와 개발 환경이 필요함" 중 하나를 적는다. 비개발 독자는 이것으로 써 볼 수 있는지 가른다. 정보가 모자라면 "정보 부족"과 위 문구 중 하나(알 수 없으면 알 수 없다는 말)를 `reason`에 함께 적는다.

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

- 제목과 요약만으로 판단한다. 토큰을 아낀다. 정보가 모자라면 관련도를 보수적으로 매기고 `reason`에 "정보 부족"이라고 적는다.
- 과장 문구를 옮기지 않는다.
- 자체 보고 수치는 "자체 보고"라고 적는다.
- 별 수는 부풀릴 수 있다. 별 수만으로 관련도를 올리지 않는다. 새로 생긴 저장소는 `reason`에 "신생 저장소"라고 적는다.
- `data/*.jsonl`을 직접 고치지 않는다.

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
  "summary": "A scanner that checks agent skills before they are installed."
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

스태프 독자용 항목과 기록의 예다. 제목은 일반적인 사무 글을 가정한 것이다.

```json
{
  "id": "fedcba987654",
  "source": "Example Blog",
  "title": "Checking purchase orders against invoices with an AI assistant",
  "url": "https://example.com/purchase-order-checks",
  "published": "2026-12-09",
  "summary": "A how-to on comparing purchase orders and invoices and listing mismatches."
}
```

```json
{
  "id": "fedcba987654",
  "summary_ko": "구매 주문서와 청구서를 AI 비서로 대조해 불일치 항목을 뽑는 방법을 소개한다.",
  "kind": "사례",
  "tags": ["스태프"],
  "relevance": 3,
  "reason": "설치나 코딩 없이 쓸 수 있음. 방향은 맞지만 사내 구매 양식에 맞는지는 확인이 필요하다.",
  "installable": false
}
```
