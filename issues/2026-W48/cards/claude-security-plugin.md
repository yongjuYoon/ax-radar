---
title: Claude Security 플러그인
url: https://claude.com/changelog/claude-security-plugin-triages-findings
one_liner: 코드의 보안 구멍을 찾고 다른 점검 도구의 결과를 걸러 주게 하는 Claude Code 공식 플러그인(베타)
tags: [SW]
install: 필요
time: 15분
criteria:
  usable: 예
  fit: 예
  data: 모름
  source: 예
  clean: 모름
  proof: 모름
reason: 코드 보안 점검에 바로 댈 수 있으나 코드가 세션의 모델 제공자로 가는 경로와 플러그인 자체의 보안 검사를 확인하지 못했다
scan: 미검사
checked: 2026-12-13
trial:
  needs: [Claude Code, Python 3.9 이상, git]
  setup:
    - claude plugin marketplace add anthropics/claude-plugins-official
    - claude plugin install claude-security@claude-plugins-official
  check: claude plugin list
  prompt: |
    claude-security 플러그인으로 지금 폴더의 공개 샘플 코드를 낮은 강도(low)로 전체 스캔하고, CLAUDE-SECURITY-RESULTS.md의 발견 사항을 심각도 순으로 세 줄씩 요약해 줘. 패치는 만들지 말고 파일도 고치지 마.
---

## 이런 일을 해 준다

- 저장소 전체나 브랜치 변경분을 여러 에이전트가 훑어 취약점(보안 구멍) 보고서를 만든다.
  예: 합치기 전 브랜치를 주면 → 취약점 목록이 든 보고서 파일을 받는다.
- 다른 스캐너가 낸 SARIF(점검 도구 결과를 담는 표준 파일) 결과를 넣으면 진짜 문제인 것만 고쳐야 할 순서대로 돌려준다.
  예: 기존 스캐너의 결과 파일을 넣으면 → 걸러진 목록을 우선순위대로 받는다.
- 발견한 문제의 패치(수정안)를 만들어 준다. 적용은 사람이 한다.
  예: 발견 하나를 고르면 → 고치는 수정안을 받고, 반영할지는 직접 정한다.

## 이런 분께

- **SW:** 제조 소프트웨어를 합치기 전의 보안 점검, 설비 제어나 데이터 분석 코드의 공격 면(뚫릴 수 있는 곳) 훑어 보기에 쓴다.

SW 직군 밖에서 쓸 곳은 없다.

## 써 보면 이렇게

입력: 지금 폴더의 공개 샘플 코드를 낮은 강도(low)로 전체 스캔하고, 발견 사항을 심각도 순으로 세 줄씩 요약해 달라고 시킨다.
결과: CLAUDE-SECURITY-RESULTS.md에 발견 사항이 담기고, 요약이 심각도 순으로 나온다. 이 카드는 직접 돌려 보지 않았다.

## 쓰기 전에 알아 둘 것

- 비용이 크고 스캔은 매번 결과가 다를 수 있다. 큰 저장소는 토큰을 많이 쓸 수 있어 한 영역씩 스캔한다.
- 플러그인은 모델을 따로 부르지 않고 세션의 모델을 쓴다. 코드가 그 모델 제공자로 가므로 조직이 승인한 제공자인지가 관건이다.
- 유료 요금제나 API, 또는 Bedrock 같은 제3자 제공자가 필요하다.
- 공식 문서는 믿을 수 있는 출처의 결과 목록만 선별에 넣고, 신뢰하는 사람만 푸시하는 저장소에서만 PR 리뷰 작업을 쓰라고 한다.
- 공개 저장소에서는 결과가 살아 있는 취약점을 드러낼 수 있다.
- 세션 밖 명령 `claude-security`는 Windows에서 `--no-sandbox`가 필요하고 macOS에서는 지원되지 않는다.
- 데이터 보관 방식은 해당 changelog에 없어 확인 필요. 플러그인 자체의 보안 검사 결과도 아직 없다.

## 시작하는 법

설치가 필요하다. 약 15분. 유료 요금제 또는 API가 있어야 하고 Python 3.9 이상과 git이 필요하다. 공식 문서는 플러그인 0.13.1 이상을 안내한다.

1. 터미널에서 마켓플레이스를 더하고 플러그인을 설치한다(아래 명령 1, 2). Claude Code 안에서는 설치 명령을 바로 입력해도 된다(아래 명령 2-1).
2. 점검할 저장소에서 `/claude-security`를 실행한다.
3. 메뉴에서 스캔을 고른다. 처음에는 낮은 강도로 한 영역만 돌린다.

```
# 1. 마켓플레이스 추가(터미널)
claude plugin marketplace add anthropics/claude-plugins-official
# 2. 플러그인 설치(터미널)
claude plugin install claude-security@claude-plugins-official
# 2-1. 다른 방법(Claude Code 안에서)
/plugin install claude-security@claude-plugins-official
```

## 자주 묻는 질문

- **회사 코드를 넣어도 되나?** 코드가 세션의 모델 제공자로 간다. 조직이 승인한 제공자일 때만 쓴다.

## 판정과 근거

- 지금 쓸 수 있는 물건인가: 예. 공식 마켓에서 설치하는 베타 플러그인이다. (https://claude.com/changelog/claude-security-plugin-triages-findings)
- 업무에 쓸 곳이 있는가: 예. SW 직군의 코드 보안 점검에 댈 수 있다. (CONTEXT.md)
- 사내 자료를 밖으로 보내지 않고 쓸 수 있는가: 모름. 플러그인은 모델을 따로 부르지 않고 세션의 모델을 쓴다. 코드가 그 제공자로 가므로 조직이 승인한 제공자인지에 달렸다. (https://code.claude.com/docs/en/claude-security)
- 출처와 이용 조건이 확인되는가: 예. 만든 곳은 Anthropic이고 공식 마켓과 공식 문서가 있다. 라이선스 조항은 확인 필요. (같은 문서)
- 알려진 결격 사유가 없는가: 모름. 이 플러그인에 대한 보안 검사 결과가 이 저장소에 없다. 공식 문서가 플러그인이 모델을 따로 부르지 않는다고 밝히지만 이것이 검사를 대신하지는 않는다.
- 사내에서 써 보고 효과를 확인했는가: 모름. 아직 써 보지 않았다.

## 출처

- [Claude changelog](https://claude.com/changelog/claude-security-plugin-triages-findings) (2026-12-12)
- [Claude Code 문서: Scan your codebase for vulnerabilities](https://code.claude.com/docs/en/claude-security) (2026-12-12)
