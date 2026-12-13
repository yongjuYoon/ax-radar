---
title: MCP 공식 참조 서버 v2.7.0 (git, fetch, time)
url: https://github.com/modelcontextprotocol/servers
one_liner: MCP 프로젝트가 만든 참조 서버 묶음의 보안 수정 릴리스. git 서버는 에이전트가 저장소 상태와 이력을 읽게 한다
tags: [SW, 공통]
install: 필요
time: 10분
criteria:
  usable: 예
  fit: 예
  data: 예
  source: 예
  clean: 모름
  proof: 모름
reason: 내 PC에서 돌고 쓸 곳이 분명하지만 보안 검사 결과가 아직 없다
scan: 미검사
checked: 2026-12-13
trial:
  needs: [Python 3, git]
  setup:
    - pip install mcp-server-git
  check: mcp-server-git --help
  prompt: |
    `--repository`로 이 폴더 하나만 가리키도록 git MCP 서버를 연결해 줘.
    연결되면 `git_status`, `git_log`, `git_diff_unstaged`만 써서 최근 커밋 10개를 날짜순으로 요약하고, 아직 커밋하지 않은 변경이 무엇인지 알려 줘.
    파일을 고치거나 커밋하는 도구는 부르지 마.
  verified: 2026-12-12
  verified_on: Windows 11, Python 3.13
  verified_result: "Usage: mcp-server-git [OPTIONS]"
---

## 무엇인가

MCP는 에이전트가 외부 도구를 부르는 공통 규격이다. 이 저장소는 규격을 만든 프로젝트가 내놓는 참조 서버 모음이다. 2026-12-05의 v2.7.0은 git, fetch, time 서버 등을 새로 배포하면서 보안 권고 32건(위험 5, 높음 11, 보통 9, 낮음 7)을 고쳤다고 릴리스 글이 밝힌다. 권고의 대부분은 git 서버에서 저장소 안의 설정이나 서브모듈이 의도하지 않은 명령을 돌리는 문제다. 개수는 프로젝트가 직접 센 값이다.

## 업무 적용 분야

SW 직군이 코드 저장소의 변경 이력 요약, 리뷰 준비, 릴리스 노트 초안에 쓸 수 있다. 문서 저장소를 git으로 관리하는 팀이면 누가 언제 무엇을 바꿨는지 에이전트에게 묻는 데도 댈 수 있다. 개발 환경이 없는 사람에게는 맞지 않는다.

## 써 보려면

설치 없이는 쓸 수 없고 비개발자에게는 어렵다. 파이썬이 있으면 `pip install mcp-server-git`로 깔고, 에이전트의 MCP 설정에 `mcp-server-git --repository <폴더>`를 실행 명령으로 등록한다. 공식 문서는 `uvx mcp-server-git` 방식도 안내한다. `--repository`로 폴더를 한정해 쓴다.

## 판정과 근거

- 지금 쓸 수 있는 물건인가: 예. PyPI와 npm에 배포된 공개 서버다. 이 PC의 가상환경에 설치해 `mcp-server-git --help`가 도는 것까지 확인했다. 에이전트에 연결해 도구를 부르는 것은 해 보지 않았다. (GitHub 릴리스 v2.7.0)
- 업무에 쓸 곳이 있는가: 예. 제조 소프트웨어 개발의 이력 확인과 리뷰에 댈 수 있다. (CONTEXT.md)
- 사내 자료를 밖으로 보내지 않고 쓸 수 있는가: 예. git 서버는 내 PC의 저장소만 읽는다. 모델이 사내 코드를 읽는 경로는 쓰는 에이전트의 승인 범위에 따른다. (공식 README)
- 출처와 이용 조건이 확인되는가: 예. MCP 프로젝트 저장소다. 라이선스가 MIT에서 Apache-2.0으로 옮겨 가는 중이며 일부 기여는 아직 MIT라고 저장소 LICENSE가 밝힌다. 업무 사용을 막지 않는다.
- 알려진 결격 사유가 없는가: 모름. 이번 릴리스가 고친 것은 알려진 문제이고 이후 새 권고가 있는지, 보안 검사(SkillSpector) 결과가 없고 의존성 조회(OSV)는 잠금 파일이 없어 해당 없음이다.
- 사내에서 써 보고 효과를 확인했는가: 모름. 아직 써 보지 않았다.

## 주의

git 서버는 커밋과 리셋 도구도 갖고 있어 에이전트가 저장소를 바꿀 수 있다. 읽기 전용으로 쓰려면 승인 설정으로 쓰기 도구를 막는다. 이전 버전은 위 권고에 노출되므로 2026.12.5 이상(이 PC 설치본 2026.12.11)을 쓴다. fetch 서버는 웹 주소를 읽으므로 사내 구역에서는 쓰지 않는다.

## 출처

- [servers v2.7.0 릴리스](https://github.com/modelcontextprotocol/servers/releases/tag/v2.7.0) (2026-12-12, 게시 2026-12-05)
- [mcp-server-git README](https://github.com/modelcontextprotocol/servers/tree/main/src/git) (2026-12-12)
