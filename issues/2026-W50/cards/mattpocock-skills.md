---
title: mattpocock/skills
url: https://github.com/mattpocock/skills
one_liner: 에이전트에게 요구를 캐묻게 하고 테스트부터 쓰게 하는 작은 스킬(작업 지침) 모음
tags: [SW]
install: 필요
time: 20분
criteria:
  usable: 예
  fit: 예
  data: 모름
  source: 예
  clean: 모름
  proof: 모름
reason: MIT로 공개된 개발 스킬 모음이다. 자료가 어디로 가는지는 쓰는 에이전트에 달렸다. 보안 검사에서 높은 점수의 발견이 나왔고 사람이 가려 읽어야 한다.
scan: DO_NOT_INSTALL (80점)
checked: 2026-12-13
trial:
  needs: [git]
  setup:
    - git clone https://github.com/mattpocock/skills.git
  check: git -C skills rev-parse --short HEAD
  prompt: |
    skills 폴더의 grill-me 스킬을 읽고, 내가 만들려는 "설비 알람 로그를 요약해 주는 작은 스크립트"에 대해 그 스킬 방식대로 질문을 해 줘. 한 번에 하나씩 묻고, 각 질문에 네가 추천하는 답도 함께 보여 줘. 사내 자료는 쓰지 않고 가상의 로그 형식으로 진행해 줘.
  verified: 2026-12-12
  verified_on: Windows 11, git 2.56
  verified_result: 26fa27a
---

## 이런 일을 해 준다

- 만들기 전에 요구를 먼저 캐묻게 한다(grill-me).
  예: "설비 알람 로그를 요약하는 스크립트를 만들 거야"라고 하면 → 에이전트가 질문을 하나씩 하고 추천 답도 보여 준다.
- 테스트부터 쓰게 한다(tdd).
  예: 기능을 요청하면 → 시험 코드부터 쓰고 구현한다.
- 버그를 단계별로 추적한다(diagnosing-bugs).
  예: 오류 증상을 알려 주면 → 원인을 단계별로 좁힌다.

## 이런 분께

- **SW:** 코딩 에이전트와 일할 때 요구를 정리하고 테스트를 먼저 쓰게 한다.
- grill-me는 코드가 아닌 기획이나 문서 작업 전의 질문 정리에도 쓸 수 있다고 README가 적는다.

## 써 보면 이렇게

입력: "grill-me 스킬 방식으로 내가 만들려는 스크립트에 대해 질문해 줘."
결과: 에이전트가 한 번에 하나씩 묻고 질문마다 추천 답을 함께 보여 준다.

## 쓰기 전에 알아 둘 것

- 보안 검사(SkillSpector 2.13.8 `--no-llm`)가 DO_NOT_INSTALL, 62점을 냈다. 사람이 가려 읽어야 하며 자세한 것은 아래 판정과 근거에 있다.
- 검사는 저장소 전체를 대상으로 했다. 설치되는 스킬만 따로 검사한 것이 아니다.
- 스킬 가운데 `git push`와 `git reset --hard`를 막는 훅 스크립트(`block-dangerous-git.sh`)가 있다. 훅은 내 PC에서 명령을 실행하므로 켜기 전에 읽는다.
- 플러그인 자동 갱신은 검토 없이 새 지시문이 들어올 수 있다는 뜻이다. 사내에서는 갱신을 막고 검토한 판을 쓴다.
- 자료가 어디로 가는지는 쓰는 에이전트와 모델에 달렸다. 일부 스킬이 GitHub 이슈를 만드는 등 외부 서비스를 부른다.

## 시작하는 법

설치가 필요하다. 약 20분 걸린다. 필요한 승인은 따로 적혀 있지 않다.

1. 에이전트별 명령으로 설치한다. Claude Code는 아래 명령 1이다. Codex는 아래 명령 2 다음 명령 3이다. 그 밖의 에이전트는 아래 명령 4다.
2. 설치 뒤 한 번 `/setup-matt-pocock-skills`를 돌려 이슈 트래커(할 일 관리 도구)와 문서 위치를 정한다.
3. 스킬을 불러 쓴다.

```
# 1. Claude Code
claude plugin install mattpocock-skills@claude-plugins-official
# 2. Codex: 마켓플레이스 추가
codex plugin marketplace add mattpocock/skills
# 3. Codex: 플러그인 설치
codex plugin add mattpocock-skills@mattpocock
# 4. 그 밖의 에이전트
npx skills@latest add mattpocock/skills
```

## 자주 묻는 질문

- **사내 자료로 시험해도 되나?** 먼저 가상의 자료로 해 본다. 검사 발견을 읽기 전에는 사내 자료를 쓰지 않는다.

## 판정과 근거

- 지금 쓸 수 있는 물건인가: 예. 저장소와 플러그인으로 지금 설치한다. 마지막 릴리스는 v1.3.2(2026-10-29)이고 main에는 2026-12-12까지 커밋이 이어진다. https://github.com/mattpocock/skills/releases/tag/v1.3.2
- 업무에 쓸 곳이 있는가: 예. SW 직군의 요구 정리, 테스트 우선 개발, 버그 진단에 댈 수 있다. https://github.com/mattpocock/skills#readme
- 사내 자료를 밖으로 보내지 않고 쓸 수 있는가: 모름. 스킬은 글 파일이고 자료가 어디로 가는지는 이를 돌리는 에이전트와 모델에 달렸다. 일부 스킬이 GitHub 이슈를 만드는 등 외부 서비스를 부른다. 확인 필요.
- 출처와 이용 조건이 확인되는가: 예. 만든 이가 분명하고 GitHub가 MIT로 표시한다. https://github.com/mattpocock/skills
- 알려진 결격 사유가 없는가: 모름. 갱신 중이고 보관 처리되지 않았으며 공개된 보안 권고는 없다. 그러나 SkillSpector 2.13.8의 정적 검사(`--no-llm`)가 DO_NOT_INSTALL, 62점을 냈다(스킬 40건 전부 검사, 코드 HIGH 6, 문서 HIGH 3). 상위 발견은 git-guardrails-claude-code의 에이전트 설정 폴더 접근과 훅 스크립트, to-tickets의 연쇄 호출, to-questionnaire의 "Anti-Refusal" 문구다. 의존성 조회(OSV)에서는 저장소 개발용 `package-lock.json`의 cross-spawn 치명 1건 등 취약점 10건이 나왔고 실행 시 치명은 0건이다. 발견은 사람이 읽어야 하며 자동으로 결격 처리하지 않는다. 스킬 자체의 악성 동작은 찾지 못했으나 사람이 판단한 결과가 아니므로 모름으로 둔다.
- 사내에서 써 보고 효과를 확인했는가: 모름. 아직 써 보지 않았다.

## 출처

- [mattpocock/skills](https://github.com/mattpocock/skills) (2026-12-12)
- [v1.3.2 릴리스](https://github.com/mattpocock/skills/releases/tag/v1.3.2) (2026-12-12)
- [SkillSpector](https://github.com/NVIDIA/SkillSpector) (2026-12-12)
