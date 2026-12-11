---
name: radar-card
description: Use when a candidate from the weekly AX radar issue has been picked and needs a one-page Korean card, or an existing card needs revising.
---

# radar-card

## 개요

사람이 고른 후보 하나를 한 장짜리 카드로 쓴다. 카드의 판정은 잠정이다. 확정은 사람이 한다.

이 저장소는 두 구역에서 쓴다. 공개 구역은 공개 저장소를 개인 PC에서 쓰는 경우로 웹을 열 수 있다. 사내 구역은 조직 안에 복제해 쓰는 경우로 웹을 열 수 없고 외부 전송도 막혀 있다. 아래 순서는 구역에 따라 달라지는 단계를 따로 적었다.

## 순서

1. `CONTEXT.md`와 `issues/<주차>/README.md`의 후보 표에서 대상을 확인한다. 사람이 고르지 않은 후보는 쓰지 않는다.
2. 공개 구역에서는 1차 출처(공식 저장소, 공식 문서, 공식 블로그)를 읽는다. 기사나 2차 자료만으로 쓰지 않는다. 사내 구역에서는 웹을 열지 않고, 이슈 표와 `data/`에 이미 있는 내용만으로 쓴다. 확인하지 못한 것은 "확인 필요"로 적는다.
3. `skills/radar-card/card-template.md`를 `issues/<주차>/cards/<slug>.md`로 복사해 채운다. slug는 영문 소문자, 숫자, 하이픈만 쓴다.
4. 설치형이면 공개 구역에서만 검사한다. SkillSpector가 깔려 있으면 `skillspector scan <저장소 주소나 경로> --no-llm --format json`을 실행하고, `scan`에 권고와 점수를 `SAFE (12점)`처럼 적는다. 깔려 있지 않으면 `미검사`로 둔다. 이 검사는 의존성 이름을 OSV.dev에 조회한다. 사내 구역에서는 실행하지 않고 `미검사`로 둔다.
5. `ax-radar issue --week <주차>`로 목록을 다시 만든다.
6. 사람이 읽고 고친 뒤 `status: 확정`으로 바꾸고 `radar.yaml`에 올린다. 이 단계는 사람이 한다. 에이전트는 사람이 시킬 때만 `radar.yaml`을 고친다.

## 쓰는 규칙

- 본문은 한글 600자 안팎으로, 한 장을 넘기지 않는다.
- 원문을 옮기지 않고 풀어 쓴다.
- 수치에는 누가 쟀는지 적는다.
- 확인하지 못한 것은 "확인 필요"로 적는다.
- 도구를 설치하거나 실행하지 않는다. 검사만 한다.
- 사내 구역에서는 조직이 승인한 모델만 쓴다.
- 사내 정보를 카드에 쓰지 않는다. 이 저장소는 공개 자료만 다룬다.
- 카드에 그림(`![`)과 HTML 태그를 넣지 않는다. 넣으면 `ax-radar issue`가 그 파일 이름을 대며 오류를 낸다.
- "써 보려면"에는 설치나 코딩 없이 쓸 수 있는지를 먼저 적는다. 그다음 설치가 필요하면 방법을 적는다.
- 스태프와 마케팅 독자를 위한 카드는 업무 장면으로 쓴다. 어떤 문서, 어떤 표, 어떤 회의에 쓰는지를 적는다.
- 머리말의 `status`는 `잠정`으로 둔다.

## 모델

카드 문안은 상위 모델로 쓴다. 사내 구역에서는 조직이 승인한 모델 가운데 가장 성능이 좋은 것을 쓴다.

## 흔한 실수

- 공식 설명을 그대로 옮긴다.
- 자체 보고 수치를 사실처럼 쓴다.
- `status`를 `확정`으로 바꾼다.
- 파일 이름에 한글이나 공백을 쓴다.

## 완성 예시

`issues/2026-W50/cards/skillspector.md`의 예시다.

```markdown
---
title: SkillSpector
url: https://github.com/NVIDIA/SkillSpector
one_liner: 스킬과 MCP 서버를 설치하기 전에 검사하는 공개 스캐너
tags: [SW, 공통]
verdict: 시범
status: 잠정
scan: 미검사
checked: 2026-12-11
---

## 무엇인가

스킬과 MCP 서버를 검사하는 NVIDIA의 공개 스캐너다. 결과는 0~100 점수와 권고(SAFE, CAUTION, DO_NOT_INSTALL)로 나온다. 라이선스는 Apache-2.0이다.

## 우리 일의 어디에

외부 스킬을 들이기 전의 검사 단계에 쓸 수 있다. SW 직군과 공통 업무에 해당한다.

## 써 보려면

`skillspector scan <저장소 주소나 경로> --no-llm --format json`을 실행한다. `--no-llm`은 정적 분석만 돌린다. 설치 방법은 저장소 문서를 확인한다.

## 판정과 근거

잠정 판정은 시범이다. 외부 스킬 검사에 바로 쓸 수 있는지 한 건에 돌려 보고 정한다.

## 주의

의존성 취약점은 OSV.dev에 조회한다. 외부 전송이 막힌 환경에서 쓸 수 있는지는 확인 필요.

## 출처

- [SkillSpector](https://github.com/NVIDIA/SkillSpector) (2026-12-11)
```
