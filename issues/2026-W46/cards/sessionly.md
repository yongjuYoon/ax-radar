---
title: Sessionly
url: https://github.com/KIvanow/sessionly
one_liner: 코딩 에이전트 세션의 작업, 비용, 결과를 내 PC에 기록하는 장부
tags: [SW, 공통]
install: 필요
time: 20분
criteria:
  usable: 예
  fit: 예
  data: 예
  source: 예
  clean: 모름
  proof: 모름
reason: 에이전트 사용 비용을 보는 데 쓸 수 있지만 보안 검사 결과가 없고 에이전트 설정에 훅을 더하며 코드에서 사용 통계 전송이 탐지됐다
scan: 미검사
checked: 2026-12-13
trial:
  needs: [Rust 1.89 이상]
  setup:
    - cargo install sessionly
  check: sessionly status
  prompt: |
    sessionly가 설치됐는지 `sessionly status`로 확인하고, `sessionly summary`로 지난 일주일 동안 내 세션이 모델별로 얼마나 비용을 썼는지 표로 정리해 줘. 아직 훅을 설치하지 않았으면 먼저 알려 주고, 내 승인 없이 `sessionly install`은 실행하지 마.
---

## 무엇인가

KIvanow가 2026-11-15(KST)에 v0.2.0 릴리스를 낸 오픈소스 CLI다. Claude Code, Codex, Cursor 같은 에이전트의 세션을 내 PC의 SQLite 장부에 모은다. 어떤 도구를 불렀고 어떤 파일이 바뀌었고 비용이 얼마인지 보여 주며, 에이전트가 쓴 줄이 나중에도 남아 있는지(생존율)를 센다. 라이선스는 Apache-2.0이다.

## 업무 적용 분야

SW 직군이 에이전트에 쓰는 토큰 비용을 사람과 저장소별로 파악하는 데 댈 수 있다. 비용 관리가 관심사인 조직이 어느 작업에 비용이 드는지 보는 첫 자료가 된다.

## 써 보려면

설치 없이 쓸 수는 없다. 공식 문서는 릴리스의 바이너리(Linux, macOS) 또는 `cargo install sessionly`를 안내한다. 설치 뒤 `sessionly install`이 각 에이전트에 기록용 훅을 더하고, `sessionly list`와 `sessionly summary`로 본다. GitHub 릴리스 파일에는 Linux와 macOS용만 있고 Windows용은 없다. Windows에서는 `cargo install`로 설치되는지 확인 필요.

## 판정과 근거

- 지금 쓸 수 있는 물건인가: 예. crates.io와 GitHub 릴리스로 받는다. (GitHub 릴리스 v0.2.0, 2026-11-15 KST)
- 업무에 쓸 곳이 있는가: 예. 에이전트 비용과 사용 현황 파악. (CONTEXT.md의 비용 관리)
- 사내 자료를 밖으로 보내지 않고 쓸 수 있는가: 예. 수집과 분석은 내 PC에서 하고 업로드는 서버를 연결할 때만이다. 다만 코드 검사에서 PostHog 텔레메트리와 anthropic SDK가 탐지됐고 `DO_NOT_TRACK`으로 끄는 코드가 있다. README는 이를 설명하지 않으므로 무엇이 전송되는지는 확인 필요다. (저장소 README, 저장소 코드 검사)
- 출처와 이용 조건이 확인되는가: 예. Apache-2.0이다. (저장소 LICENSE)
- 알려진 결격 사유가 없는가: 모름. 마지막 커밋은 2026-12-06으로 갱신은 활발하다. OSV 조회(2026-12-13)에서 의존성 취약점 26건(높음 1, 치명 0, 점수 없음 5)이 나왔다. 이는 사람이 가려 읽을 자료이고 자동으로 결격 처리하지 않는다. 도구 자체의 코드 보안 검사는 하지 않았고 에이전트 설정에 훅을 더하는 도구다.
- 사내에서 써 보고 효과를 확인했는가: 모름. 아직 써 보지 않았다.

## 주의

장부에 프롬프트와 명령이 저장되므로 PC 안의 `~/.sessionly`도 사내 자료로 다룬다. 서버 연결은 켜지 않는다. 현재 최신 릴리스는 0.12.0(12-06)이며 이 카드는 v0.2.0 기준으로 쓴 것이라 기능이 많이 바뀌었을 수 있다. README는 훅이 기록만 하고 세션을 막거나 바꾸지 못한다고 밝힌다. 데모 수치(비용, 생존율)는 만든 쪽이 자기 저장소로 잰 것이라 벤치마크가 아니다. 만든 쪽 설명이며 확인 필요.

## 출처

- [Sessionly](https://github.com/KIvanow/sessionly) (2026-12-12)
