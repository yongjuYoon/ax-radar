---
title: Strata
url: https://github.com/niko1221/strata
one_liner: 계정 없이 내 PC의 그래픽 카드로 큰 언어 모델을 돌리고 코딩 에이전트에 연결하는 로컬 추론 앱
tags: [SW, 공통]
install: 필요
time: 30분
criteria:
  usable: 예
  fit: 예
  data: 예
  source: 예
  clean: 예
  proof: 모름
reason: 계정 없이 내 PC에서 모델을 돌리는 MIT 앱이다. 만든 곳이 개인이고 외부 보안 감사는 없다. 성능 수치는 만든 쪽의 보고이고 설치는 내려받은 설치 파일을 실행하는 방식이다.
scan: 미검사
checked: 2026-12-12
---

## 무엇인가

Windows, Linux, macOS에서 설치 파일 하나로 깔아 로컬 모델(Qwen 계열 등)을 받아 돌리는 앱이다. 채팅 화면과 터미널 도구(`strata launch`)가 있고, OpenAI와 Anthropic 호환 API를 내주므로 Claude Code, Codex CLI 같은 도구를 연결할 수 있다(`strata connect`). NVIDIA, AMD, Intel Arc, Apple 하드웨어를 지원한다고 적는다. 라이선스는 MIT이다.

## 우리 일의 어디에

SW 직군이 사내 코드를 밖으로 보내지 않고 로컬 모델로 코딩 에이전트를 돌려 보는 일에 댈 수 있다. 공통 업무에서는 사내 문서 요약을 로컬 모델로 해 보는 정도다. 모델 크기는 그래픽 메모리에 좌우되며, 사내 PC가 그 사양을 갖췄는지는 확인 필요.

## 써 보려면

설치 없이는 쓸 수 없다. 릴리스 페이지에서 운영체제에 맞는 설치 파일(Windows는 setup.exe)을 받아 실행하고 모델을 고른다. 터미널용은 README가 `irm ... | iex` 한 줄을 안내하나 내려받은 스크립트를 바로 실행하는 방식이라 권하지 않는다. 릴리스에 SHA256SUMS와 서명 파일이 있으니 설치 파일을 받아 해시를 확인하고 쓴다. 이 방식이라 미리 해 보지 않았다.

## 판정과 근거

- 지금 쓸 수 있는 물건인가: 예. v0.2.29(2026-12-08 KST)가 설치 파일과 함께 나와 있다. https://github.com/Niko1221/Strata/releases/tag/v0.2.29
- 우리 업무에 쓸 곳이 있는가: 예. 사내 코드를 로컬 모델로 다루는 SW 직군의 에이전트 실험에 댈 수 있다. (CONTEXT.md)
- 사내 자료를 밖으로 보내지 않고 쓸 수 있는가: 예. 채팅, 파일, 모델이 내 PC에 있고 사용 통계와 계정이 없다고 SAFETY.md가 적는다. 모델 내려받기와 업데이트, 에이전트의 웹 검색, 터널을 켠 경우만 밖으로 나간다. https://github.com/Niko1221/Strata/blob/main/docs/SAFETY.md
- 출처와 이용 조건이 확인되는가: 예. 개인(Niko1221)이 만들었고 MIT 라이선스다. 모델별 라이선스는 문서의 크레딧에 따로 있어 쓸 모델마다 확인해야 한다. https://github.com/niko1221/strata
- 알려진 결격 사유가 없는가: 예. 2026-09에 시작해 2026-12-08까지 거의 매일 릴리스되고 보관 처리되지 않았으며 보안 권고는 0건이다. 앱이라 스킬 검사 대상이 아니다. 외부 보안 감사는 없다.
- 우리 조직에서 써 보고 효과를 확인했는가: 모름. 아직 써 보지 않았다.

## 주의

- 저장소가 2026-09-24에 만들어진 새 프로젝트이고 만든 곳이 개인 한 명이다. 안정성과 장기 유지는 확인 필요.
- "개인 PC에서 큰 모델" 같은 속도와 메모리 수치는 만든 쪽의 보고이고 우리가 재지 않았다.
- 서버를 다른 기기나 인터넷에 열면 사내 자료가 나갈 수 있다. 열지 않는다. 에이전트 모드의 웹 검색도 사내 구역에서는 끈다.
- Windows 설치 파일은 아직 코드 서명이 되어 있지 않다고 SAFETY.md가 적는다. 해시와 서명 파일로 확인한다.
- 도움을 청하는 후원 안내와 스폰서 로고가 README에 있으나 기능과 무관하다.

## 출처

- [Strata 저장소와 README](https://github.com/niko1221/strata) (2026-12-12)
- [v0.2.29 릴리스](https://github.com/Niko1221/Strata/releases/tag/v0.2.29) (2026-12-12)
- [SAFETY.md](https://github.com/Niko1221/Strata/blob/main/docs/SAFETY.md) (2026-12-12)
