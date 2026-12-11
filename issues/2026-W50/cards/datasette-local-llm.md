---
title: Datasette에서 로컬 LLM 돌리기 (Qwen)
url: https://simonwillison.net/2026/Dec/9/running-local-llms
one_liner: SQLite 데이터를 Datasette 안에서 로컬 모델에 묻고 분석 화면까지 만드는 방법
tags: [SW, 설비, 공정]
verdict: 연구
status: 잠정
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

잠정 판정은 연구다. 데이터가 밖으로 나가지 않는 구성이라는 점은 맞지만, 우리 데이터에서 답의 정확도가 어떤지는 알려진 바가 없다. 작은 모델로 비식별 샘플 한 건을 돌려 보고 정한다.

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
