---
title: MCP 공식 참조 서버 v2.7.0 (git, fetch, time)
url: https://github.com/modelcontextprotocol/servers
one_liner: 에이전트가 git 저장소의 상태와 변경 이력을 읽게 해 주는 MCP 공식 참조 서버의 보안 수정 릴리스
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

## 이런 일을 해 준다

- git 서버는 에이전트가 저장소의 상태와 변경 이력을 읽게 한다. MCP(에이전트에 기능을 붙이는 연결 방식)는 규격을 만든 프로젝트가 내놓는 참조 서버다.
  예: 폴더 하나를 가리켜 두고 최근 커밋 10개를 물으면 → 날짜순 요약과 아직 커밋하지 않은 변경 목록을 받는다.
- 문서 저장소를 git으로 관리하는 팀이면 누가 언제 무엇을 바꿨는지 에이전트에게 묻는다.
  예: 지난주 바뀐 파일을 물으면 → 바뀐 파일과 바꾼 내용을 정리해 준다.
- fetch 서버는 웹 주소를 읽는다.
  예: 웹 페이지 주소를 주면 → 에이전트가 그 페이지 내용을 읽는다(사내 구역에서는 쓰지 않는다).

## 이런 분께

- **SW:** 코드 저장소의 변경 이력 요약, 리뷰 준비, 릴리스 노트 초안에 쓴다.
- **공통:** 문서를 git으로 관리하는 팀이 변경 이력을 묻는 데 쓴다. 개발 환경이 없는 사람에게는 맞지 않는다.

## 써 보면 이렇게

입력: `--repository`로 폴더 하나만 가리키게 git 서버를 연결하고, `git_status`, `git_log`, `git_diff_unstaged`만 써서 최근 커밋 10개를 요약하라고 시킨다.
결과: 날짜순 커밋 요약과 커밋하지 않은 변경 설명이 나온다. 이 PC에서 `mcp-server-git --help`가 도는 것까지만 확인했고 에이전트에 연결해 도구를 부르는 것은 해 보지 않았다.

## 쓰기 전에 알아 둘 것

- git 서버는 커밋과 리셋 도구도 갖고 있어 에이전트가 저장소를 바꿀 수 있다. 읽기 전용으로 쓰려면 승인 설정으로 쓰기 도구를 막는다.
- 이전 버전은 보안 권고에 노출되므로 2026.12.5 이상(이 PC 설치본 2026.12.11)을 쓴다.
- v2.7.0은 보안 권고 32건(위험 5, 높음 11, 보통 9, 낮음 7)을 고쳤다고 릴리스 글이 밝힌다. 대부분은 git 서버에서 저장소 안의 설정이나 서브모듈이 의도하지 않은 명령을 돌리는 문제다. 개수는 프로젝트가 직접 센 값이다.
- fetch 서버는 웹 주소를 읽으므로 사내 구역에서는 쓰지 않는다.
- 비개발자에게는 설치가 어렵다. 보안 검사(SkillSpector) 결과가 아직 없다.

## 시작하는 법

설치가 필요하고 비개발자에게는 어렵다. 약 10분. 파이썬과 git이 있어야 하고 에이전트의 MCP 설정을 바꿀 수 있어야 한다.

1. `pip install mcp-server-git`으로 설치한다(공식 문서는 `uvx mcp-server-git` 방식도 안내한다).
2. 에이전트의 MCP 설정에 `mcp-server-git --repository <폴더>`를 실행 명령으로 등록한다. 폴더를 한정해 쓴다.
3. 승인 설정으로 커밋과 리셋 같은 쓰기 도구를 막는다.

## 자주 묻는 질문

- **개발자가 아니어도 쓸 수 있나?** 맞지 않는다. 개발 환경과 MCP 설정이 필요하다.
- **사내 코드를 읽혀도 되나?** git 서버는 내 PC의 저장소만 읽는다. 모델이 코드를 읽는 경로는 쓰는 에이전트의 승인 범위에 따른다.

## 판정과 근거

- 지금 쓸 수 있는 물건인가: 예. PyPI와 npm에 배포된 공개 서버다. 이 PC의 가상환경에 설치해 `mcp-server-git --help`가 도는 것까지 확인했다. 에이전트에 연결해 도구를 부르는 것은 해 보지 않았다. (GitHub 릴리스 v2.7.0)
- 업무에 쓸 곳이 있는가: 예. 제조 소프트웨어 개발의 이력 확인과 리뷰에 댈 수 있다. (CONTEXT.md)
- 사내 자료를 밖으로 보내지 않고 쓸 수 있는가: 예. git 서버는 내 PC의 저장소만 읽는다. 모델이 사내 코드를 읽는 경로는 쓰는 에이전트의 승인 범위에 따른다. (공식 README)
- 출처와 이용 조건이 확인되는가: 예. MCP 프로젝트 저장소다. 라이선스가 MIT에서 Apache-2.0으로 옮겨 가는 중이며 일부 기여는 아직 MIT라고 저장소 LICENSE가 밝힌다. 업무 사용을 막지 않는다.
- 알려진 결격 사유가 없는가: 모름. 이번 릴리스가 고친 것은 알려진 문제이고 이후 새 권고가 있는지, 보안 검사(SkillSpector) 결과가 없고 의존성 조회(OSV)는 잠금 파일이 없어 해당 없음이다.
- 사내에서 써 보고 효과를 확인했는가: 모름. 아직 써 보지 않았다.

## 출처

- [servers v2.7.0 릴리스](https://github.com/modelcontextprotocol/servers/releases/tag/v2.7.0) (2026-12-12, 게시 2026-12-05)
- [mcp-server-git README](https://github.com/modelcontextprotocol/servers/tree/main/src/git) (2026-12-12)
