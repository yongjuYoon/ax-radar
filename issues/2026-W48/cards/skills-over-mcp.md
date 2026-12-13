---
title: Skills over MCP
url: https://claude.com/changelog/mcp-servers-now-deliver-skills
one_liner: MCP 서버가 도구와 함께 사용 요령(스킬)까지 실어 보내는 Claude Code 베타 기능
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

## 무엇인가

2026-11-24에 베타로 나온 기능이다. MCP 서버가 도구 목록뿐 아니라 "이 도구는 이렇게 써라"는 스킬도 함께 내려준다. 사용자가 스킬 파일을 따로 설치하지 않아도 서버를 연결하면 요령이 따라온다. MCP 프로젝트 블로그도 같은 날 이 기능을 베타 확장으로 소개했다.

## 업무 적용 분야

SW 직군이 사내 MCP 서버(설비 데이터 조회, 문서 검색)를 만들 때 사용 요령을 서버에 같이 담아 배포할 수 있다. 서버를 고치면 모든 사용자에게 요령이 함께 갱신된다.

## 써 보려면

설치 없이 쓸 수 있는 쪽은 서버를 쓰는 사람이다. Claude Code v2.1.331 이상에서 Pro, Max, Ultra는 기본으로 켜져 있다. Team과 Enterprise는 소유자가 관리자 설정에서 두 스위치(Skills over MCP, 기존 Skills)를 켜야 한다. changelog는 Desktop 앱의 커넥터 스킬 미지원과 Enterprise의 웹 미제공도 적는다. 서버를 만드는 방법은 Claude changelog와 MCP 문서를 확인한다. 이 조사에서는 서버 제작 문서를 열어 보지 않았다.

## 판정과 근거

- 지금 쓸 수 있는 물건인가: 예. 베타로 공개되어 있다. (https://claude.com/changelog/mcp-servers-now-deliver-skills)
- 업무에 쓸 곳이 있는가: 예. 사내 MCP 서버의 사용 요령 배포에 댈 수 있다. (CONTEXT.md)
- 사내 자료를 밖으로 보내지 않고 쓸 수 있는가: 모름. 자료가 어디로 가는지는 연결하는 서버와 모델 제공자에 달려 있다.
- 출처와 이용 조건이 확인되는가: 예. 만든 곳은 Anthropic이고 changelog와 문서가 있다. 상세 조건은 확인 필요. (같은 changelog, https://blog.modelcontextprotocol.io/posts/mcp-turns-two/)
- 알려진 결격 사유가 없는가: 모름. 서버가 스킬을 바꿀 수 있고 스킬이 코드를 돌리라고 지시할 수 있다는 경고가 있어 서버별 검사가 필요하다.
- 사내에서 써 보고 효과를 확인했는가: 모름. 아직 써 보지 않았다.

## 주의

자동 모드와 우회 모드에서는 스킬이 묻지 않고 불리며 바뀐 뒤에도 그렇다. 그 밖의 모드는 처음과 새 버전마다 승인을 묻는다. 믿는 서버만 연결한다. 베타 동안 HIPAA나 데이터 보관 제로 같은 조직은 쓸 수 없고, 클라우드 플랫폼 경유 Claude Code와 SDK에서도 안 되며, Opus 4.7과 Sonnet 4.6 이하 모델에서도 안 된다.

## 출처

- [Claude changelog](https://claude.com/changelog/mcp-servers-now-deliver-skills) (2026-12-12)
- [MCP 블로그: Two Years of MCP Builders](https://blog.modelcontextprotocol.io/posts/mcp-turns-two/) (2026-12-12)
