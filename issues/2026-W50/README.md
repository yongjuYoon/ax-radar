# AX 레이더 주간 브리핑: 2026년 50주차

기간: 2026-12-07 ~ 2026-12-13

## 이번 주 카드

| 카드 | 한 줄 | 직군 | 판정 |
| --- | --- | --- | --- |
| [AI-DLC](cards/ai-dlc.md) | 단계와 승인 게이트가 있는 AI 개발 방법론 | SW | 연구 |
| [aidlc.sh](cards/aidlc-sh.md) | AI 개발 워크플로를 비교하고 추천하는 사이트 | SW | 참고 |
| [claudeskills.info](cards/claudeskills-info.md) | 공개 스킬의 랭킹 디렉터리 | 공통 | 참고 |
| [GitHub Copilot 앱의 Office 파일 작업](cards/copilot-app-office-files.md) | Copilot 앱 안에서 Word, Excel, PowerPoint 파일을 만들고 고치는 공개 프리뷰 기능 | 공통 | 보류 |
| [Datasette에서 로컬 LLM 돌리기 (Qwen)](cards/datasette-local-llm.md) | SQLite 데이터를 Datasette 안에서 로컬 모델에 묻고 분석 화면까지 만드는 방법 | SW, 설비, 공정 | 연구 |
| [Graphify](cards/graphify.md) | 코드와 문서, PDF를 질문할 수 있는 지식 그래프로 바꾸는 코딩 에이전트용 스킬 | 설비, SW | 연구 |
| [jev-router](cards/jev-router.md) | 턴마다 프롬프트를 외부 서비스로 보내 저가 모델이나 고성능 모델을 고르는 Claude Code, Codex 라우터 | SW | 보류 |
| [Kev](cards/kev.md) | 문서를 읽고 예/아니오, 선택, 점수 질문에 확률로 답하는 소형 판정 모델 모음(내 PC에서 서버로 돌린다) | SW | 시범 |
| [Langfuse](cards/langfuse.md) | LLM 호출을 추적하고 평가하는 계측 도구. 자체 호스팅을 할 수 있다 | SW, 공통 | 시범 |
| [mattpocock/skills](cards/mattpocock-skills.md) | 작고 조합할 수 있는 엔지니어링 스킬 모음 | SW | 연구 |
| [STAFF AI MES](cards/staff-ai-mes.md) | 말로 묻고 시키는 소규모 공장용 MES를 가입 없이 써 보는 웹 시연 | 공정, SW | 연구 |
| [Strata](cards/strata.md) | 계정 없이 내 PC의 그래픽 카드로 큰 언어 모델을 돌리고 코딩 에이전트에 연결하는 로컬 추론 앱 | SW, 공통 | 시범 |

## 후보

그 주에 분류한 항목 가운데 관련도 3 이상을 높은 순으로 보여 준다. 여기서 3~5건을 골라 카드를 쓴다.

### 1. [Show GN: STAFF AI MES - 말로 묻고 시키는 제조 공장용 업종별 MES 시연](https://news.hada.io/topic?id=38796)

- 관련도 4, 도구, 공정, 설비, SW, 설치 없이 사용
- 요약: 국내 업체가 만든 제조 공장용 MES 웹 시연으로, 말로 묻고 조회와 등록을 하는 기능을 보여준다.
- 우리와의 관련: 제조 MES에 말로 묻는 기능이 있어 현장 적용 사례로 볼 만하다. 실제 도입 전 데이터 연동과 보안 검토가 필요하다.
- id: `185b47a4fe76`

### 2. [Work with Word, Excel and PowerPoint files in the GitHub Copilot app](https://blog.github.com/changelog/2026-12-09-create-and-edit-word-excel-and-powerpoint-files-in-the-github-copilot-app)

- 관련도 4, 기능, 공통, 설치 없이 사용
- 요약: GitHub Copilot 앱에서 Word, Excel, PowerPoint 파일을 만들고 고칠 수 있게 됐다.
- 우리와의 관련: 문서와 표 작업에 쓸 수 있으나 사내 문서를 외부 서비스로 보내므로 보안 검토가 먼저 필요하다.
- id: `ec223c89fd55`

### 3. [Running local LLMs like Qwen inside Datasette to analyze data and build custom apps (Advent Day 9)](https://simonwillison.net/2026/Dec/9/running-local-llms)

- 관련도 4, 도구, SW, 공통, 설치 필요
- 요약: Datasette에 로컬 LLM을 붙여 SQLite 데이터를 분석하고 맞춤 앱을 만드는 방법을 영상으로 소개한다.
- 우리와의 관련: 로컬 모델로 데이터를 분석해 외부 전송이 없다. 설치와 모델 준비가 필요하다.
- id: `88bb3f2e1967`

