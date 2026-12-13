---
title: jev-router
url: https://github.com/gargpratyush/jev-router
one_liner: 턴마다 프롬프트를 외부 서비스로 보내 저가 모델이나 고성능 모델을 고르는 Claude Code, Codex 라우터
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
scan: 미검사
checked: 2026-12-13
---

## 무엇인가

Claude Code나 Codex를 감싸서 새 사용자 턴마다 쉬운 일은 빠른 모델로, 어려운 일은 강한 모델로 보내 주는 실행 래퍼다. 판단은 TypeSafe의 Jev 서비스가 하고, 그 호출에 API 키가 필요하다. 설명용 스킬(jev-explain)이 함께 들어 있어 스킬로도 쓸 수 있고, 저장소를 에이전트의 스킬 폴더에 두면 된다. 라이선스는 MIT이다.

## 업무 적용 분야

SW 직군이 에이전트 비용을 줄이는 일에 댈 수 있다. 하지만 프롬프트 글이 매 턴 외부로 나가므로 사내 코드나 문서를 다루는 세션에는 쓸 수 없다. 사내 자료를 넣지 않는 개인 학습용에만 의미가 있다.

## 써 보려면

설치 없이는 쓸 수 없다. `npm install -g jev-router`로 설치하고 TypeSafe에서 받은 키를 `~/.jev-router.env`에 적은 뒤 `jev-claude`나 `jev-codex`로 실행한다. 키 발급이 필요한 외부 계정이라 미리 해 보지 않았다. 같은 계열의 로컬 대안은 Kev 카드를 본다.

## 판정과 근거

- 지금 쓸 수 있는 물건인가: 예. npm으로 설치해 쓴다. 릴리스 태그는 없고 마지막 변경은 2026-09-19이다. https://github.com/gargpratyush/jev-router
- 업무에 쓸 곳이 있는가: 예. SW 직군의 에이전트 비용 관리에 댈 수 있다. (CONTEXT.md)
- 사내 자료를 밖으로 보내지 않고 쓸 수 있는가: 아니오. 사용자의 프롬프트 글이 라우팅 결정을 위해 TypeSafe로 보내진다고 README의 한계 항목이 적는다. https://github.com/gargpratyush/jev-router#limitations
- 출처와 이용 조건이 확인되는가: 예. 개인 저장소이고 MIT 라이선스다. 서비스(TypeSafe)의 이용 조건은 확인하지 못했다.
- 알려진 결격 사유가 없는가: 모름. 마지막 변경(2026-09-19)은 1년 안이다. SkillSpector 정적 검사(2026-12-13, `--no-llm`)는 SAFE(0점), 파일 1건 전부 검사, 의존성 잠금 파일 없음이었다. 스킬을 함께 싣고 Claude Code 설정을 바꾸는 래퍼이므로 검사 결과를 사람이 검토하기 전까지 모름으로 둔다. 검사 결과로 자동 결격 처리는 하지 않는다.
- 사내에서 써 보고 효과를 확인했는가: 모름. 아직 써 보지 않았다.

## 주의

- 세션 중 프롬프트와 라우팅 요청, 응답이 임시 폴더(Windows는 %TEMP%의 jev-claude)에 7일간 남는다. 본인만 읽도록 권한이 걸리지만 사내 PC에서는 지워야 한다.
- 선택한 모델을 Claude Code의 기본값으로 저장했다가 종료 때 되돌린다고 README가 적는다.
- 라우팅 정확도와 절감 효과는 확인 필요.

## 출처

- [jev-router 저장소와 README](https://github.com/gargpratyush/jev-router) (2026-12-12)
