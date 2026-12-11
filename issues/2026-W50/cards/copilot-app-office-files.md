---
title: GitHub Copilot 앱의 Office 파일 작업
url: https://blog.github.com/changelog/2026-12-09-create-and-edit-word-excel-and-powerpoint-files-in-the-github-copilot-app
one_liner: Copilot 앱 안에서 Word, Excel, PowerPoint 파일을 만들고 고치는 공개 프리뷰 기능
tags: [공통]
verdict: 보류
status: 잠정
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

잠정 판정은 보류다. 파일을 외부 서비스로 보내야만 쓸 수 있어 CONTEXT.md의 기준에 걸린다. 보안 검토가 끝나면 다시 본다.

## 주의

문서는 외부 서비스(OneDrive, SharePoint, Microsoft 365 Copilot 에이전트)로 전송된다. 요청과 최근 대화 맥락(공식 문서 기준 최대 20턴, 512 KiB)도 함께 넘어간다. 실제 업무 파일에 쓰기 전에 보안 검토를 먼저 한다. 로컬 파일은 클라우드에 올려야 하며 한도는 12 MiB다. 도구 권한 설정에 따라 승인 없이 실행될 수 있다. Business와 Enterprise 플랜은 프리뷰 동안 기본이 꺼져 있다. 요금과 처리 위치는 확인 필요.

## 출처

- [GitHub Changelog](https://blog.github.com/changelog/2026-12-09-create-and-edit-word-excel-and-powerpoint-files-in-the-github-copilot-app) (2026-12-11)
- [GitHub Docs: Working with Office files](https://docs.github.com/copilot/how-tos/github-copilot-app/working-with-office-files) (2026-12-11)
