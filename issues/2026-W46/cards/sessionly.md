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
reason: 에이전트 사용 비용을 보는 데 쓸 수 있지만 보안 검사를 아직 돌리지 않았고 에이전트 설정에 훅을 더한다
scan: 미검사
checked: 2026-12-12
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

## 우리 일의 어디에

SW 직군이 에이전트에 쓰는 토큰 비용을 사람과 저장소별로 파악하는 데 댈 수 있다. 비용 관리가 관심사인 조직이 어느 작업에 비용이 드는지 보는 첫 자료가 된다.

## 써 보려면

설치 없이 쓸 수는 없다. 공식 문서는 릴리스의 바이너리(Linux, macOS) 또는 `cargo install sessionly`를 안내한다. 설치 뒤 `sessionly install`이 각 에이전트에 기록용 훅을 더하고, `sessionly list`와 `sessionly summary`로 본다. GitHub 릴리스 파일에는 Linux와 macOS용만 있고 Windows용은 없다. Windows에서는 `cargo install`로 설치되는지 확인 필요.

## 판정과 근거

- 지금 쓸 수 있는 물건인가: 예. crates.io와 GitHub 릴리스로 받는다. (GitHub 릴리스 v0.2.0, 2026-11-15 KST)
- 우리 업무에 쓸 곳이 있는가: 예. 에이전트 비용과 사용 현황 파악. (CONTEXT.md의 비용 관리)
- 사내 자료를 밖으로 보내지 않고 쓸 수 있는가: 예. 수집과 분석은 내 PC에서 하고 업로드는 서버를 연결할 때만이다. (저장소 README)
- 출처와 이용 조건이 확인되는가: 예. Apache-2.0이다. (저장소 LICENSE)
- 알려진 결격 사유가 없는가: 모름. 갱신은 활발하나 보안 검사를 돌리지 않았고 에이전트 설정에 훅을 더하는 도구다.
- 우리 조직에서 써 보고 효과를 확인했는가: 모름. 아직 써 보지 않았다.

## 주의

장부에 프롬프트와 명령이 저장되므로 PC 안의 `~/.sessionly`도 사내 자료로 다룬다. 서버 연결은 켜지 않는다. 데모 수치(비용, 생존율)는 만든 쪽이 자기 저장소로 잰 것이라 벤치마크가 아니다. 만든 쪽 설명이며 확인 필요.

## 출처

- [Sessionly](https://github.com/KIvanow/sessionly) (2026-12-12)
