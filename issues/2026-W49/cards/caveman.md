---
title: caveman
url: https://github.com/juliusbrussee/caveman
one_liner: 에이전트가 짧게 답하고 도구 출력을 줄여 토큰(AI 사용량 단위)을 아끼게 해 주는 스킬과 로컬 프록시
tags: [SW, 공통]
install: 필요
time: 10분
criteria:
  usable: 예
  fit: 예
  data: 예
  source: 예
  clean: 모름
  proof: 모름
reason: 스킬만 쓰면 내용이 밖으로 나가지 않는다. 전체 설치(CLI)는 사용 통계가 기본으로 켜져 있어 꺼야 한다. 절감 수치는 만든 쪽의 보고이고, 보안 검사는 DO_NOT_INSTALL(100점)이 나와 사람이 발견을 읽어야 한다.
scan: DO_NOT_INSTALL (100점)
checked: 2026-12-13
trial:
  needs: [git]
  setup:
    - git clone https://github.com/JuliusBrussee/caveman
  check: git -C caveman ls-files skills/caveman/SKILL.md
  prompt: |
    받은 caveman 저장소의 skills/caveman 폴더에 있는 스킬만 지금 쓰는 에이전트에 등록해 줘(프록시와 CLI는 설치하지 마). 등록한 뒤 /caveman으로 켜고, 이 저장소의 테스트 실패 로그를 읽고 원인을 세 줄로 설명해 줘. 같은 질문을 스킬 없이 했을 때와 답변 길이를 비교해 줘.
  verified: 2026-12-12
  verified_on: Windows 11, git (저장소를 받아 스킬 파일 존재만 확인. 에이전트 등록과 실행은 하지 않음)
  verified_result: skills/caveman/SKILL.md
---

## 이런 일을 해 준다

- 에이전트가 군더더기 없이 짧게 답하게 한다.
  예: 테스트 실패 로그를 읽히고 원인을 물으면 → 긴 설명 대신 세 줄짜리 짧은 답을 받는다.
- 5.0부터는 로그, diff(변경 비교), JSON 같은 도구 출력을 모델이 읽기 전에 줄이는 로컬 프록시(내 PC에서 중간에 거치는 중계 프로그램)가 있다.
  예: 긴 빌드 로그가 나오면 → 줄인 내용만 모델에 전달된다.
- `/caveman`으로 켜고 끈다.
  예: 에이전트에 `/caveman`을 입력하면 → 이후 답이 짧아진다.

## 이런 분께

- **SW:** 긴 로그와 테스트 출력을 다루는 에이전트 세션의 토큰을 줄인다.
- **공통:** 에이전트의 장황한 답을 줄여 읽는 시간을 아끼는 정도다. 한국어 답변에서 효과가 어떤지는 확인하지 못했다.

## 써 보면 이렇게

입력: 에이전트에서 `/caveman`을 켜고, 저장소의 테스트 실패 로그를 읽고 원인을 세 줄로 설명해 달라고 시킨다.
결과: 같은 질문을 스킬 없이 했을 때보다 답변이 짧아진다고 만든 쪽이 밝힌다. 이 카드는 저장소를 받아 스킬 파일이 있는 것까지만 확인했고 직접 비교하지 않았다.

## 쓰기 전에 알아 둘 것

- 보안 검사(SkillSpector)가 DO_NOT_INSTALL(100점)이다. 치명 1건은 caveman-compress 스크립트가 환경 변수의 값을 읽어 네트워크로 보내는 흐름이고, 사람이 발견을 읽고 판단해야 한다.
- 스킬만 쓰면 내용이 밖으로 나가지 않는다. 스킬과 기본 출력 훅은 Caveman 서비스를 부르지 않는다고 적는다.
- 전체 설치(CLI)는 명령 사용, 토큰 수, 설치 ID, OS, IP를 사용 통계로 기본으로 보낸다. `caveman telemetry off` 또는 `DO_NOT_TRACK=1`로 끈다.
- 사내 구역에서는 스킬만 쓴다. Auto(모델 자동 선택)는 로그인한 뒤에만 최근 요청을 보낸다.
- "42.9% 저렴", "397에서 76 토큰" 같은 수치는 만든 쪽이 자기 과제 32건과 한 건의 예로 잰 것이고 재지 않았다.
- `/caveman`은 "간결하게 답해"라고 시키는 것보다 중앙값으로 3%만 더 줄인다고 같은 README가 적는다(3.1.0 규칙 기준, 다시 재지 않았다고 한다).
- 코드에 anthropic, openai 등 모델 SDK와 api.anthropic.com 호출이 있고, `/caveman-compress`는 압축할 파일을 쓰는 모델 제공자에게 보낸다고 README가 적는다. 사내 자료에는 쓰지 않는다.
- 자동 점검은 파일이 많아 일부만 보았다.
- 프록시는 요청 내용을 줄여 보내므로 모델이 읽는 내용이 달라질 수 있다. 원본은 로컬에 저장된다고 한다.
- 새로 낸 Caveman Code 앱과 Caveman Cloud는 이 카드의 대상이 아니다.

