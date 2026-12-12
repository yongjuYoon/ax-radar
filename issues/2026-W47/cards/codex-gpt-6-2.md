---
title: Codex 0.171.0과 GPT-6.2 Sol, Astra
url: https://github.com/openai/codex/releases/tag/rust-v0.171.0
one_liner: OpenAI 코딩 에이전트 Codex에 새 모델 GPT-6.2 Sol과 Astra가 들어간 버전
tags: [SW, 공통]
install: 필요
time: 20분
criteria:
  usable: 예
  fit: 예
  data: 아니오
  source: 예
  clean: 모름
  proof: 모름
reason: 코딩 에이전트 업무에 쓸 수 있지만 쓰려면 코드와 프롬프트를 OpenAI로 보내야 한다
scan: 미검사
checked: 2026-12-12
---

## 무엇인가

OpenAI의 코딩 에이전트 Codex 0.171.0이 2026-11-20에 나왔다. 모델 목록에 GPT-6.2 Sol(기본값)과 Astra가 들어갔고, 터미널 화면의 작업공간 기능이 기본으로 켜지고, 이미 떠 있는 앱 서버에서 비대화 세션을 이어 가는 `codex exec --remote`가 더해졌다. OpenAI 글에 따르면 Astra는 어려운 일용, Sol은 일상 업무용이다.

## 우리 일의 어디에

SW 직군의 코드 작성, 리뷰, 데이터 분석과 설비 로그 처리 스크립트 작성에 쓸 수 있다.

## 써 보려면

비개발자는 코딩 없이 쓰기 어렵다. 터미널에서 `npm install -g @openai/codex`(공식 README는 다른 설치 방법도 안내) 뒤 `codex`를 실행하고 ChatGPT 계정으로 로그인한다. Plus 이상 요금제나 API 키가 필요하다.

## 판정과 근거

- 지금 쓸 수 있는 물건인가: 예. 공개 저장소의 릴리스와 모델 목록으로 확인된다. (Codex 릴리스)
- 우리 업무에 쓸 곳이 있는가: 예. SW 직군의 개발과 데이터 분석에 댈 수 있다. (CONTEXT.md)
- 사내 자료를 밖으로 보내지 않고 쓸 수 있는가: 아니오. 모델이 OpenAI 서비스에서 돌아 코드와 프롬프트가 밖으로 나간다. 글에는 데이터 통제 설명이 없다. (OpenAI 소개 글)
- 출처와 이용 조건이 확인되는가: 예. OpenAI가 만들었고 Codex 저장소는 Apache-2.0이다. (Codex README)
- 알려진 결격 사유가 없는가: 모름. 보안 검사를 하지 않았다.
- 우리 조직에서 써 보고 효과를 확인했는가: 모름. 아직 써 보지 않았다.

## 주의

API 가격(백만 토큰당 Astra 입력 8달러, 출력 40달러, Sol 입력 2달러, 출력 10달러)은 OpenAI가 밝힌 값이다. OpenAI 글에는 날짜가 없어 발표일은 11-17로 전해지나 확인하지 못했고, 이 카드의 날짜는 릴리스 기준이다. 내부 자료를 넣지 않는 공개 코드 실험으로 한정한다.

## 출처

- [Codex rust-v0.171.0](https://github.com/openai/codex/releases/tag/rust-v0.171.0) (2026-12-12)
- [GPT-6.2 Astra와 Sol 소개](https://openai.com/index/introducing-gpt-6-2-astra-sol) (2026-12-12)
- [openai/codex](https://github.com/openai/codex) (2026-12-12)
