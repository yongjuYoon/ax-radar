---
title: Graphify
url: https://github.com/Graphify-Labs/graphify
one_liner: 코드와 문서, PDF를 서로 연결된 지도(그래프)로 만들어 질문할 수 있게 해 주는 코딩 에이전트용 스킬
tags: [설비, SW]
install: 필요
time: 15분
criteria:
  usable: 예
  fit: 예
  data: 예
  source: 예
  clean: 모름
  proof: 모름
reason: 코드는 내 PC에서 분석한다. 문서와 PDF는 쓰는 모델을 거치므로 사내 문서에는 사내 모델로만 쓴다. 과거 보안 권고 2건은 고쳐졌다. 보안 검사는 높은 발견이 나왔으나 끝까지 읽지 못해 사람이 검토해야 한다.
scan: 미검사
checked: 2026-12-13
trial:
  needs: [Python 3.11.5 이상 3.14 이하, uv]
  setup:
    - uv tool install graphifyy
  check: graphify --version
  prompt: |
    Graphify를 지금 쓰는 에이전트에 등록한 뒤(graphify install), 이 저장소를 코드만 그래프로 만들어 줘. 문서, PDF, 이미지는 모델로 보내지 않도록 --code-only를 쓰고, GRAPHIFY_BACKEND=none으로 모델 호출을 꺼 줘. 만들어진 GRAPH_REPORT.md를 읽고 가장 많이 연결된 모듈 다섯 개와 서로의 의존 관계를 쉬운 말로 설명해 줘.
  verified: 2026-12-12
  verified_on: Windows 11, Python 3.13 (폴더 안 venv의 pip로 같은 패키지 확인)
  verified_result: graphify 0.9.129
---

## 이런 일을 해 준다

- 코드, SQL 스키마(표 구조 정의), 설정, 문서, PDF를 읽어 노드(항목)와 연결로 된 그래프로 만든다.
  예: 폴더 하나를 넘기면 → 전체 연결 지도가 나온다.
- 파일을 다시 읽지 않고 그래프에 질문하게 한다.
  예: "가장 많이 연결된 모듈은 무엇인가?"라고 물으면 → 그래프에서 답한다.
- 연결마다 소스에 직접 있는 것(EXTRACTED)인지 추정한 것(INFERRED)인지 표시한다.
  예: 추정 연결만 모아서 → 사람이 따로 확인한다.

## 이런 분께

- **설비:** 설비 제어 코드와 설정, 매뉴얼 PDF를 한 그래프로 묶어 알람 처리 흐름을 따라간다. 문서와 PDF는 모델을 거친다.
- **SW:** 낯선 제조 소프트웨어 저장소의 구조를 파악한다.

## 써 보면 이렇게

입력: 에이전트에서 `/graphify .`를 입력한다. Codex는 `$graphify`다.
결과: graph.html, GRAPH_REPORT.md, graph.json 세 파일이 나온다.

## 쓰기 전에 알아 둘 것

- 코드는 내 PC에서 분석하고 모델을 쓰지 않는다. 문서, PDF, 이미지는 쓰는 모델로 간다. 사내 문서에는 사내 모델로만 쓰거나 `--code-only`로 코드만 처리한다.
- 모델 서비스를 설정하지 않아도 되지만 키가 환경에 있으면 자동으로 그 서비스를 고른다. 사내 구역에서는 GRAPHIFY_BACKEND를 명시한다.
- 사용 통계는 없다고 적고 코드에서도 전송이 검출되지 않았다.
- 보안 검사(SkillSpector `--no-llm`)는 DO_NOT_INSTALL을 냈다. 발견은 사람이 읽어야 하며 자세한 것은 아래 판정과 근거에 있다. 검사된 범위가 0%라 완전한 검사가 아니다.
- 과거 보안 권고 두 건은 신뢰하지 않는 저장소를 색인할 때 파일을 읽거나 SMB 인증을 유도하는 문제였다. 고쳐졌다. 외부에서 받은 저장소는 최신 버전으로만 색인한다.
- `graphify install` 대신 저장소의 스킬 폴더를 에이전트에 직접 두어 스킬로 쓸 수도 있다. 이 방식은 검사 발견을 읽은 뒤에 한다.
- README 상단에 호스팅 제품(app.graphify.com) 안내가 있다. 이 카드는 로컬 도구만 다룬다.

## 시작하는 법

설치가 필요하다. 약 15분 걸린다. Python 3.11.5 이상 3.14 이하와 uv(파이썬 도구 설치기)가 필요하다. 필요한 승인은 따로 적혀 있지 않다.

1. 도구를 설치한다(아래 명령 1).
2. Claude Code에 연결한다(아래 명령 2).
3. 에이전트에서 `/graphify .`를 입력한다.

```
# 1. 설치
uv tool install graphifyy
# 2. Claude Code에 연결
graphify install
```

## 자주 묻는 질문

- **사내 문서를 넣어도 되나?** 코드는 내 PC에서 끝나지만 문서와 PDF는 쓰는 모델로 간다. 사내 모델로만 쓴다.

## 판정과 근거

- 지금 쓸 수 있는 물건인가: 예. v0.9.129(2026-12-09 KST)가 PyPI와 GitHub에 나와 있다. https://github.com/Graphify-Labs/graphify/releases/tag/v0.9.129
- 업무에 쓸 곳이 있는가: 예. SW 직군의 코드 구조 파악, 설비 직군의 제어 코드와 매뉴얼 연결에 댈 수 있다. (CONTEXT.md)
- 사내 자료를 밖으로 보내지 않고 쓸 수 있는가: 예. 코드와 로컬 음성 변환은 내 PC에서 끝난다. 문서, PDF, 이미지는 쓰는 모델로 가므로 사내 모델로만 쓰거나 코드만 처리한다. 사용 통계는 없다고 적고 코드에서도 전송이 검출되지 않았다. 다만 코드에 OpenAI, Anthropic, Bedrock, Azure OpenAI SDK와 DeepSeek, Gemini 주소가 있어 모델 서비스를 고르면 문서 내용이 그쪽으로 간다. https://github.com/Graphify-Labs/graphify#privacy
- 출처와 이용 조건이 확인되는가: 예. Graphify Labs가 만들고 Apache-2.0이다. https://github.com/Graphify-Labs/graphify
- 알려진 결격 사유가 없는가: 모름. 갱신은 활발하고 보관 처리되지 않았다. 고위험 권고 2건(2026-09-27, 2026-11-23 공개)은 각각 0.9.70, 0.9.115에서 고쳐졌다. 그러나 2026-12-13의 SkillSpector 검사(`--no-llm`)는 DO_NOT_INSTALL(코드 HIGH 5, 문서 HIGH 2)을 냈다. 발견은 SKILL.md의 도구 매개변수 남용과 "Anti-Refusal" 문구 등이고 검사된 범위가 0%(파일 1건)라 완전한 검사가 아니다. 발견은 사람이 읽어야 하며 자동으로 결격 처리하지 않는다. 의존성 조회(OSV)는 취약점 30건, 치명과 높음 0건이었다. https://github.com/Graphify-Labs/graphify/security/advisories
- 사내에서 써 보고 효과를 확인했는가: 모름. 아직 써 보지 않았다.

## 출처

- [Graphify 저장소와 README](https://github.com/Graphify-Labs/graphify) (2026-12-12)
- [v0.9.129 릴리스](https://github.com/Graphify-Labs/graphify/releases/tag/v0.9.129) (2026-12-12)
- [보안 권고 목록](https://github.com/Graphify-Labs/graphify/security/advisories) (2026-12-12)
