# AX 레이더 주간 브리핑: 2026년 50주차

기간: 2026-12-07 ~ 2026-12-13

## 이번 주 카드

| 카드 | 한 줄 | 직군 | 판정 |
| --- | --- | --- | --- |
| [AI-DLC](cards/ai-dlc.md) | AI 코딩 에이전트가 단계마다 사람의 승인을 받으며 개발을 진행하게 해 주는 방법론 도구 | SW | 연구 |
| [aidlc.sh](cards/aidlc-sh.md) | AI 개발 워크플로(일하는 순서)를 비교하고 상황에 맞게 추천받게 해 주는 웹사이트 | SW | 참고 |
| [claudeskills.info](cards/claudeskills-info.md) | 공개된 Claude 스킬(AI에게 작업 방법을 알려 주는 지침 묶음)을 검색하고 순위로 보게 해 주는 웹사이트 | 공통 | 참고 |
| [GitHub Copilot 앱의 Office 파일 작업](cards/copilot-app-office-files.md) | GitHub Copilot 앱 안에서 Word, Excel, PowerPoint 파일을 만들고 고치게 해 주는 공개 프리뷰(시험 공개) 기능 | 공통 | 보류 |
| [Datasette에서 로컬 LLM 돌리기 (Qwen)](cards/datasette-local-llm.md) | 내 PC 안에서 돌리는 AI 모델에게 표 데이터를 물어보고 분석 화면까지 만들게 해 주는 방법 | SW, 설비, 공정 | 연구 |
| [Graphify](cards/graphify.md) | 코드와 문서, PDF를 서로 연결된 지도(그래프)로 만들어 질문할 수 있게 해 주는 코딩 에이전트용 스킬 | 설비, SW | 시범 |
| [jev-router](cards/jev-router.md) | 작업이 쉬운지 어려운지에 따라 저가 모델과 고성능 모델을 골라 쓰게 해 주는 Claude Code, Codex용 도구 | SW | 보류 |
| [Kev](cards/kev.md) | 문서를 읽고 예/아니오 질문에 확률로 답해 주는 소형 판정 모델을 내 PC에서 돌리게 해 주는 도구 | SW | 연구 |
| [Langfuse](cards/langfuse.md) | AI 앱이 모델을 부른 기록을 모아 비용과 품질을 보여 주는 도구(내 서버에 설치할 수 있다) | SW, 공통 | 시범 |
| [mattpocock/skills](cards/mattpocock-skills.md) | 에이전트에게 요구를 캐묻게 하고 테스트부터 쓰게 하는 작은 스킬(작업 지침) 모음 | SW | 연구 |
| [STAFF AI MES](cards/staff-ai-mes.md) | 말로 묻고 시키면서 수주, 재고, 출하를 보는 소규모 공장용 MES(생산 관리 시스템)를 가입 없이 써 보게 해 주는 웹 시연 | 공정, SW | 연구 |
| [Strata](cards/strata.md) | 계정 없이 내 PC의 그래픽 카드로 큰 AI 모델을 돌리고 코딩 에이전트에 연결하게 해 주는 앱 | SW, 공통 | 연구 |

## 후보

그 주에 분류한 항목 가운데 관련도 3 이상을 높은 순으로 보여 준다. 여기서 3~5건을 골라 카드를 쓴다.

### 1. [Show GN: STAFF AI MES - 말로 묻고 시키는 제조 공장용 업종별 MES 시연](https://news.hada.io/topic?id=38796)

- 관련도 4, 도구, 공정, 설비, SW, 설치 없이 사용
- 요약: 국내 업체가 만든 제조 공장용 MES 웹 시연으로, 말로 묻고 조회와 등록을 하는 기능을 보여준다.
- 업무 연관성: 제조 MES에 말로 묻는 기능이 있어 현장 적용 사례로 볼 만하다. 실제 도입 전 데이터 연동과 보안 검토가 필요하다.
- id: `185b47a4fe76`

### 2. [Work with Word, Excel and PowerPoint files in the GitHub Copilot app](https://blog.github.com/changelog/2026-12-09-create-and-edit-word-excel-and-powerpoint-files-in-the-github-copilot-app)

- 관련도 4, 기능, 공통, 설치 없이 사용
- 요약: GitHub Copilot 앱에서 Word, Excel, PowerPoint 파일을 만들고 고칠 수 있게 됐다.
- 업무 연관성: 문서와 표 작업에 쓸 수 있으나 사내 문서를 외부 서비스로 보내므로 보안 검토가 먼저 필요하다.
- id: `ec223c89fd55`

### 3. [Running local LLMs like Qwen inside Datasette to analyze data and build custom apps (Advent Day 9)](https://simonwillison.net/2026/Dec/9/running-local-llms)