## 시작하는 법

설치가 필요하다. 약 10분. 별도 계정은 필요 없고, 사내에서는 보안 검사 발견을 읽고 판단한 뒤에 쓴다.

1. 저장소를 받는다(아래 명령 1).
2. `skills/caveman` 폴더를 에이전트의 스킬 위치에 등록한다. 공식 명령은 아래 명령 2이고, Claude Code라면 마켓플레이스를 더한 뒤 플러그인을 설치해도 된다(아래 명령 3, 4).
3. 에이전트에서 `/caveman`을 입력해 켠다.

전체 설치(아래 명령 5)는 Node.js 22.13 이상이 필요하고 프록시까지 들이므로, 처음에는 스킬만 쓴다.

```
# 1. 저장소 받기
git clone https://github.com/JuliusBrussee/caveman
# 2. 스킬 설치(공식 명령)
npx skills add JuliusBrussee/caveman -g
# 3. Claude Code: 마켓플레이스 추가
claude plugin marketplace add JuliusBrussee/caveman
# 4. Claude Code: 플러그인 설치
claude plugin install caveman@caveman
# 5. 전체 설치(처음에는 쓰지 않는다)
npx @caveman-ai/cli@latest
```

## 자주 묻는 질문

- **회사 코드나 문서를 넣어도 되나?** 스킬만이면 내용이 Caveman 서비스로 가지 않는다. `/caveman-compress`는 파일을 모델 제공자로 보내므로 사내 자료에는 쓰지 않는다.
- **토큰이 정말 줄어드나?** 수치는 만든 쪽의 보고이고 이 카드는 재지 않았다.

## 판정과 근거

- 지금 쓸 수 있는 물건인가: 예. v5.1.0(2026-11-30 KST)이 나와 있다. https://github.com/JuliusBrussee/caveman/releases/tag/v5.1.0
- 업무에 쓸 곳이 있는가: 예. SW 직군의 로그와 테스트 출력 요약, 공통의 답변 줄이기에 댈 수 있다. (CONTEXT.md)
- 사내 자료를 밖으로 보내지 않고 쓸 수 있는가: 예. 스킬과 기본 출력 훅은 Caveman 서비스를 부르지 않는다고 적는다. 전체 설치의 CLI는 명령 사용, 토큰 수, 설치 ID, OS, IP를 기본으로 보내므로 끈다. Auto는 로그인한 뒤에만 최근 요청을 보낸다. https://github.com/JuliusBrussee/caveman/blob/main/SECURITY.md
- 출처와 이용 조건이 확인되는가: 예. 3.0.0 이후 저장소 전체가 Apache-2.0이다. 호스팅 서비스 Caveman Cloud는 별도 상용이다. https://github.com/JuliusBrussee/caveman/blob/main/LICENSING.md
- 알려진 결격 사유가 없는가: 모름. 최근 갱신(마지막 커밋 2026-12-08)되고 보안 권고는 0건이다. 스킬 보안 검사(SkillSpector 2.13.8, 정적)는 DO_NOT_INSTALL(100점)이고 치명 1건, 높음 6건이다. 치명 1건은 caveman-compress 스크립트가 환경 변수의 값을 읽어 네트워크로 보내는 흐름이고, 높음은 자격 증명 접근과 환경 변수 수집 계열이다. 발견은 사람이 읽고 가려야 하며 자동 결격은 적용하지 않는다. 그래서 검사 결과를 읽고 판단하기 전까지 모름으로 둔다. 의존성 조회(OSV)는 잠금 파일 4개에서 취약점 81건(치명 2건, 그중 실행 시 쓰이는 것 1건)을 찾았다.
- 사내에서 써 보고 효과를 확인했는가: 모름. 아직 써 보지 않았다.

## 출처

- [caveman 저장소와 README](https://github.com/juliusbrussee/caveman) (2026-12-12)
- [v5.1.0 릴리스](https://github.com/JuliusBrussee/caveman/releases/tag/v5.1.0) (2026-12-12)
- [SECURITY.md](https://github.com/JuliusBrussee/caveman/blob/main/SECURITY.md) (2026-12-12)
- [LICENSING.md](https://github.com/JuliusBrussee/caveman/blob/main/LICENSING.md) (2026-12-12)
