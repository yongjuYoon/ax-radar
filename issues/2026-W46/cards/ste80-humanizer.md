---
title: STE80 Humanizer
url: https://github.com/Dodaios/ste80-humanizer
one_liner: AI가 쓴 글을 짧고 또렷한 문장으로 고쳐 쓰게 하는 스킬
tags: [공통, 설비, 스태프, 마케팅]
install: 필요
time: 10분
criteria:
  usable: 예
  fit: 예
  data: 예
  source: 예
  clean: 모름
  proof: 모름
reason: 매뉴얼과 보고서 글 다듬기에 쓸 수 있고 보안 검사는 주의(CAUTION)로 나왔지만 이 스킬의 실행 파일은 사람이 읽어 확인해야 한다
scan: CAUTION (30점)
checked: 2026-12-13
trial:
  needs: [git]
  setup:
    - git clone https://github.com/Dodaios/ste80-humanizer.git
  check: git -C ste80-humanizer rev-parse --short HEAD
  prompt: |
    아래 글을 STE80 Humanizer 스킬로 고쳐 줘. 의미는 바꾸지 말고, 한 문장에 한 가지 내용만 담고, 능동태로 써 줘. 고친 부분은 스킬의 번호로 알려 줘.

    "이번 점검에서는 컨베이어 모터의 온도가 상승하는 현상이 확인되었으며, 이는 베어링 윤활이 충분하지 않았기 때문인 것으로 추정되고, 따라서 조속한 조치가 필요할 것으로 사료됩니다."
  verified: 2026-12-12
  verified_on: Windows 11, Git 2.56, Python 3.13
  verified_result: dc94757
---

## 무엇인가

Dodaios 팀이 2026-11-09에 공개한 에이전트 스킬이다. 두 번에 걸쳐 글을 고친다. 먼저 "좋은 질문입니다!" 같은 AI 말버릇 26가지를 지운다. 그다음 항공기 정비 매뉴얼에 쓰는 통제 영어(ASD-STE100)를 80% 정도 따라 문장을 짧게, 한 문장에 한 가지 내용만, 능동태로 다시 쓴다. 라이선스는 MIT다. 영어 글이 기본이고 한국어 글에서 어디까지 통하는지는 확인 필요.

## 업무 적용 분야

설비 직군의 정비 절차서와 알람 대응 문서, 스태프와 마케팅의 보고서와 안내문처럼 읽는 사람이 한 번에 이해해야 하는 글을 다듬는 데 댈 수 있다.

## 써 보려면

코딩은 필요 없다. 코딩 에이전트에 스킬을 등록한 뒤 글을 붙여 넣고 고치게 하면 된다. 저장소를 받아(`git clone`) 에이전트에 등록한다. 공식 문서에는 `npx skills add Dodaios/ste80-humanizer`도 있고, Claude Code에서는 `/plugin marketplace add Dodaios/ste80-humanizer`와 `/plugin install ste80-humanizer@ste80-humanizer`로 플러그인으로 바로 설치할 수 있다(저장소가 마켓플레이스를 겸한다). Claude.ai나 Claude Desktop에서는 저장소를 ZIP으로 받아 설정의 스킬에 올린다.

## 판정과 근거

- 지금 쓸 수 있는 물건인가: 예. 공개 저장소를 받아 바로 스킬로 쓴다. (GitHub 저장소, 2026-11-09 생성)
- 업무에 쓸 곳이 있는가: 예. 정비 절차서, 보고서 같은 문서 다듬기에 댄다. (CONTEXT.md)
- 사내 자료를 밖으로 보내지 않고 쓸 수 있는가: 예. 스킬은 마크다운 지침이라 자체 전송이 없다. 다만 고칠 글은 쓰는 에이전트의 모델로 가므로 승인된 모델에서만 쓰거나 공개 글로 쓴다. (저장소 SKILL.md)
- 출처와 이용 조건이 확인되는가: 예. 저장소가 공개돼 있고 MIT다. (저장소 LICENSE)
- 알려진 결격 사유가 없는가: 모름. 최근 갱신(2026-11-24)과 보관 처리 없음은 확인했다. SkillSpector 검사(2026-12-13)는 CAUTION, 30점이고 파일의 97.8%를 본 완전한 검사이며 코드와 문서의 높음 이상 발견은 없다. 의존성 취약점 조회 대상도 없다. 검사 결과는 사람이 읽을 자료이고 자동으로 결격 처리하지 않는다. 저장소에 파이썬 스크립트(`scripts/ste_check.py`)가 있어 사람이 읽고 판단한다.
- 사내에서 써 보고 효과를 확인했는가: 모름. 아직 써 보지 않았다.

## 주의

글을 규칙에 맞춰 고치므로 수치와 주의 문구가 바뀌지 않았는지 사람이 대조해야 한다. 한국어 품질은 확인 필요. 스킬 안의 스크립트는 실행해 보지 않았다. 코드 검사에서 텔레메트리와 모델 SDK는 탐지되지 않았다.

## 출처

- [ste80-humanizer](https://github.com/Dodaios/ste80-humanizer) (2026-12-12)
