---
title: mattpocock/skills
url: https://github.com/mattpocock/skills
one_liner: 작고 조합할 수 있는 엔지니어링 스킬 모음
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
scan: DO_NOT_INSTALL (62점)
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

## 무엇인가

Total TypeScript로 알려진 Matt Pocock이 자기 에이전트 폴더에서 꺼내 공개한 스킬 모음이다. 요구를 먼저 캐묻는 grill-me, 테스트부터 쓰는 tdd, 버그를 단계별로 추적하는 diagnosing-bugs 같은 작은 스킬을 골라 조합해 쓴다. README는 특정 방법론이 과정을 통째로 쥐는 것과 달리 고쳐 쓰기 쉽게 만들었다고 설명한다. 라이선스는 MIT다.

## 업무 적용 분야

SW 직군이 코딩 에이전트와 일할 때 요구를 정리하고 테스트를 먼저 쓰게 하는 데 댈 수 있다. grill-me는 코드가 아닌 기획이나 문서 작업 전의 질문 정리에도 쓸 수 있다고 README가 적는다.

## 써 보려면

설치 없이는 쓸 수 없다. Claude Code는 `claude plugin install mattpocock-skills@claude-plugins-official`, Codex는 `codex plugin marketplace add mattpocock/skills` 다음 `codex plugin add mattpocock-skills@mattpocock`처럼 에이전트별 명령이 README에 있고, 그 밖의 에이전트는 `npx skills@latest add mattpocock/skills`다. 설치 뒤 한 번 `/setup-matt-pocock-skills`를 돌려 이슈 트래커와 문서 위치를 정한다. 플러그인은 스스로 갱신되므로 사내에서는 갱신을 막고 검토한 판을 쓰는 편이 안전하다.

## 판정과 근거

- 지금 쓸 수 있는 물건인가: 예. 저장소와 플러그인으로 지금 설치한다. 마지막 릴리스는 v1.3.2(2026-10-29)이고 main에는 2026-12-12까지 커밋이 이어진다. https://github.com/mattpocock/skills/releases/tag/v1.3.2
- 업무에 쓸 곳이 있는가: 예. SW 직군의 요구 정리, 테스트 우선 개발, 버그 진단에 댈 수 있다. https://github.com/mattpocock/skills#readme
- 사내 자료를 밖으로 보내지 않고 쓸 수 있는가: 모름. 스킬은 글 파일이고 자료가 어디로 가는지는 이를 돌리는 에이전트와 모델에 달렸다. 일부 스킬이 GitHub 이슈를 만드는 등 외부 서비스를 부른다. 확인 필요.
- 출처와 이용 조건이 확인되는가: 예. 만든 이가 분명하고 GitHub가 MIT로 표시한다. https://github.com/mattpocock/skills
- 알려진 결격 사유가 없는가: 모름. 갱신 중이고 보관 처리되지 않았으며 공개된 보안 권고는 없다. 그러나 SkillSpector 2.13.8의 정적 검사(`--no-llm`)가 DO_NOT_INSTALL, 62점을 냈다(스킬 40건 전부 검사, 코드 HIGH 6, 문서 HIGH 3). 상위 발견은 git-guardrails-claude-code의 에이전트 설정 폴더 접근과 훅 스크립트, to-tickets의 연쇄 호출, to-questionnaire의 "Anti-Refusal" 문구다. 의존성 조회(OSV)에서는 저장소 개발용 `package-lock.json`의 cross-spawn 치명 1건 등 취약점 10건이 나왔고 실행 시 치명은 0건이다. 발견은 사람이 읽어야 하며 자동으로 결격 처리하지 않는다. 스킬 자체의 악성 동작은 찾지 못했으나 사람이 판단한 결과가 아니므로 모름으로 둔다.
- 사내에서 써 보고 효과를 확인했는가: 모름. 아직 써 보지 않았다.

## 주의

- 검사는 저장소 전체를 대상으로 했다. 설치되는 스킬만 따로 검사한 것이 아니다.
- 스킬 가운데 `git push`와 `git reset --hard`를 막는 훅 스크립트(`block-dangerous-git.sh`)가 있다. 훅은 내 PC에서 명령을 실행하므로 켜기 전에 읽어 본다.
- 플러그인 자동 갱신은 검토 없이 새 지시문이 들어올 수 있다는 뜻이다.

## 출처

- [mattpocock/skills](https://github.com/mattpocock/skills) (2026-12-12)
- [v1.3.2 릴리스](https://github.com/mattpocock/skills/releases/tag/v1.3.2) (2026-12-12)
- [SkillSpector](https://github.com/NVIDIA/SkillSpector) (2026-12-12)
