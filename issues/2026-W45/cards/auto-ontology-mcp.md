---
title: Auto Ontology MCP
url: https://github.com/gogoymh/auto-ontology-mcp
one_liner: 영수증, 논문, 노트를 에이전트가 읽어 질문할 수 있는 개인 지식 저장소로 쌓는 로컬 MCP 서버
tags: [스태프, 공통]
install: 필요
time: 15분
criteria:
  usable: 예
  fit: 예
  data: 예
  source: 예
  clean: 모름
  proof: 모름
reason: 로컬에서 돌고 문서 정리 업무에 맞지만 MCP 서버의 보안 검사 결과가 아직 없고 써 본 기록이 없다
scan: 미검사
checked: 2026-12-13
trial:
  needs: [uv, Python 3.12 이상]
  setup:
    - uvx --from git+https://github.com/gogoymh/auto-ontology-mcp auto-ontology-mcp demo
  check: uvx --from git+https://github.com/gogoymh/auto-ontology-mcp auto-ontology-mcp --version
  prompt: |
    auto-ontology 도구로 지식 저장소에 들어 있는 데모 문서 세 건을 읽고, 각 문서의 핵심 사실을 표로 정리해 줘. 그다음 금액이 적힌 항목만 골라 합계를 내고 출처 문서를 같이 알려 줘.
  verified: 2026-12-12
  verified_on: Windows 11, Python 3.13
  verified_result: 0.7.0
---

## 무엇인가

MCP 서버다. 에이전트가 문서에서 읽은 사실은 표로, 개념은 서로 연결된 쪽으로, 인용할 문장은 검색 색인으로 저장한다. 나중에 질문하면 출처와 함께 정확한 숫자를 돌려준다. 데이터베이스에 붙이면 SQL 질의도 돕는다. NVIDIA Auto Ontology의 아이디어와 코드를 바탕으로 만들었지만 NVIDIA와는 관련이 없다고 README가 밝힌다. 라이선스는 Apache-2.0이다.

## 업무 적용 분야

스태프 직군이 영수증, 명세서, 계약 메모를 모아 합계를 묻는 회계 정리에 쓸 수 있다. 전략 직군의 자료 조사 노트 정리에도 댈 수 있다. 공통 업무로는 회의 노트 검색이 있다.

## 써 보려면

설치 없이는 쓸 수 없다. 코딩 에이전트(Claude Code, Codex, Cursor 등)에 MCP로 붙여 쓴다. `uv`가 있으면 `uvx --from git+https://github.com/gogoymh/auto-ontology-mcp auto-ontology-mcp demo`로 데모 자료를 만들고, 에이전트의 MCP 등록은 README의 안내를 따른다. 모델 API 키는 필요 없고 에이전트의 모델을 그대로 쓴다.

## 판정과 근거

- 지금 쓸 수 있는 물건인가: 예. 설치되고 버전이 나온다. (이 PC에서 확인, GitHub 저장소)
- 업무에 쓸 곳이 있는가: 예. 스태프 직군의 문서 정리와 질의에 댈 수 있다. (CONTEXT.md)
- 사내 자료를 밖으로 보내지 않고 쓸 수 있는가: 예. 저장소는 내 PC에 만들어진다. 에이전트의 모델에는 내용이 전달되므로 승인된 모델만 쓴다. (README)
- 출처와 이용 조건이 확인되는가: 예. 개인 개발자가 만들었지만 저장소와 Apache-2.0이 분명하다. (저장소 LICENSE)
- 알려진 결격 사유가 없는가: 모름. MCP 서버인데 보안 검사(SkillSpector) 결과가 이 저장소에 없다. 의존성 잠금 파일이 없어 OSV 조회 대상도 없었다.
- 사내에서 써 보고 효과를 확인했는가: 모름. 아직 써 보지 않았다.

## 주의

마지막 커밋은 2026-12-13(저장소 수집 기준)으로 갱신은 활발하나 개인 프로젝트라 지속 관리 여부는 확인 필요. 코드 검사에서 텔레메트리와 모델 SDK는 탐지되지 않았다. 선택 기능(`semantic`)은 로컬 임베딩 모델을 내려받고, 웹 클라이언트용 HTTP 전송은 토큰을 요구한다고 README가 밝힌다. README에 따르면 연결한 데이터베이스 주소(비밀번호 포함)가 `~/.auto-ontology-mcp`의 파일에 평문으로 저장된다. 첫 커밋은 2026-11-06(KST)이다. 실제 문서를 넣기 전에 승인된 모델인지 확인한다.

## 출처

- [auto-ontology-mcp 저장소](https://github.com/gogoymh/auto-ontology-mcp) (2026-12-12). 첫 커밋 2026-11-06 KST.
