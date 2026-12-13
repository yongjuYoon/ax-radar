---
title: Claude Security 플러그인
url: https://claude.com/changelog/claude-security-plugin-triages-findings
one_liner: Claude Code 안에서 코드 취약점을 스캔하고 기존 스캐너 결과를 걸러 주는 공식 플러그인(베타)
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

## 무엇인가

Anthropic이 2026-11-24에 베타로 낸 Claude Code 플러그인이다. 저장소 전체나 브랜치 변경분을 여러 에이전트가 훑어 취약점 보고서를 만든다. 다른 스캐너가 낸 SARIF 결과 파일을 넣으면 진짜 문제인 것만 고쳐야 할 순서대로 돌려주는 선별 기능도 있다. 패치는 만들어 주지만 적용은 사람이 한다.

## 업무 적용 분야

SW 직군이 제조 소프트웨어를 합치기 전에 하는 보안 점검에 쓸 수 있다. 설비 제어나 데이터 분석 코드의 공격 면을 훑어 보는 일에도 댈 수 있다.

## 써 보려면

설치 없이는 쓸 수 없다. Claude Code에서 `/plugin install claude-security@claude-plugins-official`을 입력하고, 저장소에서 `/claude-security`를 실행해 메뉴에서 스캔을 고른다. 유료 요금제나 API, 또는 Bedrock 같은 제3자 제공자가 필요하고 Python 3.9 이상과 git이 있어야 한다(공식 문서는 플러그인 0.13.1 이상을 안내하고 Windows, macOS, Linux에서 세션 안 스캔이 된다고 한다). 세션 밖 명령 `claude-security`는 Windows에서 `--no-sandbox`가 필요하고 macOS에서는 지원되지 않는다. 큰 저장소는 토큰을 많이 쓸 수 있어 한 영역씩 스캔한다.

## 판정과 근거

- 지금 쓸 수 있는 물건인가: 예. 공식 마켓에서 설치하는 베타 플러그인이다. (https://claude.com/changelog/claude-security-plugin-triages-findings)
- 업무에 쓸 곳이 있는가: 예. SW 직군의 코드 보안 점검에 댈 수 있다. (CONTEXT.md)
- 사내 자료를 밖으로 보내지 않고 쓸 수 있는가: 모름. 플러그인은 모델을 따로 부르지 않고 세션의 모델을 쓴다. 코드가 그 제공자로 가므로 조직이 승인한 제공자인지에 달렸다. (https://code.claude.com/docs/en/claude-security)
- 출처와 이용 조건이 확인되는가: 예. 만든 곳은 Anthropic이고 공식 마켓과 공식 문서가 있다. 라이선스 조항은 확인 필요. (같은 문서)
- 알려진 결격 사유가 없는가: 모름. 이 플러그인에 대한 보안 검사 결과가 이 저장소에 없다. 공식 문서가 플러그인이 모델을 따로 부르지 않는다고 밝히지만 이것이 검사를 대신하지는 않는다.
- 사내에서 써 보고 효과를 확인했는가: 모름. 아직 써 보지 않았다.

## 주의

비용이 크고 스캔은 매번 결과가 다를 수 있다. 공식 문서는 믿을 수 있는 출처의 결과 목록만 선별에 넣고, 신뢰하는 사람만 푸시하는 저장소에서만 PR 리뷰 작업을 쓰라고 한다. 공개 저장소에서는 결과가 살아 있는 취약점을 드러낼 수 있다. 데이터 보관 방식은 해당 changelog에 없어 확인 필요.

## 출처

- [Claude changelog](https://claude.com/changelog/claude-security-plugin-triages-findings) (2026-12-12)
- [Claude Code 문서: Scan your codebase for vulnerabilities](https://code.claude.com/docs/en/claude-security) (2026-12-12)
