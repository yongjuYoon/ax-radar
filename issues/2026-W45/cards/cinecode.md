---
title: cinecode
url: https://github.com/sarpstar/cinecode
one_liner: 한 문장 아이디어를 코딩 에이전트가 코드로 영상(MP4)으로 만들어 주는 스킬
tags: [마케팅, 공통]
install: 필요
time: 20분
criteria:
  usable: 예
  fit: 예
  data: 예
  source: 예
  clean: 모름
  proof: 모름
reason: 마케팅 영상 초안에 쓸 수 있고 로컬에서 돌지만 스킬 보안 검사에서 높은 점수의 발견이 나와 사람이 가려 읽어야 한다
scan: 미검사
checked: 2026-12-13
trial:
  needs: [git, Claude Code 등 코딩 에이전트, Node.js 22 이상, Python 3.9 이상, ffmpeg, Chrome 또는 Chromium]
  setup:
    - git clone https://github.com/sarpstar/cinecode.git
  check: git -C cinecode log -1 --format=%h
  prompt: |
    새 제품 소개용 30초 설명 영상을 만들고 싶어. 제조 라인에서 불량을 AI가 먼저 알려 준다는 내용의 가로형 영상이야. 사내 자료는 쓰지 말고 일반적인 그림으로 처음 두 장면만 먼저 보여 줘.
  verified: 2026-12-12
  verified_on: Windows 11, Python 3.13
  verified_result: 610a850
---

## 무엇인가

코딩 에이전트에 설치하는 스킬이다(저장소를 에이전트의 스킬 폴더, 예를 들어 Claude Code의 `~/.claude/skills/cinecode`에 복제하면 바로 스킬로 쓴다). 아이디어를 말하면 에이전트가 대본을 쓰고, 장면을 코드로 그려 렌더링하고, 소리를 입혀 MP4를 낸다. 처음 두 장면을 먼저 보여 주고 승인받은 뒤 이어 만든다. 3D, 2D 애니메이션, 모션 그래픽 같은 화풍을 고른다. MIT 라이선스다.

## 업무 적용 분야

마케팅 직군이 제품 소개나 설명 영상의 초안을 뽑는 데 쓸 수 있다. 스태프 직군의 교육용 짧은 안내 영상에도 댈 수 있다. 완성품보다 시안용이다.

## 써 보려면

코딩은 필요 없지만 파일을 실행할 수 있는 코딩 에이전트(Claude Code 등)가 필요하다. README는 에이전트에 "이 저장소의 cinecode 스킬을 설치해 줘"라고 말하는 방법을 권한다. git이 필요하고, 렌더링에는 Node.js 22 이상, Python 3.9 이상, ffmpeg, 크롬이 쓰인다. 이 PC에는 ffmpeg가 없어 영상까지는 확인하지 못했다. 외부 음성 서비스(Gemini, ElevenLabs)와 Pixabay 같은 자료 서비스는 선택이고, 쓰면 대본이나 검색어가 그 서비스로 나갈 수 있다.

## 판정과 근거

- 지금 쓸 수 있는 물건인가: 예. 저장소를 받아 스킬로 설치해 쓴다. (이 PC에서 clone 확인, README)
- 업무에 쓸 곳이 있는가: 예. 마케팅의 영상 시안에 댈 수 있다. (CONTEXT.md)
- 사내 자료를 밖으로 보내지 않고 쓸 수 있는가: 예. 영상 제작은 내 PC에서 돈다. 외부 음성은 선택이며 켜지 않으면 쓰지 않는다. 다만 참고 자료, 글꼴, 음악을 내려받고 3D 장면의 three.js를 CDN에서 불러오므로 접속이 막힌 곳에서는 확인이 필요하다. 코드 검사에서 Rollbar 텔레메트리와 Gemini 모델 주소가 탐지됐고 README는 텔레메트리를 언급하지 않으므로 끄는 방법은 확인 필요다. (README, 저장소 코드 검사)
- 출처와 이용 조건이 확인되는가: 예. 개인 개발자가 만들었고 MIT다. (저장소 LICENSE)
- 알려진 결격 사유가 없는가: 모름. SkillSpector 검사(2026-12-13)는 DO_NOT_INSTALL, 100점으로 치명 1건과 높음 16건을 냈지만 파일의 17%만 본 불완전한 검사다. 발견은 사람이 가려 읽을 자료이고 자동으로 결격 처리하지 않는다. 가장 높은 것은 `scripts/guard.py`에서 입력 경로가 `subprocess.run`으로 가는 흐름이다.
- 사내에서 써 보고 효과를 확인했는가: 모름. 아직 써 보지 않았다.

## 주의

영상 품질은 확인하지 못했다. 마지막 커밋은 2026-12-08이다. 보안 검사 결과를 사람이 읽기 전에는 사내 PC에 설치하지 않는다. 스킬은 에이전트의 `.claude/skills`에 설치되며 에이전트가 명령을 실행하므로 설치 전에 검사한다. 첫 커밋은 2026-11-03(KST)이다.

## 출처

- [cinecode 저장소](https://github.com/sarpstar/cinecode) (2026-12-12). 첫 커밋 2026-11-03 KST.
