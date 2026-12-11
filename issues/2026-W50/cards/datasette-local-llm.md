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
checked: 2026-12-11
---

## 무엇인가

Datasette 제작자가 쓴 글이다. datasette-llama-server 플러그인이 llama.cpp의 llama-server를 띄워 Hugging Face의 GGUF 모델(글의 예는 Qwen)을 로컬에서 돌린다. 그 모델에 Datasette Agent로 SQLite 데이터를 묻고, Datasette Apps로 대시보드를 만든다. 글에 따르면 모델을 받은 뒤에는 오프라인으로 돈다.

## 우리 일의 어디에

설비 로그나 검사 결과를 SQLite나 CSV로 옮겨 질문하는 용도를 생각할 수 있다. 다만 글과 문서에 제조 데이터로 해 본 사례는 없다.

## 써 보려면

글의 시연은 macOS에서 `uvx`로 세 플러그인을 함께 실행한다. datasette-llama-server 저장소는 macOS와 Linux만 지원한다고 적는다. 설치 명령은 글과 저장소 문서를 따른다.

## 판정과 근거

여섯 질문의 답이다. 판정은 이 답에서 규칙으로 나온다.

- 지금 쓸 수 있는 물건인가: 예. 글이 가리키는 datasette-llama-server 플러그인을 macOS·Linux에서 지금 쓸 수 있다. https://github.com/datasette/datasette-llama-server
- 우리 업무에 쓸 곳이 있는가: 예. 설비 로그나 검사 결과를 SQLite로 옮겨 질문하는 SW·데이터 분석 업무에 댈 수 있다. https://simonwillison.net/2026/Dec/9/running-local-llms
- 사내 자료를 밖으로 보내지 않고 쓸 수 있는가: 예. 글이 모델을 받은 뒤에는 완전히 오프라인으로 돈다고 하고 llama-server는 127.0.0.1에서만 받는다. https://simonwillison.net/2026/Dec/9/running-local-llms
- 출처와 이용 조건이 확인되는가: 모름. 플러그인은 Apache-2.0이나 Datasette Agent와 Qwen 모델의 라이선스는 출처에서 확인하지 못했다. https://agent.datasette.io/
- 알려진 결격 사유가 없는가: 모름. 플러그인인데 보안 검사를 아직 하지 않았다.
- 우리 조직에서 써 보고 효과를 확인했는가: 모름. 아직 써 보지 않았다.

## 주의

- 모델 검색과 내려받기는 Hugging Face를 거친다. 질문 데이터가 어디로 가는지는 설정에 따라 달라지며, Datasette Agent 쪽 외부 전송은 확인 필요.
- llama-server는 127.0.0.1에서만 받는다고 저장소가 적는다. `base_url`로 다른 서버를 가리키면 달라진다.
- 모델 라이선스, 권장 사양, 정확도는 확인 필요. 글에 나온 큰 모델은 58.8GB라고 한다.
- Datasette Agent의 라이선스는 확인 필요. 두 플러그인은 Apache-2.0이다.
- 설치형이나 검사하지 않았다.

## 출처

- [Running local LLMs in Datasette](https://simonwillison.net/2026/Dec/9/running-local-llms) (2026-12-11)
- [datasette-llama-server](https://github.com/datasette/datasette-llama-server) (2026-12-11)
- [datasette-apps](https://github.com/datasette/datasette-apps) (2026-12-11)
- [Datasette Agent](https://agent.datasette.io/) (2026-12-11)
