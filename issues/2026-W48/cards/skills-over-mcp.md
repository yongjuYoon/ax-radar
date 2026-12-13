---
title: Skills over MCP
url: https://claude.com/changelog/mcp-servers-now-deliver-skills
one_liner: MCP 서버를 연결하면 도구와 함께 사용 요령(스킬)까지 받게 해 주는 Claude Code 베타 기능
tags: [SW, 설비, 공통]
install: 불필요
time: 20분
criteria:
  usable: 예
  fit: 예
  data: 모름
  source: 예
  clean: 모름
  proof: 모름
reason: MCP 서버를 쓰는 팀에 쓸모가 있으나 서버가 스킬을 언제든 바꿀 수 있어 서버별 확인이 남았다
scan: 미검사
checked: 2026-12-13
---

## 이런 일을 해 준다

- MCP(에이전트에 기능을 붙이는 연결 방식) 서버가 도구 목록과 함께 "이 도구는 이렇게 써라"는 스킬(사용 요령 문서)을 내려준다.
  예: 설비 데이터 조회 서버를 연결하면 → 스킬 파일을 따로 설치하지 않아도 쓰는 요령이 에이전트에 따라온다.
- 서버를 만드는 쪽은 사용 요령을 서버에 같이 담아 배포한다.
  예: 서버를 고치면 → 모든 사용자의 요령이 함께 갱신된다.
- 설정에 따라 스킬을 처음 쓸 때와 새 버전마다 사용자에게 승인을 묻는다.
  예: 서버가 요령을 바꾸면 → 새 버전을 쓰기 전에 승인을 묻는다(자동 모드와 우회 모드 제외).

## 이런 분께

- **SW:** 사내 MCP 서버(설비 데이터 조회, 문서 검색)를 만들 때 사용 요령을 서버에 같이 담아 배포한다.
- **설비:** SW 팀이 만든 설비 데이터 조회 서버를 연결할 때 사용 요령이 같이 와서 따로 익힐 것이 줄어든다.
- **공통:** 문서 검색 서버를 연결해 쓰는 사람도 같은 방식으로 요령을 받는다.

## 써 보면 이렇게

입력: Claude Code에서 스킬을 내려주는 MCP 서버를 연결한다.
결과: 서버의 도구와 함께 그 서버의 사용 요령(스킬)이 에이전트에 들어오고, 설정에 따라 승인을 묻는다. 이 카드는 직접 돌려 보지 않았다.

## 쓰기 전에 알아 둘 것

- 서버가 스킬을 언제든 바꿀 수 있고, 스킬이 코드를 돌리라고 지시할 수 있다. 믿는 서버만 연결한다.
- 자동 모드와 우회 모드에서는 스킬이 묻지 않고 불리며 바뀐 뒤에도 그렇다. 그 밖의 모드는 처음과 새 버전마다 승인을 묻는다.
- 베타 동안 HIPAA나 데이터 보관 제로 같은 조직은 쓸 수 없다.
- 클라우드 플랫폼 경유 Claude Code와 SDK에서도 안 되고, Opus 4.7과 Sonnet 4.6 이하 모델에서도 안 된다.
- changelog는 Desktop 앱의 커넥터 스킬 미지원과 Enterprise의 웹 미제공도 적는다.
- 자료가 어디로 가는지는 연결하는 서버와 모델 제공자에 달려 있다.

## 시작하는 법

설치 없이 된다. 약 20분. Claude Code v2.1.331 이상에서 Pro, Max, Ultra는 기본으로 켜져 있고, Team과 Enterprise는 소유자가 관리자 설정에서 스위치 두 개(Skills over MCP, 기존 Skills)를 켜야 한다.

1. Claude Code가 v2.1.331 이상인지 확인한다.
2. Team이나 Enterprise면 소유자에게 두 스위치를 켜 달라고 요청한다.
3. 믿는 MCP 서버를 연결한다.

서버를 만드는 방법은 Claude changelog와 MCP 문서를 확인한다. 이 조사에서는 서버 제작 문서를 열어 보지 않았다.

## 자주 묻는 질문

- **스킬 파일을 따로 설치해야 하나?** 아니다. 서버를 연결하면 요령이 함께 온다.
- **사내 자료가 밖으로 나가나?** 연결하는 서버와 모델 제공자에 달려 있다. 승인된 서버와 제공자만 쓴다.

## 판정과 근거

- 지금 쓸 수 있는 물건인가: 예. 베타로 공개되어 있다. (https://claude.com/changelog/mcp-servers-now-deliver-skills)
- 업무에 쓸 곳이 있는가: 예. 사내 MCP 서버의 사용 요령 배포에 댈 수 있다. (CONTEXT.md)
- 사내 자료를 밖으로 보내지 않고 쓸 수 있는가: 모름. 자료가 어디로 가는지는 연결하는 서버와 모델 제공자에 달려 있다.
- 출처와 이용 조건이 확인되는가: 예. 만든 곳은 Anthropic이고 changelog와 문서가 있다. 상세 조건은 확인 필요. (같은 changelog, https://blog.modelcontextprotocol.io/posts/mcp-turns-two/)
- 알려진 결격 사유가 없는가: 모름. 서버가 스킬을 바꿀 수 있고 스킬이 코드를 돌리라고 지시할 수 있다는 경고가 있어 서버별 검사가 필요하다.
- 사내에서 써 보고 효과를 확인했는가: 모름. 아직 써 보지 않았다.

## 출처

- [Claude changelog](https://claude.com/changelog/mcp-servers-now-deliver-skills) (2026-12-12)
- [MCP 블로그: Two Years of MCP Builders](https://blog.modelcontextprotocol.io/posts/mcp-turns-two/) (2026-12-12)
