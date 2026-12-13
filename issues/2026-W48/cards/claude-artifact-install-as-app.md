---
title: Claude 아티팩트를 앱으로 설치
url: https://claude.com/changelog/install-claude-artifacts-as-apps
one_liner: Claude가 만든 작은 업무 화면을 바탕화면 앱으로 설치해 쓰게 해 주는 기능(베타)
tags: [스태프, 마케팅, 공통]
install: 불필요
time: 10분
criteria:
  usable: 예
  fit: 예
  data: 아니오
  source: 예
  clean: 모름
  proof: 모름
reason: 코딩 없이 업무용 화면을 만들 수 있으나 앱이 Claude로 요청을 보내고 보관 제로 정책이 적용되지 않는다
scan: 미검사
checked: 2026-12-13
---

## 이런 일을 해 준다

- Claude와 대화로 만든 작은 화면(아티팩트)을 자기 아이콘과 창이 있는 바탕화면 앱으로 바꾼다.
  예: 오늘 발주할 건을 모아 보는 표를 만들어 두면 → 매일 아이콘만 눌러 연다.
- 앱은 내 Claude 계정으로 Claude와 커넥터(Claude에 외부 서비스를 붙이는 연결)를 쓴다.
  예: 회의 준비 페이지를 앱으로 두면 → 열 때마다 Claude와 연결된 상태로 쓴다.
- 원래 아티팩트를 고치면 설치한 앱도 자동으로 갱신된다.
  예: Claude에게 화면 수정을 시키면 → 앱을 다시 설치하지 않아도 바뀐 화면이 나온다.

## 이런 분께

- **스태프:** 구매 담당이 오늘 발주할 건을 모아 보는 표처럼 매일 여는 점검 화면을 앱으로 둔다.
- **마케팅:** 회의 준비 페이지나 당일 출하 추적처럼 반복해 여는 화면을 앱으로 둔다(공식 글의 예).

## 써 보면 이렇게

입력: Claude에게 "오늘 발주할 건을 모아 보는 표를 만들어 줘"라고 요청하고, 만든 아티팩트의 공유 메뉴에서 "Install as app"을 고른다.
결과: 자기 아이콘과 창을 가진 데스크톱 앱이 생긴다. 이 예시는 공식 글이 설명한 동작을 따른 것이고 직접 돌려 보지는 않았다.

## 쓰기 전에 알아 둘 것

- 앱이 Claude로 요청을 보내고 커넥터 자료를 쓴다. changelog는 설치한 앱이 보관 제로 정책(데이터를 보관하지 않는 계약) 대상이 아니라고 적는다.
- Anthropic은 설치 전에 앱을 검토하지 않고, 다른 사이트 내용이 묻지 않고 바뀔 수 있다.
- 앱 권한은 기본, 앱 권한, 전체 컴퓨터 접근 세 단계로 앱마다 고른다.
- 전체 컴퓨터 접근은 파일을 묻지 않고 바꾸거나 지울 수 있으므로 믿는 앱에만 준다. 권한은 앱을 고칠 때마다 다시 묻는다.
- Team과 Enterprise에서 전체 컴퓨터 접근은 관리자가 켜기 전까지 꺼져 있고, 직접 만들었거나 조직 안에서 만든 앱에만 줄 수 있다.
- HIPAA 대응 조직과 하이브리드 배포는 쓸 수 없고 Docs, Slides, Sheets는 설치할 수 없다.
- 앱을 열려면 온라인 로그인이 필요하고 사용량이 요금제 한도에 들어간다.
- 도움말 문서에는 Linux도 적혀 있으나 changelog는 Mac과 Windows만 적는다.

## 시작하는 법

설치 없이 된다(Claude Desktop 업데이트만). 약 10분. Team은 기본으로 켜져 있고(조직에 따라 꺼진 채 시작할 수 있다) Enterprise는 소유자가 켜야 한다.

1. Claude Desktop(Mac, Windows)을 최신으로 업데이트한다.
2. 자주 쓰는 아티팩트를 연다.
3. 공유 메뉴에서 "Install as app"을 고른다.

## 자주 묻는 질문

- **회사 자료를 앱에서 써도 되나?** 앱이 Claude로 요청을 보내고 보관 제로 정책이 적용되지 않으므로, 조직의 Claude 이용 정책을 먼저 확인한다.
- **설치를 누가 켜 주나?** Enterprise는 소유자가 켜야 하고 Team은 조직 설정에 따른다.

## 판정과 근거

- 지금 쓸 수 있는 물건인가: 예. 모든 요금제의 Claude Desktop에서 베타로 쓴다. (https://claude.com/changelog/install-claude-artifacts-as-apps)
- 업무에 쓸 곳이 있는가: 예. 스태프와 마케팅의 반복 점검 화면에 댈 수 있다. (https://claude.com/resources/articles/install-as-app)
- 사내 자료를 밖으로 보내지 않고 쓸 수 있는가: 아니오. 앱이 Claude에 요청을 보내고 커넥터 자료를 쓰며, changelog는 설치한 앱이 보관 제로 정책 대상이 아니라고 적는다. (changelog)
- 출처와 이용 조건이 확인되는가: 예. 만든 곳은 Anthropic이고 도움말 문서가 있다. (https://support.claude.com/en/articles/18516354)
- 알려진 결격 사유가 없는가: 모름. 공식 글은 Anthropic이 설치 전에 앱을 검토하지 않는다고 적고, 다른 사이트 내용이 묻지 않고 바뀔 수 있다고 한다. 보안 검사 대상이 아니다.
- 사내에서 써 보고 효과를 확인했는가: 모름. 아직 써 보지 않았다.

## 출처

- [Claude changelog](https://claude.com/changelog/install-claude-artifacts-as-apps) (2026-12-12)
- [Claude 블로그: Install as app](https://claude.com/resources/articles/install-as-app) (2026-12-12)
