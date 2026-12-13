---
title: Firecrawl Local
url: https://www.firecrawl.dev/changelog/firecrawl-local
one_liner: 웹페이지를 내 PC에서 마크다운으로 긁어 모으는 단일 실행 파일이자 MCP 서버
tags: [SW, 마케팅, 공통]
install: 필요
time: 20분
criteria:
  usable: 예
  fit: 예
  data: 예
  source: 예
  clean: 모름
  proof: 모름
reason: 공개 웹 자료 수집에 쓸 만하고 내 PC에서 돌릴 수 있지만 MCP 서버라서 보안 검사를 아직 하지 못했다
scan: 미검사
checked: 2026-12-13
---

## 무엇인가

Firecrawl이 2026-11-18에 낸 로컬판이다. 웹사이트를 긁고(scrape), 따라가며 모으고(crawl), 구조를 훑는(map) 일을 데이터베이스나 컨테이너 없이 실행 파일 하나로 내 PC에서 한다. 결과는 마크다운이고, 코딩 에이전트에 MCP 서버로 붙일 수 있다. 속도와 메모리 수치(자체 호스팅판 대비 37배 빠르고 메모리 230배 적음)는 Firecrawl이 직접 낸 주장이며 재지 않았다.

## 업무 적용 분야

마케팅의 경쟁사와 시장 조사 자료 수집, 구매의 공급사 공개 자료 수집, SW의 공개 문서를 에이전트가 읽기 좋은 형태로 바꾸는 일에 쓸 수 있다.

## 써 보려면

설치 없이 쓸 수는 없다. Rust와 C 컴파일러가 있으면 `cargo install firecrawl-local`로 설치하고(공식 README의 명령이며 이 조사에서 미리 설치해 보지는 않았다), `firecrawl-local init`을 실행하면 Claude Code, Codex, Cursor 등을 찾아 MCP 서버로 등록한다(설정 파일은 먼저 백업한다). MCP에는 Node.js 22 이상이 필요하다. 개발 경험이 없는 사람에게는 맞지 않는다.

## 판정과 근거

- 지금 쓸 수 있는 물건인가: 예. crates.io 설치 명령이 공식 README에 있다. (Firecrawl GitHub README)
- 업무에 쓸 곳이 있는가: 예. 마케팅 시장 조사와 구매 자료 수집에 댈 수 있다. (CONTEXT.md)
- 사내 자료를 밖으로 보내지 않고 쓸 수 있는가: 예. 긁기, 크롤링, 지도 만들기는 내 PC에서 돈다. 단 로컬에서 실패한 한 페이지 긁기는 기본값으로 Firecrawl 클라우드가 대신 가져오며, `FIRECRAWL_CLOUD=off`로 막는다. (README)
- 출처와 이용 조건이 확인되는가: 예. Firecrawl이 만들었고 저장소는 주로 AGPL-3.0이다(SDK 일부는 MIT). 사내에서 쓰는 데는 막힘이 없어 보이나 서비스로 내보낼 때는 확인 필요. (README)
- 알려진 결격 사유가 없는가: 모름. MCP 서버라서 보안 검사 결과가 필요한데 아직 하지 않았다.
- 사내에서 써 보고 효과를 확인했는가: 모름. 아직 써 보지 않았다.

## 주의

긁는 대상 사이트의 이용 약관과 robots 규칙은 따로 확인해야 한다. 크롤링 결과에 숨은 지시문이 섞여 에이전트를 속일 수 있으므로 신뢰하지 않는 사이트는 조심한다. 릴리스 태그가 README에 보이지 않아 버전과 갱신 이력은 확인 필요. 공식 changelog는 설치 명령을 적지 않고 저장소 README에 있다. 이 카드는 저장소 검사 대상이 아니라 코드 보안 검사와 의존성 조회를 하지 않았다.

## 출처

- [Introducing Firecrawl Local](https://www.firecrawl.dev/changelog/firecrawl-local) (2026-12-12)
- [firecrawl/firecrawl README](https://github.com/firecrawl/firecrawl) (2026-12-12)
