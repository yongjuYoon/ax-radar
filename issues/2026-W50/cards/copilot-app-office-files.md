---
title: GitHub Copilot 앱의 Office 파일 작업
url: https://blog.github.com/changelog/2026-12-09-create-and-edit-word-excel-and-powerpoint-files-in-the-github-copilot-app
one_liner: Copilot 앱 안에서 Word, Excel, PowerPoint 파일을 만들고 고치는 공개 프리뷰 기능
tags: [공통]
install: 필요
criteria:
  usable: 예
  fit: 예
  data: 아니오
  source: 예
  clean: 모름
  proof: 모름
reason: "파일을 OneDrive와 Microsoft 365 Copilot으로 보내야 쓸 수 있다. 공개 프리뷰이고 Microsoft 365 Copilot 라이선스가 필요하다."
scan: 미검사
checked: 2026-12-11
---

## 무엇인가

GitHub Copilot 앱의 대화 옆 캔버스에서 Office 파일을 열고 고치는 기능이다. Copilot에게 새 파일을 만들게 하거나 OneDrive, SharePoint의 기존 파일 링크를 줄 수 있다. 여러 사람이 같은 파일을 함께 편집한다. 공개 프리뷰 단계다.

## 우리 일의 어디에

문서 작성과 보고서 초안 같은 공통 업무에 해당한다. 직군별로 쓸 곳은 아직 떠오르지 않는다.

## 써 보려면

Copilot 정책 "Built-in Office plugins"를 켜고 앱에서 Microsoft 계정으로 로그인한다. 파일을 만들거나 Copilot이 고치게 하려면 Microsoft 365 Copilot 라이선스가 따로 필요하다. 지원 운영체제는 확인 필요.

## 판정과 근거

여섯 질문의 답이다. 판정은 이 답에서 규칙으로 나온다.

- 지금 쓸 수 있는 물건인가: 예. 공개 프리뷰로 정책에서 켜면 쓴다. 개인은 기본 켜짐, Business·Enterprise는 기본 꺼짐. https://blog.github.com/changelog/2026-12-09-create-and-edit-word-excel-and-powerpoint-files-in-the-github-copilot-app
- 우리 업무에 쓸 곳이 있는가: 예. 보고서와 발표 자료 초안 작성 같은 공통 업무에 댈 수 있다. 같은 URL
- 사내 자료를 밖으로 보내지 않고 쓸 수 있는가: 아니오. 새 파일은 OneDrive에 저장되고 Microsoft 계정으로 로그인해 쓴다. 문서가 외부 서비스로 간다. 같은 URL
- 출처와 이용 조건이 확인되는가: 예. 만든 곳은 GitHub이고 Microsoft 365 Copilot 라이선스가 필요하다고 changelog에 있다. 기능 전용 약관은 없고 일반 약관만 링크된다. 같은 URL
- 알려진 결격 사유가 없는가: 모름. 보안 사고 보고가 있는지 확인하지 못했다.
- 우리 조직에서 써 보고 효과를 확인했는가: 모름. 아직 써 보지 않았다.

## 주의

문서는 외부 서비스(OneDrive, SharePoint, Microsoft 365 Copilot 에이전트)로 전송된다. 요청과 최근 대화 맥락(공식 문서 기준 최대 20턴, 512 KiB)도 함께 넘어간다. 실제 업무 파일에 쓰기 전에 보안 검토를 먼저 한다. 로컬 파일은 클라우드에 올려야 하며 한도는 12 MiB다. 도구 권한 설정에 따라 승인 없이 실행될 수 있다. Business와 Enterprise 플랜은 프리뷰 동안 기본이 꺼져 있다. 요금과 처리 위치는 확인 필요.

## 출처

- [GitHub Changelog](https://blog.github.com/changelog/2026-12-09-create-and-edit-word-excel-and-powerpoint-files-in-the-github-copilot-app) (2026-12-11)
- [GitHub Docs: Working with Office files](https://docs.github.com/copilot/how-tos/github-copilot-app/working-with-office-files) (2026-12-11)
