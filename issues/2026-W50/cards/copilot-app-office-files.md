---
title: GitHub Copilot 앱의 Office 파일 작업
url: https://blog.github.com/changelog/2026-12-09-create-and-edit-word-excel-and-powerpoint-files-in-the-github-copilot-app
one_liner: GitHub Copilot 앱 안에서 Word, Excel, PowerPoint 파일을 만들고 고치게 해 주는 공개 프리뷰(시험 공개) 기능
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
checked: 2026-12-13
---

## 이런 일을 해 준다

- Copilot에게 새 Office 파일을 만들게 한다.
  예: 보고서 초안을 부탁하면 → Word 파일이 만들어진다.
- OneDrive나 SharePoint에 있는 기존 파일의 링크를 주고 고치게 한다.
  예: 발표 자료 링크를 주고 고쳐 달라고 하면 → Copilot이 그 파일을 고친다.
- 대화 옆 캔버스(작업 화면)에서 파일을 열어 여러 사람이 함께 편집한다.
  예: 팀원 둘이 같은 파일을 → 한 화면에서 같이 고친다.

## 이런 분께

- **공통:** 보고서와 발표 자료 초안 같은 문서 작성에 쓴다.
- 직군별로 쓸 곳은 아직 떠오르지 않는다.

## 써 보면 이렇게

입력: Copilot 앱 대화에서 "보고서 초안을 Word로 만들어 줘"라고 요청한다.
결과: 캔버스에 Word 파일이 열리고 새 파일은 OneDrive에 저장된다. 직접 써 보지는 않았다.

## 쓰기 전에 알아 둘 것

- 문서가 외부 서비스(OneDrive, SharePoint, Microsoft 365 Copilot 에이전트)로 전송된다.
- 요청과 최근 대화 맥락도 함께 넘어간다. 공식 문서 기준 최대 20턴, 512 KiB다.
- 로컬 파일은 클라우드에 올려야 하며 한도는 12 MiB다.
- Microsoft 365 Copilot 라이선스가 따로 필요하다.
- 공개 프리뷰 단계다. Business와 Enterprise 플랜은 프리뷰 동안 기본이 꺼져 있다. 개인은 기본 켜짐이다.
- 도구 권한 설정에 따라 승인 없이 실행될 수 있다.
- 요금과 처리 위치, 지원 운영체제는 확인 필요.
- 실제 업무 파일에 쓰기 전에 보안 검토를 먼저 한다.

## 시작하는 법

설치가 필요하다. 걸리는 시간은 재지 않았다. 조직의 Copilot 정책 변경과 Microsoft 365 Copilot 라이선스가 필요하다.

1. Copilot 정책 "Built-in Office plugins"를 켠다.
2. 앱에서 Microsoft 계정으로 로그인한다.
3. 새 파일을 만들게 하거나 기존 파일 링크를 준다.

## 자주 묻는 질문

- **사내 문서를 넣어도 되나?** 문서가 외부 서비스로 가므로 보안 검토 전에는 넣지 않는다.

## 판정과 근거

여섯 질문의 답이다. 판정은 이 답에서 규칙으로 나온다.

- 지금 쓸 수 있는 물건인가: 예. 공개 프리뷰로 정책에서 켜면 쓴다. 개인은 기본 켜짐, Business·Enterprise는 기본 꺼짐. https://blog.github.com/changelog/2026-12-09-create-and-edit-word-excel-and-powerpoint-files-in-the-github-copilot-app
- 업무에 쓸 곳이 있는가: 예. 보고서와 발표 자료 초안 작성 같은 공통 업무에 댈 수 있다. 같은 URL
- 사내 자료를 밖으로 보내지 않고 쓸 수 있는가: 아니오. 새 파일은 OneDrive에 저장되고 Microsoft 계정으로 로그인해 쓴다. 문서가 외부 서비스로 간다. 같은 URL
- 출처와 이용 조건이 확인되는가: 예. 만든 곳은 GitHub이고 Microsoft 365 Copilot 라이선스가 필요하다고 changelog에 있다. 기능 전용 약관은 없고 일반 약관만 링크된다. 같은 URL
- 알려진 결격 사유가 없는가: 모름. 보안 사고 보고가 있는지 확인하지 못했다.
- 사내에서 써 보고 효과를 확인했는가: 모름. 아직 써 보지 않았다.

## 출처

- [GitHub Changelog](https://blog.github.com/changelog/2026-12-09-create-and-edit-word-excel-and-powerpoint-files-in-the-github-copilot-app) (2026-12-11)
- [GitHub Docs: Working with Office files](https://docs.github.com/copilot/how-tos/github-copilot-app/working-with-office-files) (2026-12-11)
