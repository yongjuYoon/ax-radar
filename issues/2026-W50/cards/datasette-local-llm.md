---
title: Datasette에서 로컬 LLM 돌리기 (Qwen)
url: https://simonwillison.net/2026/Dec/9/running-local-llms
one_liner: SQLite 데이터를 Datasette 안에서 로컬 모델에 묻고 분석 화면까지 만드는 방법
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
checked: 2026-12-12
trial:
  needs: [macOS 또는 Linux, Python 3와 pip, llama-server(macOS는 datasette-llama-server-mac, 그 밖에는 llama.cpp)]
  setup:
    - pip install datasette
    - datasette install datasette-llama-server datasette-agent datasette-apps
  check: datasette --version
  prompt: |
    Datasette 안에서 로컬 모델로 데이터를 분석해 보고 싶어. 먼저 llama-server가 설치돼 있는지 확인하고 없으면 내게 알려 줘. 그다음 내가 지어낸 설비 점검 기록 CSV 50줄을 만들어 SQLite 파일로 바꾸고, datasette로 열어 줘(datasette 파일.db --root). /-/llama-server 페이지에서 작은 모델(Qwen 4B급 GGUF)을 받는 방법을 알려 주고, 받은 뒤 Datasette Agent에 "월별 점검 건수가 가장 많은 설비는?"을 물어보는 순서까지 안내해 줘. 끝나면 서버를 꺼 줘.
---

## 무엇인가

Datasette 제작자가 쓴 글이다. datasette-llama-server 플러그인이 llama.cpp의 llama-server를 띄워 Hugging Face의 GGUF 모델(글의 예는 Qwen)을 로컬에서 돌린다. 그 모델에 Datasette Agent로 SQLite 데이터를 묻고, Datasette Apps로 대시보드를 만든다. 글에 따르면 모델을 받은 뒤에는 오프라인으로 돈다.

## 우리 일의 어디에

설비 로그나 검사 결과를 SQLite나 CSV로 옮겨 질문하는 용도를 생각할 수 있다. 다만 글과 문서에 제조 데이터로 해 본 사례는 없다.

## 써 보려면

글의 시연은 macOS에서 `uvx`로 세 플러그인을 함께 실행한다. datasette-llama-server 저장소는 macOS와 Linux만 지원한다고 적는다. `pip install datasette`로 Datasette를 깔고(공식 설치 문서), 같은 환경에서 `datasette install datasette-llama-server datasette-agent datasette-apps`로 플러그인을 더한다(각 저장소 README의 설치 명령). llama-server는 플러그인에 들어 있지 않아 Apple Silicon Mac은 `datasette-llama-server-mac`, 그 밖에는 llama.cpp를 따로 설치한다.

## 판정과 근거

여섯 질문의 답이다. 판정은 이 답에서 규칙으로 나온다.

- 지금 쓸 수 있는 물건인가: 예. 글이 가리키는 datasette-llama-server 플러그인을 macOS·Linux에서 지금 쓸 수 있다. https://github.com/datasette/datasette-llama-server
- 우리 업무에 쓸 곳이 있는가: 예. 설비 로그나 검사 결과를 SQLite로 옮겨 질문하는 SW·데이터 분석 업무에 댈 수 있다. https://simonwillison.net/2026/Dec/9/running-local-llms
- 사내 자료를 밖으로 보내지 않고 쓸 수 있는가: 예. 글이 모델을 받은 뒤에는 완전히 오프라인으로 돈다고 하고 llama-server는 127.0.0.1에서만 받는다. https://simonwillison.net/2026/Dec/9/running-local-llms
- 출처와 이용 조건이 확인되는가: 모름. 세 플러그인(datasette-llama-server, datasette-agent, datasette-apps)은 Apache-2.0이나 글에 나온 Qwen 모델의 라이선스는 출처에서 확인하지 못했다. https://github.com/datasette/datasette-agent
- 알려진 결격 사유가 없는가: 모름. 플러그인인데 보안 검사를 아직 하지 않았다.
- 우리 조직에서 써 보고 효과를 확인했는가: 모름. 아직 써 보지 않았다.

## 주의

- 모델 검색과 내려받기는 Hugging Face를 거친다. Datasette Agent는 표 구조(CREATE 문)와 도구 실행 결과를 모델에 보내며, 설정에 따라 OpenAI나 Claude 같은 외부 모델도 고를 수 있다고 README가 적는다. 로컬 llama-server만 고르면 밖으로 나가지 않지만 그 설정은 직접 확인해야 한다.
- llama-server는 127.0.0.1에서만 받는다고 저장소가 적는다. `base_url`로 다른 서버를 가리키면 달라진다.
- 모델 라이선스, 권장 사양, 정확도는 확인 필요. 글에 나온 큰 모델은 58.8GB라고 한다.
- 플러그인 설치형이지만 보안 검사는 하지 않았다. 이 PC가 Windows라 미리 설치해 보지 못했다.

## 출처

- [Running local LLMs in Datasette](https://simonwillison.net/2026/Dec/9/running-local-llms) (2026-12-11)
- [datasette-llama-server](https://github.com/datasette/datasette-llama-server) (2026-12-11)
- [datasette-apps](https://github.com/datasette/datasette-apps) (2026-12-11)
- [Datasette Agent](https://agent.datasette.io/) (2026-12-11)
