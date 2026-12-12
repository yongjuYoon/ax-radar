---
title: AI-DLC
url: https://awslabs.github.io/aidlc-workflows/
one_liner: 단계와 승인 게이트가 있는 AI 개발 방법론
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
checked: 2026-12-12
---

## 무엇인가

AWS Labs가 공개한 AI 코딩 에이전트용 개발 수명주기 방법론이다. 요구 정리부터 운영까지 5개 국면 33개 단계로 나누고, 단계마다 사람의 승인 문턱을 둔다. Claude Code, Codex CLI, Cursor, GitHub Copilot, Kiro 등 여러 에이전트에서 같은 엔진으로 돌도록 규칙 파일과 `aidlc` 명령을 함께 준다. 라이선스는 MIT-0이다.

## 우리 일의 어디에

SW 직군이 제조 소프트웨어를 개발할 때 요구, 설계, 구현, 시험의 기록을 에이전트와 함께 남기는 틀로 쓸 수 있다. 승인 문턱이 있어 사람이 단계마다 확인하는 방식이다. 개발 외 직군에게는 쓸 곳이 없다.

## 써 보려면

설치 없이는 쓸 수 없다. 공식 설치는 `curl ... | sh`나 `irm ... | iex`처럼 내려받은 스크립트를 바로 실행하는 방식이라 내용을 먼저 읽고 쓴다. 스크립트를 쓰지 않으려면 릴리스의 복사용 묶음(`aidlc-copy-runtime`)을 받아 프로젝트에 복사하는 길이 있고 Bun이 필요하다. 설치 뒤 프로젝트에서 `aidlc config --harness claude`와 `aidlc doctor`를 돌리고 `/aidlc <요청>`으로 시작한다. 권장 모델은 Claude Opus 5.5라고 README가 적는다.

## 판정과 근거

- 지금 쓸 수 있는 물건인가: 예. 최신 릴리스 v2.12.0(2026-12-10 KST)을 지금 설치한다. https://github.com/awslabs/aidlc-workflows/releases/tag/v2.12.0
- 우리 업무에 쓸 곳이 있는가: 예. SW 직군의 개발 절차와 기록 관리에 댈 수 있다. https://github.com/awslabs/aidlc-workflows#readme
- 사내 자료를 밖으로 보내지 않고 쓸 수 있는가: 모름. 방법론과 규칙 파일은 내 PC에 있으나 자료는 쓰는 에이전트와 모델이 어디로 보내는지에 달렸다. 설치와 갱신은 GitHub 릴리스에 접속하며 `--offline --from`으로 막을 수 있다고 문서가 적는다. https://github.com/awslabs/aidlc-workflows/blob/main/docs/guide/18-install-and-lifecycle.md
- 출처와 이용 조건이 확인되는가: 예. AWS Labs 저장소이고 LICENSE가 MIT-0다. https://github.com/awslabs/aidlc-workflows/blob/main/LICENSE
- 알려진 결격 사유가 없는가: 모름. 2026-12-12에도 갱신되고 보관 처리되지 않았다. 보안 권고 1건(보고서 생성기의 저장형 XSS, 중간)은 고쳐졌다고 표시된다. 그러나 규칙 파일과 훅을 포함한 묶음의 보안 검사 결과를 읽지 못했다(SkillSpector 정적 검사는 이 조사에서 끝내지 못함). https://github.com/awslabs/aidlc-workflows/security/advisories
- 우리 조직에서 써 보고 효과를 확인했는가: 모름. 아직 써 보지 않았다.

## 주의

- 설치되는 훅과 규칙은 에이전트가 따르는 지시문이다. 켜기 전에 읽는다.
- 2.12는 스크립트 호환이 깨지는 변경이 있고, 팀 작업은 모두가 2.12 이상이어야 한다고 릴리스 노트가 적는다.
- 릴리스는 며칠 간격으로 나오고 미리보기 판도 올라온다. 사내에서는 판을 고정해 쓴다.
- 비용(토큰)은 단계가 많아 늘어날 수 있다. 재지 않았다.

## 출처

- [aidlc-workflows](https://github.com/awslabs/aidlc-workflows) (2026-12-12)
- [v2.12.0 릴리스](https://github.com/awslabs/aidlc-workflows/releases/tag/v2.12.0) (2026-12-12)
- [문서 사이트](https://awslabs.github.io/aidlc-workflows/) (2026-12-12)