### 4. [View Gemini Notebook usage metrics in the Gemini reports dashboard in the Admin console](http://workspaceupdates.googleblog.com/2026/12/view-gemini-notebook-usage-metrics-in-the-Gemini-reports-dashboard-in-the-Admin-console.html)

- 관련도 4, 기능, 스태프, 설치 없이 사용
- 요약: Workspace 관리 콘솔의 Gemini 보고서에서 Gemini Notebook 사용량 지표를 볼 수 있게 된다.
- 우리와의 관련: 설치나 코딩 없이 쓸 수 있음. 관리자 권한과 감사 로그 설정이 필요하며, 도입 효과를 재는 데 바로 쓸 수 있다.
- id: `ed482623064a`

### 5. [How CentralSquare builds and tests software with AI-driven development](https://aws.amazon.com/blogs/machine-learning/how-centralsquare-builds-and-tests-software-with-ai-driven-development)

- 관련도 4, 사례, SW, 설치 없이 사용
- 요약: CentralSquare가 Kiro와 Claude Code로 AI 주도 개발 주기를 실제 팀에 적용한 방법과 맞지 않은 지점을 공유한다.
- 우리와의 관련: 개발 프로세스에 코딩 에이전트를 넣는 실제 사례다. 도구 도입 전 보안과 환경 준비가 필요하다.
- id: `554819691c69`

### 6. [Sheets canvas is now available in 28 additional languages](http://workspaceupdates.googleblog.com/2026/12/sheets-canvas-is-now-available-in-28-additional-languages.html)

- 관련도 4, 기능, 공통, 스태프, 설치 없이 사용
- 요약: Sheets canvas가 스프레드시트 데이터를 자연어로 만든 미니 앱으로 바꾸는 기능을 28개 언어에 추가한다고 알린다.
- 우리와의 관련: 설치나 코딩 없이 쓸 수 있음. 표 작업에 바로 쓸 수 있으나 사내 데이터를 Gemini에 넣기 전 보안 검토가 필요하다.
- id: `13f247685118`

### 7. [NVIDIA/SkillSpector SkillSpector 2.13.9](https://github.com/NVIDIA/SkillSpector/releases/tag/v2.13.9)

- 관련도 4, 도구, SW, 공통, 설치 필요
- 요약: SkillSpector 2.13.9는 에이전트 스킬을 검사하는 스캐너의 패치 릴리스로, 검사와 보고서 수정을 담았다.
- 우리와의 관련: 스킬을 설치하기 전에 검사하는 도구로 우리 규칙과 맞는다. 설치와 실행 환경 준비가 필요하다.
- id: `30e2b88dec52`

### 8. [Catch up on missed meetings with video recaps in Google Meet](http://workspaceupdates.googleblog.com/2026/12/catch-up-on-missed-meetings-with-video-recaps-in-Google-Meet.html)

- 관련도 4, 기능, 공통, 설치 없이 사용
- 요약: Google Meet가 녹화와 메모 기능이 켜진 회의에 AI 내레이션이 붙은 짧은 영상 요약을 만든다고 소개한다.
- 우리와의 관련: 설치나 코딩 없이 쓸 수 있음. 회의록 대체에 쓸 수 있으나 녹화와 메모 기능을 켜야 하므로 회의 녹화 정책의 검토가 필요하다.
- id: `0335d35a698b`

### 9. [Faster, more accurate real-time speech translation in Google Meet with Gemini 4 Live Translate](http://workspaceupdates.googleblog.com/2026/12/faster-more-accurate-real-time-speech-translation-in-Google-Meet-with-Gemini-4-Live-Translate.html)

- 관련도 4, 기능, 공통, 설치 없이 사용
- 요약: Google Meet의 실시간 음성 번역이 Gemini 4 Live Translate로 바뀌어 더 빠르고 정확해진다고 알린다.
- 우리와의 관련: 설치나 코딩 없이 쓸 수 있음. 회의 번역에 바로 쓸 수 있으나 회의 음성이 외부 처리되므로 사내 회의 공개 범위의 보안 검토가 필요하다.
- id: `6690079a1485`

### 10. [Bringing Google Antigravity to Your Eclipse IDE!](https://developers.googleblog.com/bringing-google-antigravity-to-your-eclipse-ide)

- 관련도 4, 도구, SW, 설치 필요
- 요약: Google Antigravity 코딩 에이전트가 Eclipse 마켓플레이스 확장으로 나왔다.
- 우리와의 관련: Eclipse를 쓰는 개발팀이라면 바로 시험해 볼 수 있다. 사내 코드를 외부로 보내므로 보안 검토가 먼저 필요하다.
- id: `b68f8150c5fb`
