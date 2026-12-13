---
title: CodeGraph
url: https://github.com/colbymchenry/codegraph
one_liner: 코드의 함수와 호출 관계를 내 PC에서 지도처럼 만들어 코딩 에이전트가 빨리 찾게 해 주는 도구
tags: [SW]
install: 필요
time: 15분
criteria:
  usable: 예
  fit: 예
  data: 예
  source: 예
  clean: 모름
  proof: 모름
reason: 코드를 내 PC에서 색인하는 MIT 도구다. 사용 통계는 끄는 것을 전제로 한다. 절감 수치는 만든 쪽의 보고이고, MCP 서버라 보안 검사를 거쳐야 하는데 아직 결과가 없다.
scan: 미검사
checked: 2026-12-13
trial:
  needs: [Node.js, npm]
  setup:
    - npm i -g @colbymchenry/codegraph
  check: codegraph --version
  prompt: |
    CodeGraph를 이 저장소에 연결해서 써 줘. 먼저 codegraph install로 지금 쓰는 에이전트에 MCP 서버를 등록하고, 이 저장소 폴더에서 codegraph init으로 색인을 만들어 줘. 그다음 로그를 읽어 들이는 함수를 하나 골라서, 그 함수를 바꾸면 영향받는 호출 위치를 CodeGraph로 찾아 파일별로 정리해 줘. 사용 통계는 codegraph telemetry off로 꺼 줘.
  verified: 2026-12-12
  verified_on: Windows 11, Node v26.15.0 (폴더 안 --prefix 설치로 같은 패키지 확인)
  verified_result: 1.6.7
---

## 이런 일을 해 준다

- 저장소의 함수, 클래스, 호출 관계를 미리 색인(찾기 쉬운 목록)으로 만들어 내 PC에 그래프로 둔다.
  예: 저장소 폴더에서 `codegraph init`을 하면 → 내 PC의 `.codegraph` 폴더에 색인이 생긴다.
- 에이전트가 파일을 일일이 뒤지는 대신 MCP(에이전트에 기능을 붙이는 연결 방식) 도구로 그래프에 묻는다.
  예: "이 함수를 바꾸면 어디가 깨지나"라고 물으면 → 영향받는 호출 위치를 파일별로 받는다.
- 파일이 바뀌면 색인을 자동으로 갱신한다.
  예: 코드를 고친 뒤 → 다시 색인하지 않아도 그래프가 따라 바뀐다.

## 이런 분께

- **SW:** 오래된 제조 소프트웨어를 고치기 전에 영향 범위를 에이전트에게 묻는다. 큰 저장소에서 에이전트가 쓰는 탐색 횟수와 토큰을 줄이는 것이 목적이다.

설비나 공정 직군의 일에는 직접 닿지 않는다.

## 써 보면 이렇게

입력: 저장소에서 로그를 읽어 들이는 함수를 하나 골라, 그 함수를 바꾸면 영향받는 호출 위치를 CodeGraph로 찾아 달라고 시킨다.
결과: 호출 위치가 파일별로 정리돼 나온다. 이 카드는 패키지 설치와 버전(1.6.7) 확인까지만 했고 이 질문은 직접 돌려 보지 않았다.

## 쓰기 전에 알아 둘 것

- 색인은 내 PC의 `.codegraph` 폴더에 만든다. 사용 통계에는 코드, 경로, 파일명, 질의가 들어가지 않는다고 문서가 적는다.
- 사용 통계가 켜져 있는지 기본값은 README에서 명확히 확인하지 못했다(설치 때 묻는다고 한다).
- 통계는 `codegraph telemetry off`, 환경 변수 `CODEGRAPH_TELEMETRY=0`, `DO_NOT_TRACK=1` 중 하나로 끈다. 사내 구역에서는 끈 것을 확인하고 쓴다.
- 토큰과 호출 절감 수치는 만든 쪽의 보고이고 재지 않았다.
- MCP 서버인데 보안 검사(SkillSpector) 결과가 아직 없다.
- 릴리스는 서명되고 증명(attestation, 만든 곳을 확인하는 기록)이 붙는다고 문서가 적지만 검증하지 않았다.
- 설치 스크립트를 내려받아 바로 실행하는 방식(curl, irm)도 있으나 npm 설치를 권한다.
- 같은 저장소가 호스팅 제품(CodeGraph 플랫폼)의 대기자 모집을 함께 한다. 이 카드는 로컬 도구만 다룬다.

## 시작하는 법

설치가 필요하다(Node.js와 npm). 약 15분. 별도 계정이나 승인은 확인되지 않았고, 사내 구역에서는 통계를 끈 뒤에 쓴다.

1. 도구를 설치한다(아래 명령 1).
2. 새 터미널에서 쓰는 에이전트에 연결한다(아래 명령 2).
3. 각 저장소에서 초기화를 하고(아래 명령 3) 통계를 끈다(아래 명령 4).

제거는 아래 명령 5로 한다.

```
# 1. 설치
npm i -g @colbymchenry/codegraph
# 2. 쓰는 에이전트에 연결
codegraph install
# 3. 저장소 초기화(저장소마다)
codegraph init
# 4. 통계 끄기
codegraph telemetry off
# 5. 제거
codegraph uninstall
```

## 자주 묻는 질문

- **코드가 밖으로 나가나?** 색인은 내 PC에 만든다. 통계에 코드가 들어가지 않는다고 문서가 적지만, 사내 구역에서는 통계를 끈다.

## 판정과 근거

- 지금 쓸 수 있는 물건인가: 예. v1.6.7(2026-12-01 KST)이 npm과 GitHub 릴리스로 나와 있다. https://github.com/colbymchenry/codegraph/releases/tag/v1.6.7
- 업무에 쓸 곳이 있는가: 예. SW 직군의 코드 영향 범위 파악에 댈 수 있다. (CONTEXT.md)
- 사내 자료를 밖으로 보내지 않고 쓸 수 있는가: 예. 색인은 내 PC의 .codegraph 폴더에 만들고, 통계에는 코드, 경로, 파일명, 질의가 들어가지 않는다고 문서가 적는다. 다만 통계는 끄는 것을 전제로 한다. https://github.com/colbymchenry/codegraph#telemetry
- 출처와 이용 조건이 확인되는가: 예. MIT 라이선스이고 저장소가 공개돼 있다. https://github.com/colbymchenry/codegraph
- 알려진 결격 사유가 없는가: 모름. 최근 갱신되고 보관 처리되지 않았으며 공개된 보안 권고는 0건이다. 그러나 MCP 서버인데 보안 검사(SkillSpector) 결과가 없다. 의존성 조회(OSV)는 잠금 파일 5개에서 취약점 110건(치명 1건, 높음 41건)을 찾았고, 대부분 문서 사이트 쪽 개발 의존성일 수 있으나 가려 보지 않았다. 사람이 읽어야 하며 자동 결격은 적용하지 않는다.
- 사내에서 써 보고 효과를 확인했는가: 모름. 아직 써 보지 않았다.

## 출처

- [CodeGraph 저장소와 README](https://github.com/colbymchenry/codegraph) (2026-12-12)
- [v1.6.7 릴리스](https://github.com/colbymchenry/codegraph/releases/tag/v1.6.7) (2026-12-12)
