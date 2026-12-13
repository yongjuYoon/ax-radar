---
title: AI-DLC
url: https://awslabs.github.io/aidlc-workflows/
one_liner: AI 코딩 에이전트가 단계마다 사람의 승인을 받으며 개발을 진행하게 해 주는 방법론 도구
tags: [SW]
install: 필요
time: 1시간
criteria:
  usable: 예
  fit: 예
  data: 모름
  source: 예
  clean: 모름
  proof: 모름
reason: AWS Labs가 MIT-0으로 공개한 개발 방법론과 실행 규칙 묶음이다. 자료 흐름은 쓰는 에이전트에 달렸고 규칙 파일의 보안 검사는 아직 끝내지 못했다.
scan: 미검사
checked: 2026-12-13
---

## 이런 일을 해 준다

- 개발 과정을 요구 정리부터 운영까지 5개 국면 33개 단계로 나눠 에이전트가 순서대로 진행하게 한다.
  예: 만들고 싶은 기능을 말하면 → 요구, 설계, 구현, 시험이 단계별 기록으로 남는다.
- 단계마다 사람의 승인 문턱을 둔다.
  예: 설계 결과를 읽고 승인해야 → 구현 단계가 시작된다.
- 여러 코딩 에이전트(코드를 대신 짜 주는 AI)에서 같은 규칙으로 돌아간다. Claude Code, Codex CLI, Cursor, GitHub Copilot, Kiro가 해당한다.
  예: 팀원이 서로 다른 에이전트를 써도 → 같은 단계와 같은 기록 방식을 쓴다.

## 이런 분께

- **SW:** 제조 소프트웨어를 개발할 때 요구, 설계, 구현, 시험의 기록을 에이전트와 함께 남기는 틀로 쓴다.
- 개발 외 직군에게는 쓸 곳이 없다.

## 써 보면 이렇게

입력: 프로젝트에서 `/aidlc <요청>`으로 만들고 싶은 것을 적는다.
결과: 에이전트가 단계를 따라 진행하다가 승인 문턱마다 멈추고 사람의 확인을 기다린다.

## 쓰기 전에 알아 둘 것

- 설치되는 훅(특정 순간에 자동 실행되는 스크립트)과 규칙은 에이전트가 따르는 지시문이다. 켜기 전에 읽는다.
- 자료가 어디로 가는지는 쓰는 에이전트와 모델에 달렸다.
- 설치와 갱신은 GitHub 릴리스에 접속한다. `--offline --from`으로 막을 수 있다고 문서가 적는다.
- 2.12는 스크립트 호환이 깨지는 변경이 있다. 팀 작업은 모두가 2.12 이상이어야 한다고 릴리스 노트가 적는다.
- 릴리스는 며칠 간격으로 나오고 미리보기 판도 올라온다. 사내에서는 판을 고정해 쓴다.
- 비용(토큰)은 단계가 많아 늘어날 수 있다. 재지 않았다.
- 규칙 파일과 훅을 포함한 묶음의 보안 검사를 끝내지 못했다.
- 권장 모델은 Claude Opus 5.5라고 README가 적는다.

## 시작하는 법

설치가 필요하다. 약 1시간 걸린다. 필요한 승인은 따로 적혀 있지 않다.

1. 공식 설치 명령(curl이나 irm으로 스크립트를 받아 실행하는 한 줄)은 내려받은 스크립트를 바로 실행하는 방식이라 내용을 먼저 읽는다. 쓰지 않으려면 릴리스의 복사용 묶음(`aidlc-copy-runtime`)을 받아 프로젝트에 복사한다. 이 길은 Bun이 필요하다.
2. 프로젝트에서 설정과 점검을 돌린다(아래 명령 1, 2).
3. 에이전트에서 `/aidlc <요청>`으로 시작한다.

```
# 1. 설정
aidlc config --harness claude
# 2. 점검
aidlc doctor
```

## 자주 묻는 질문

- **사내 코드를 넣어도 되나?** 방법론과 규칙 파일은 내 PC에 있다. 자료는 쓰는 에이전트와 모델이 어디로 보내는지에 달렸으니 그것부터 확인한다.
- **비개발 직군도 쓰나?** 개발 과정을 위한 틀이라 쓸 곳이 없다.

## 판정과 근거

- 지금 쓸 수 있는 물건인가: 예. 최신 릴리스 v2.12.0(2026-12-10 KST)을 지금 설치한다. https://github.com/awslabs/aidlc-workflows/releases/tag/v2.12.0
- 업무에 쓸 곳이 있는가: 예. SW 직군의 개발 절차와 기록 관리에 댈 수 있다. https://github.com/awslabs/aidlc-workflows#readme
- 사내 자료를 밖으로 보내지 않고 쓸 수 있는가: 모름. 방법론과 규칙 파일은 내 PC에 있으나 자료는 쓰는 에이전트와 모델이 어디로 보내는지에 달렸다. 설치와 갱신은 GitHub 릴리스에 접속하며 `--offline --from`으로 막을 수 있다고 문서가 적는다. https://github.com/awslabs/aidlc-workflows/blob/main/docs/guide/18-install-and-lifecycle.md
- 출처와 이용 조건이 확인되는가: 예. AWS Labs 저장소이고 LICENSE가 MIT-0다. https://github.com/awslabs/aidlc-workflows/blob/main/LICENSE
- 알려진 결격 사유가 없는가: 모름. 2026-12-12에도 갱신되고 보관 처리되지 않았다. 보안 권고 1건(보고서 생성기의 저장형 XSS, 중간)은 고쳐졌다고 표시된다. 그러나 규칙 파일과 훅을 포함한 묶음의 보안 검사 결과를 읽지 못했다(SkillSpector 정적 검사는 이 조사에서 끝내지 못함). https://github.com/awslabs/aidlc-workflows/security/advisories
- 사내에서 써 보고 효과를 확인했는가: 모름. 아직 써 보지 않았다.

## 출처

- [aidlc-workflows](https://github.com/awslabs/aidlc-workflows) (2026-12-12)
- [v2.12.0 릴리스](https://github.com/awslabs/aidlc-workflows/releases/tag/v2.12.0) (2026-12-12)
- [문서 사이트](https://awslabs.github.io/aidlc-workflows/) (2026-12-12)
