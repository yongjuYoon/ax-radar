---
title: CodeGraph
url: https://github.com/colbymchenry/codegraph
one_liner: 코드베이스를 내 PC에서 지식 그래프로 색인해 코딩 에이전트의 탐색을 줄이는 MCP 도구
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

## 무엇인가

저장소의 함수, 클래스, 호출 관계를 미리 색인해 로컬 그래프로 만들어 두고, 코딩 에이전트가 파일을 일일이 뒤지는 대신 MCP 도구로 그래프를 묻게 하는 도구다. 파일이 바뀌면 자동으로 색인을 갱신한다. 라이선스는 MIT이고 Windows, macOS, Linux에서 돈다.

## 업무 적용 분야

SW 직군이 오래된 제조 소프트웨어를 고치기 전에 "이 함수를 바꾸면 어디가 깨지나"를 에이전트에게 묻는 일에 댈 수 있다. 큰 저장소에서 에이전트가 쓰는 탐색 횟수와 토큰을 줄이는 것이 목적이다. 설비나 공정 직군의 일에는 직접 닿지 않는다.

## 써 보려면

설치 없이는 쓸 수 없다. `npm i -g @colbymchenry/codegraph`로 설치하고, 새 터미널에서 `codegraph install`로 쓰는 에이전트에 연결한 뒤, 각 저장소에서 `codegraph init`을 한다. 제거는 `codegraph uninstall`이다.

## 판정과 근거

- 지금 쓸 수 있는 물건인가: 예. v1.6.7(2026-12-01 KST)이 npm과 GitHub 릴리스로 나와 있다. https://github.com/colbymchenry/codegraph/releases/tag/v1.6.7
- 업무에 쓸 곳이 있는가: 예. SW 직군의 코드 영향 범위 파악에 댈 수 있다. (CONTEXT.md)
- 사내 자료를 밖으로 보내지 않고 쓸 수 있는가: 예. 색인은 내 PC의 .codegraph 폴더에 만들고, 통계에는 코드, 경로, 파일명, 질의가 들어가지 않는다고 문서가 적는다. 다만 통계는 끄는 것을 전제로 한다. https://github.com/colbymchenry/codegraph#telemetry
- 출처와 이용 조건이 확인되는가: 예. MIT 라이선스이고 저장소가 공개돼 있다. https://github.com/colbymchenry/codegraph
- 알려진 결격 사유가 없는가: 모름. 최근 갱신되고 보관 처리되지 않았으며 공개된 보안 권고는 0건이다. 그러나 MCP 서버인데 보안 검사(SkillSpector) 결과가 없다. 의존성 조회(OSV)는 잠금 파일 5개에서 취약점 110건(치명 1건, 높음 41건)을 찾았고, 대부분 문서 사이트 쪽 개발 의존성일 수 있으나 가려 보지 않았다. 사람이 읽어야 하며 자동 결격은 적용하지 않는다.
- 사내에서 써 보고 효과를 확인했는가: 모름. 아직 써 보지 않았다.

## 주의

- 사용 통계가 켜져 있는지 기본값은 README에서 명확히 확인하지 못했고(설치 때 묻는다고 한다), 끄는 방법만 확인했다. `codegraph telemetry off`, 환경 변수 `CODEGRAPH_TELEMETRY=0`, `DO_NOT_TRACK=1` 중 하나로 끈다. 사내 구역에서는 끈 것을 확인하고 쓴다.
- 토큰과 호출 절감 수치는 만든 쪽의 보고이고 재지 않았다.
- 릴리스는 서명되고 증명(attestation)이 붙는다고 문서가 적지만 검증하지 않았다. 설치 스크립트를 내려받아 바로 실행하는 방식(curl, irm)도 있으나 npm 설치를 권한다.
- 같은 저장소가 호스팅 제품(CodeGraph 플랫폼)의 대기자 모집을 함께 한다. 이 카드는 로컬 도구만 다룬다.

## 출처

- [CodeGraph 저장소와 README](https://github.com/colbymchenry/codegraph) (2026-12-12)
- [v1.6.7 릴리스](https://github.com/colbymchenry/codegraph/releases/tag/v1.6.7) (2026-12-12)
