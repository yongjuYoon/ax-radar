---
title: Datasette에서 로컬 LLM 돌리기 (Qwen)
url: https://simonwillison.net/2026/Dec/9/running-local-llms
one_liner: 내 PC 안에서 돌리는 AI 모델에게 표 데이터를 물어보고 분석 화면까지 만들게 해 주는 방법
tags: [SW, 설비, 공정]
install: 필요
criteria:
  usable: 예
  fit: 예
  data: 예
  source: 모름
  clean: 모름
  proof: 모름
reason: "모델을 받은 뒤에는 인터넷 없이 내 PC에서 돈다. Windows는 지원하지 않는다. 함께 쓰는 Agent와 모델의 라이선스, 플러그인의 보안 검사는 확인하지 못했다."
scan: 미검사
checked: 2026-12-13
trial:
  needs: [macOS 또는 Linux, Python 3와 pip, llama-server(macOS는 datasette-llama-server-mac, 그 밖에는 llama.cpp)]
  setup:
    - pip install datasette
    - datasette install datasette-llama-server datasette-agent datasette-apps
  check: datasette --version
  prompt: |
    Datasette 안에서 로컬 모델로 데이터를 분석해 보고 싶어. 먼저 llama-server가 설치돼 있는지 확인하고 없으면 내게 알려 줘. 그다음 내가 지어낸 설비 점검 기록 CSV 50줄을 만들어 SQLite 파일로 바꾸고, datasette로 열어 줘(datasette 파일.db --root). /-/llama-server 페이지에서 작은 모델(Qwen 4B급 GGUF)을 받는 방법을 알려 주고, 받은 뒤 Datasette Agent에 "월별 점검 건수가 가장 많은 설비는?"을 물어보는 순서까지 안내해 줘. 끝나면 서버를 꺼 줘.
---

## 이런 일을 해 준다

- 내 PC에서 AI 모델(로컬 모델)을 띄운다. 모델을 받은 뒤에는 인터넷 없이 돈다고 글이 적는다.
  예: 인터넷이 끊긴 PC에서도 → 모델이 답한다.
- SQLite(파일 하나로 된 표 데이터베이스)에 든 데이터를 모델에게 묻는다.
  예: "월별 점검 건수가 가장 많은 설비는?"이라고 물으면 → 답이 나온다.
- 분석 대시보드(결과를 한눈에 보는 화면)를 만든다.
  예: 점검 기록 표를 → 월별 건수 화면으로 바꾼다.

## 이런 분께

- **설비:** 설비 로그나 점검 기록을 SQLite나 CSV로 옮겨 질문하는 용도를 생각할 수 있다.
- **공정:** 검사 결과를 같은 방식으로 질문해 볼 수 있다.
- **SW:** 플러그인(기능 추가 부품)을 설치하고 데이터를 옮겨 준다.
- 글과 문서에 제조 데이터로 해 본 사례는 없다.

## 써 보면 이렇게

입력: 설비 점검 기록 표와 질문 "월별 점검 건수가 가장 많은 설비는?"
결과: Datasette Agent가 로컬 모델로 표를 조회해 답한다. 이 결과는 직접 확인하지 못했다.

## 쓰기 전에 알아 둘 것

- Windows는 지원하지 않는다. macOS와 Linux만 된다. 이 PC가 Windows라 미리 설치해 보지 못했다.
- 모델 검색과 내려받기는 Hugging Face를 거친다.
- Datasette Agent는 표 구조(CREATE 문)와 도구 실행 결과를 모델에 보낸다. 설정에 따라 OpenAI나 Claude 같은 외부 모델도 고를 수 있다고 README가 적는다.
- 로컬 llama-server만 고르면 밖으로 나가지 않는다. 그 설정은 직접 확인한다.
- llama-server는 127.0.0.1(내 PC 자신)에서만 받는다. `base_url`로 다른 서버를 가리키면 달라진다.
- 모델 라이선스, 권장 사양, 정확도는 확인 필요. 글에 나온 큰 모델은 58.8GB라고 한다.
- 플러그인 설치형이지만 보안 검사는 하지 않았다.

## 시작하는 법

설치가 필요하다. 걸리는 시간은 재지 않았다. 필요한 승인은 따로 적혀 있지 않다. macOS 또는 Linux가 필요하다.

1. Datasette를 깐다(아래 명령 1).
2. 같은 환경에서 플러그인을 설치한다(아래 명령 2).
3. llama-server를 따로 설치한다. Apple Silicon Mac은 `datasette-llama-server-mac`, 그 밖에는 llama.cpp다. 그 뒤 모델을 받는다.

```
# 1. Datasette 설치
pip install datasette
# 2. 플러그인 설치(같은 환경에서)
datasette install datasette-llama-server datasette-agent datasette-apps
```

## 자주 묻는 질문

- **설비 데이터를 넣어도 되나?** 로컬 모델만 고르면 밖으로 나가지 않는다고 글이 적는다. 외부 모델이 선택돼 있지 않은지 먼저 확인한다.

## 판정과 근거

여섯 질문의 답이다. 판정은 이 답에서 규칙으로 나온다.

- 지금 쓸 수 있는 물건인가: 예. 글이 가리키는 datasette-llama-server 플러그인을 macOS·Linux에서 지금 쓸 수 있다. https://github.com/datasette/datasette-llama-server
- 업무에 쓸 곳이 있는가: 예. 설비 로그나 검사 결과를 SQLite로 옮겨 질문하는 SW·데이터 분석 업무에 댈 수 있다. https://simonwillison.net/2026/Dec/9/running-local-llms
- 사내 자료를 밖으로 보내지 않고 쓸 수 있는가: 예. 글이 모델을 받은 뒤에는 완전히 오프라인으로 돈다고 하고 llama-server는 127.0.0.1에서만 받는다. https://simonwillison.net/2026/Dec/9/running-local-llms
- 출처와 이용 조건이 확인되는가: 모름. 세 플러그인(datasette-llama-server, datasette-agent, datasette-apps)은 Apache-2.0이나 글에 나온 Qwen 모델의 라이선스는 출처에서 확인하지 못했다. https://github.com/datasette/datasette-agent
- 알려진 결격 사유가 없는가: 모름. 플러그인인데 보안 검사를 아직 하지 않았다.
- 사내에서 써 보고 효과를 확인했는가: 모름. 아직 써 보지 않았다.

## 출처

- [Running local LLMs in Datasette](https://simonwillison.net/2026/Dec/9/running-local-llms) (2026-12-11)
- [datasette-llama-server](https://github.com/datasette/datasette-llama-server) (2026-12-11)
- [datasette-apps](https://github.com/datasette/datasette-apps) (2026-12-11)
- [Datasette Agent](https://agent.datasette.io/) (2026-12-11)
