---
title: Codex 0.171.0과 GPT-6.2 Sol, Astra
url: https://github.com/openai/codex/releases/tag/rust-v0.171.0
one_liner: 코딩 작업을 대신 해 주는 OpenAI의 에이전트 Codex와 새 모델을 쓰게 해 주는 도구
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
scan: DO_NOT_INSTALL (66점)
checked: 2026-12-13
---

## 이런 일을 해 준다

- 코드를 쓰고 고친다. 예: "이 함수에 오류 처리를 더해 줘"라고 하면 코드가 바뀌어 돌아온다.
- 코드를 검토하고 데이터를 분석한다. 예: 설비 로그 파일을 주면 이상 구간을 찾는 스크립트가 나온다.
- 모델을 골라 쓴다. 예: 어려운 일에는 Astra, 일상 업무에는 기본값인 Sol을 고른다(OpenAI 글의 설명).

## 이런 분께

- **SW:** 코드 작성, 리뷰, 데이터 분석, 설비 로그 처리 스크립트 작성. 개발자가 아닌 직군에는 맞지 않는다.

## 써 보면 이렇게

입력: 터미널에서 `codex`를 실행하고 공개 코드 한 조각에 대해 개선 요청을 적는다.
결과: 에이전트가 수정 방안과 바뀐 코드를 돌려준다.

## 쓰기 전에 알아 둘 것

- 모델이 OpenAI 서비스에서 돌아 코드와 프롬프트가 밖으로 나간다. OpenAI 글에는 데이터 통제 설명이 없다.
- 저장소 코드 검사에서 Statsig 텔레메트리(사용 통계 전송)와 OpenAI 모델 주소가 탐지됐다.
- 내부 자료를 넣지 않는 공개 코드 실험으로 한정한다.
- API 가격은 백만 토큰당 Astra 입력 8달러, 출력 40달러, Sol 입력 2달러, 출력 10달러다(OpenAI가 밝힌 값).
- 로그인은 ChatGPT 계정(Plus, Pro, Business, Edu, Enterprise 요금제)이나 API 키로 한다(README).
- OpenAI 글에는 날짜가 없다. 발표일은 11-17로 전해지나 확인하지 못했고, 이 카드의 날짜는 릴리스(2026-11-20) 기준이다.
- 저장소에 든 스킬 7개의 보안 검사(SkillSpector, 2026-12-13)는 DO_NOT_INSTALL, 66점이다. 높음은 `skill-creator/scripts/init_skill.py`의 자기 수정 1건과 문서 2건이다.
- 의존성 취약점 184건(높음 38, 치명 2)이 조회됐다(OSV). Codex 본체 코드의 보안 검사는 하지 않았다.
- 이번 버전(0.171.0)은 모델 목록에 GPT-6.2 Sol(기본값)과 Astra를 더하고 터미널의 작업공간 기능을 기본으로 켰다. 이미 떠 있는 앱 서버에서 비대화 세션을 이어 가는 `codex exec --remote`도 더해졌다.

## 시작하는 법

설치가 필요하다. 약 20분 걸리고 ChatGPT 계정이나 API 키가 필요하다. 사내에서는 외부 전송 승인을 먼저 받는다.

1. 도구를 설치한다(아래 명령 1). README는 Homebrew, 설치 스크립트, 바이너리 내려받기도 안내한다.
2. 도구를 실행한다(아래 명령 2).
3. ChatGPT 계정으로 로그인한다.

```
# 1. 설치
npm install -g @openai/codex
# 2. 실행
codex
```

## 자주 묻는 질문

- **회사 코드를 넣어도 되나?** 안 된다. 코드와 프롬프트가 OpenAI로 나가므로 공개 코드로만 시험한다.
- **비개발자도 쓰나?** 터미널 작업이 필요해 코딩 없이 쓰기 어렵다.

## 판정과 근거

- 지금 쓸 수 있는 물건인가: 예. 공개 저장소의 릴리스와 모델 목록으로 확인된다. (Codex 릴리스)
- 업무에 쓸 곳이 있는가: 예. SW 직군의 개발과 데이터 분석에 댈 수 있다. (CONTEXT.md)
- 사내 자료를 밖으로 보내지 않고 쓸 수 있는가: 아니오. 모델이 OpenAI 서비스에서 돌아 코드와 프롬프트가 밖으로 나간다. 글에는 데이터 통제 설명이 없다. 저장소 코드 검사에서도 Statsig 텔레메트리와 OpenAI 모델 주소가 탐지됐다. (OpenAI 소개 글, 저장소 코드 검사)
- 출처와 이용 조건이 확인되는가: 예. OpenAI가 만들었고 Codex 저장소는 Apache-2.0이다. (Codex README)
- 알려진 결격 사유가 없는가: 모름. 저장소에 든 스킬 7개에 대한 SkillSpector 검사(2026-12-13)는 DO_NOT_INSTALL, 66점이고 완전한 검사다. 높음은 `skill-creator/scripts/init_skill.py`의 자기 수정 1건과 문서 2건이다. OSV 조회에서는 의존성 취약점 184건(높음 38, 치명 2)이 나왔다. 둘 다 사람이 가려 읽을 자료이고 자동으로 결격 처리하지 않는다. Codex 본체 코드의 보안 검사는 하지 않았다.
- 사내에서 써 보고 효과를 확인했는가: 모름. 아직 써 보지 않았다.

## 출처

- [Codex rust-v0.171.0](https://github.com/openai/codex/releases/tag/rust-v0.171.0) (2026-12-12)
- [GPT-6.2 Astra와 Sol 소개](https://openai.com/index/introducing-gpt-6-2-astra-sol) (2026-12-12)
- [openai/codex](https://github.com/openai/codex) (2026-12-12)
