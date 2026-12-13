---
title: jev-router
url: https://github.com/gargpratyush/jev-router
one_liner: 작업이 쉬운지 어려운지에 따라 저가 모델과 고성능 모델을 골라 쓰게 해 주는 Claude Code, Codex용 도구
tags: [SW]
install: 필요
time: 10분
criteria:
  usable: 예
  fit: 예
  data: 아니오
  source: 예
  clean: 모름
  proof: 모름
reason: 어느 모델로 보낼지 정하려고 프롬프트 글을 외부 서비스(TypeSafe)로 보낸다. 보안 검사(SkillSpector)는 문제를 찾지 못했으나 이 답은 사람이 검토하기 전이다.
scan: SAFE (0점)
checked: 2026-12-13
---

## 이런 일을 해 준다

- Claude Code나 Codex(코드를 대신 짜 주는 AI)를 감싸서 실행한다.
  예: `jev-claude`로 시작하면 → 평소처럼 쓰면서 모델이 자동으로 골라진다.
- 새 사용자 턴(내가 한 번 말하는 단위)마다 쉬운 일은 빠른 모델로, 어려운 일은 강한 모델로 보낸다.
  예: 간단한 질문은 빠른 모델로, 어려운 설계 질문은 강한 모델로 → 간다.
- 설명용 스킬(jev-explain)이 함께 들어 있다.
  예: 이 도구가 하는 일을 → 스킬에게 설명해 달라고 한다.

## 이런 분께

- **SW:** 에이전트 비용을 줄이는 데 댈 수 있다.
- 프롬프트 글이 매 턴 외부로 나가므로 사내 코드나 문서를 다루는 세션에는 쓸 수 없다. 사내 자료를 넣지 않는 개인 학습용에만 의미가 있다.

## 써 보면 이렇게

입력: `jev-claude`로 Claude Code를 시작하고 평소처럼 일을 시킨다.
결과: 턴마다 라우팅(모델 고르기) 결과에 따라 모델이 바뀐다. 이 동작은 키 발급이 필요해 직접 확인하지 못했다.

## 쓰기 전에 알아 둘 것

- 모델을 고르려고 프롬프트 글이 외부 서비스(TypeSafe)로 나간다. 그 호출에 API 키가 필요하다.
- 세션 중 프롬프트와 라우팅 요청, 응답이 임시 폴더(Windows는 %TEMP%의 jev-claude)에 7일간 남는다. 본인만 읽도록 권한이 걸리지만 사내 PC에서는 지워야 한다.
- 선택한 모델을 Claude Code의 기본값으로 저장했다가 종료 때 되돌린다고 README가 적는다.
- 라우팅 정확도와 절감 효과는 확인 필요.
- 서비스(TypeSafe)의 이용 조건은 확인하지 못했다.
- 보안 검사(SkillSpector `--no-llm`)는 SAFE였다. 사람이 검토하기 전이다.
- 같은 계열의 로컬 대안은 Kev 카드를 본다.

## 시작하는 법

설치가 필요하다. 약 10분 걸린다. TypeSafe에서 API 키를 받아야 한다. 키 발급이 필요한 외부 계정이라 미리 해 보지 않았다.

1. 도구를 설치한다(아래 명령 1).
2. 받은 키를 `~/.jev-router.env`에 적는다.
3. 에이전트에 맞는 명령으로 실행한다(아래 명령 2, 3).

```
# 1. 설치
npm install -g jev-router
# 2. Claude로 실행
jev-claude
# 3. Codex로 실행
jev-codex
```

## 자주 묻는 질문

- **회사 코드를 넣어도 되나?** 아니다. 프롬프트 글이 매 턴 외부 서비스로 나간다.

## 판정과 근거

- 지금 쓸 수 있는 물건인가: 예. npm으로 설치해 쓴다. 릴리스 태그는 없고 마지막 변경은 2026-09-19이다. https://github.com/gargpratyush/jev-router
- 업무에 쓸 곳이 있는가: 예. SW 직군의 에이전트 비용 관리에 댈 수 있다. (CONTEXT.md)
- 사내 자료를 밖으로 보내지 않고 쓸 수 있는가: 아니오. 사용자의 프롬프트 글이 라우팅 결정을 위해 TypeSafe로 보내진다고 README의 한계 항목이 적는다. https://github.com/gargpratyush/jev-router#limitations
- 출처와 이용 조건이 확인되는가: 예. 개인 저장소이고 MIT 라이선스다. 서비스(TypeSafe)의 이용 조건은 확인하지 못했다.
- 알려진 결격 사유가 없는가: 모름. 마지막 변경(2026-09-19)은 1년 안이다. SkillSpector 정적 검사(2026-12-13, `--no-llm`)는 SAFE(0점), 파일 1건 전부 검사, 의존성 잠금 파일 없음이었다. 스킬을 함께 싣고 Claude Code 설정을 바꾸는 래퍼이므로 검사 결과를 사람이 검토하기 전까지 모름으로 둔다. 검사 결과로 자동 결격 처리는 하지 않는다.
- 사내에서 써 보고 효과를 확인했는가: 모름. 아직 써 보지 않았다.

## 출처

- [jev-router 저장소와 README](https://github.com/gargpratyush/jev-router) (2026-12-12)