- 관련도 4, 도구, SW, 공통, 설치 필요
- 요약: Datasette에 로컬 LLM을 붙여 SQLite 데이터를 분석하고 맞춤 앱을 만드는 방법을 영상으로 소개한다.
- 업무 연관성: 로컬 모델로 데이터를 분석해 외부 전송이 없다. 설치와 모델 준비가 필요하다.
- id: `88bb3f2e1967`

### 4. [View Gemini Notebook usage metrics in the Gemini reports dashboard in the Admin console](http://workspaceupdates.googleblog.com/2026/12/view-gemini-notebook-usage-metrics-in-the-Gemini-reports-dashboard-in-the-Admin-console.html)

- 관련도 4, 기능, 스태프, 설치 없이 사용
- 요약: Workspace 관리 콘솔의 Gemini 보고서에서 Gemini Notebook 사용량 지표를 볼 수 있게 된다.
- 업무 연관성: 설치나 코딩 없이 쓸 수 있음. 관리자 권한과 감사 로그 설정이 필요하며, 도입 효과를 재는 데 바로 쓸 수 있다.
- id: `ed482623064a`

### 5. [How CentralSquare builds and tests software with AI-driven development](https://aws.amazon.com/blogs/machine-learning/how-centralsquare-builds-and-tests-software-with-ai-driven-development)

- 관련도 4, 사례, SW, 설치 없이 사용
- 요약: CentralSquare가 Kiro와 Claude Code로 AI 주도 개발 주기를 실제 팀에 적용한 방법과 맞지 않은 지점을 공유한다.
- 업무 연관성: 개발 프로세스에 코딩 에이전트를 넣는 실제 사례다. 도구 도입 전 보안과 환경 준비가 필요하다.
- id: `554819691c69`

### 6. [Sheets canvas is now available in 28 additional languages](http://workspaceupdates.googleblog.com/2026/12/sheets-canvas-is-now-available-in-28-additional-languages.html)

- 관련도 4, 기능, 공통, 스태프, 설치 없이 사용
- 요약: Sheets canvas가 스프레드시트 데이터를 자연어로 만든 미니 앱으로 바꾸는 기능을 28개 언어에 추가한다고 알린다.
- 업무 연관성: 설치나 코딩 없이 쓸 수 있음. 표 작업에 바로 쓸 수 있으나 사내 데이터를 Gemini에 넣기 전 보안 검토가 필요하다.
- id: `13f247685118`

### 7. [NVIDIA/SkillSpector SkillSpector 2.13.9](https://github.com/NVIDIA/SkillSpector/releases/tag/v2.13.9)

- 관련도 4, 도구, SW, 공통, 설치 필요
- 요약: SkillSpector 2.13.9는 에이전트 스킬을 검사하는 스캐너의 패치 릴리스로, 검사와 보고서 수정을 담았다.
- 업무 연관성: 스킬을 설치하기 전에 검사하는 도구로 우리 규칙과 맞는다. 설치와 실행 환경 준비가 필요하다.
- id: `30e2b88dec52`

### 8. [Catch up on missed meetings with video recaps in Google Meet](http://workspaceupdates.googleblog.com/2026/12/catch-up-on-missed-meetings-with-video-recaps-in-Google-Meet.html)

- 관련도 4, 기능, 공통, 설치 없이 사용
- 요약: Google Meet가 녹화와 메모 기능이 켜진 회의에 AI 내레이션이 붙은 짧은 영상 요약을 만든다고 소개한다.
- 업무 연관성: 설치나 코딩 없이 쓸 수 있음. 회의록 대체에 쓸 수 있으나 녹화와 메모 기능을 켜야 하므로 회의 녹화 정책의 검토가 필요하다.
- id: `0335d35a698b`

### 9. [Faster, more accurate real-time speech translation in Google Meet with Gemini 4 Live Translate](http://workspaceupdates.googleblog.com/2026/12/faster-more-accurate-real-time-speech-translation-in-Google-Meet-with-Gemini-4-Live-Translate.html)

- 관련도 4, 기능, 공통, 설치 없이 사용
- 요약: Google Meet의 실시간 음성 번역이 Gemini 4 Live Translate로 바뀌어 더 빠르고 정확해진다고 알린다.
- 업무 연관성: 설치나 코딩 없이 쓸 수 있음. 회의 번역에 바로 쓸 수 있으나 회의 음성이 외부 처리되므로 사내 회의 공개 범위의 보안 검토가 필요하다.
- id: `6690079a1485`

### 10. [Bringing Google Antigravity to Your Eclipse IDE!](https://developers.googleblog.com/bringing-google-antigravity-to-your-eclipse-ide)

- 관련도 4, 도구, SW, 설치 필요
- 요약: Google Antigravity 코딩 에이전트가 Eclipse 마켓플레이스 확장으로 나왔다.
- 업무 연관성: Eclipse를 쓰는 개발팀이라면 바로 시험해 볼 수 있다. 사내 코드를 외부로 보내므로 보안 검토가 먼저 필요하다.
- id: `b68f8150c5fb`
