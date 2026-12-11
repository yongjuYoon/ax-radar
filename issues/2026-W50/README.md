# AX 레이더 2026-W50

기간: 2026-12-07 ~ 2026-12-13

## 이번 주 카드

| 카드 | 한 줄 | 직군 | 판정 |
| --- | --- | --- | --- |
| [GitHub Copilot 앱의 Office 파일 작업](cards/copilot-app-office-files.md) | Copilot 앱 안에서 Word, Excel, PowerPoint 파일을 만들고 고치는 공개 프리뷰 기능 | 공통 | 보류 (잠정) |
| [Datasette에서 로컬 LLM 돌리기 (Qwen)](cards/datasette-local-llm.md) | SQLite 데이터를 Datasette 안에서 로컬 모델에 묻고 분석 화면까지 만드는 방법 | SW, 설비, 공정 | 연구 (잠정) |
| [STAFF AI MES](cards/staff-ai-mes.md) | 말로 묻고 시키는 소규모 공장용 MES를 가입 없이 써 보는 웹 시연 | 공정, SW | 참고 (잠정) |

## 후보

그 주에 분류한 항목 가운데 관련도 3 이상을 높은 순으로 보여 준다. 여기서 3~5건을 골라 카드를 쓴다.

| 관련도 | 제목 | 종류 | 직군 | 요약 | 근거 | 설치형 | id |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 4 | [Show GN: STAFF AI MES - 말로 묻고 시키는 제조 공장용 업종별 MES 시연](https://news.hada.io/topic?id=38796) | 도구 | 공정, 설비, SW | 국내 업체가 만든 제조 공장용 MES 웹 시연으로, 말로 묻고 조회와 등록을 하는 기능을 보여준다. | 제조 MES에 말로 묻는 기능이 있어 현장 적용 사례로 볼 만하다. 실제 도입 전 데이터 연동과 보안 검토가 필요하다. | 아니오 | `185b47a4fe76` |
| 4 | [Work with Word, Excel and PowerPoint files in the GitHub Copilot app](https://blog.github.com/changelog/2026-12-09-create-and-edit-word-excel-and-powerpoint-files-in-the-github-copilot-app) | 기능 | 공통 | GitHub Copilot 앱에서 Word, Excel, PowerPoint 파일을 만들고 고칠 수 있게 됐다. | 문서와 표 작업에 쓸 수 있으나 사내 문서를 외부 서비스로 보내므로 보안 검토가 먼저 필요하다. | 아니오 | `ec223c89fd55` |
| 4 | [Running local LLMs like Qwen inside Datasette to analyze data and build custom apps (Advent Day 9)](https://simonwillison.net/2026/Dec/9/running-local-llms) | 도구 | SW, 공통 | Datasette에 로컬 LLM을 붙여 SQLite 데이터를 분석하고 맞춤 앱을 만드는 방법을 영상으로 소개한다. | 로컬 모델로 데이터를 분석해 외부 전송이 없다. 설치와 모델 준비가 필요하다. | 예 | `88bb3f2e1967` |
| 4 | [How CentralSquare builds and tests software with AI-driven development](https://aws.amazon.com/blogs/machine-learning/how-centralsquare-builds-and-tests-software-with-ai-driven-development) | 사례 | SW | CentralSquare가 Kiro와 Claude Code로 AI 주도 개발 주기를 실제 팀에 적용한 방법과 맞지 않은 지점을 공유한다. | 개발 프로세스에 코딩 에이전트를 넣는 실제 사례다. 도구 도입 전 보안과 환경 준비가 필요하다. | 아니오 | `554819691c69` |
| 4 | [NVIDIA/SkillSpector SkillSpector 2.13.9](https://github.com/NVIDIA/SkillSpector/releases/tag/v2.13.9) | 도구 | SW, 공통 | SkillSpector 2.13.9는 에이전트 스킬을 검사하는 스캐너의 패치 릴리스로, 검사와 보고서 수정을 담았다. | 스킬을 설치하기 전에 검사하는 도구로 우리 규칙과 맞는다. 설치와 실행 환경 준비가 필요하다. | 예 | `30e2b88dec52` |
| 4 | [Bringing Google Antigravity to Your Eclipse IDE!](https://developers.googleblog.com/bringing-google-antigravity-to-your-eclipse-ide) | 도구 | SW | Google Antigravity 코딩 에이전트가 Eclipse 마켓플레이스 확장으로 나왔다. | Eclipse를 쓰는 개발팀이라면 바로 시험해 볼 수 있다. 사내 코드를 외부로 보내므로 보안 검토가 먼저 필요하다. | 예 | `b68f8150c5fb` |
| 4 | [Catch token misuse with Agent Anomaly Detection](https://developers.googleblog.com/catch-token-misuse-with-agent-anomaly-detection) | 기능 | SW, 공통 | 에이전트의 토큰 낭비를 급증, 재귀 요약, 무한 루프 패턴으로 찾아내는 탐지 기능을 소개한다. | 토큰 비용 관리 목표에 바로 맞는다. 클라우드 연동과 로그 외부 전송에 대한 검토가 필요하다. | 아니오 | `9a7f3d897351` |
| 3 | [Grafana, 관측 가능성을 위한 오픈 웨이트 모델 공개](https://news.hada.io/topic?id=38788) | 도구 | 설비, SW | Grafana Labs가 대시보드 작성과 장애 조사를 하는 오픈 웨이트 모델 O11y-1 Flash와 평가 모델군을 공개했다. | 자체 인프라에서 돌릴 수 있는 운영 관측 모델이다. 벤치마크 수치는 자체 보고다. | 아니오 | `615981b249fe` |
| 3 | [Show GN: commercial-license-skill - AI로 만든 앱, 배포 버튼 앞에서 멈춘 이야기](https://news.hada.io/topic?id=38783) | 스킬 | SW, 공통 | 배포 전에 의존성의 라이선스를 점검하는 commercial-license-skill을 소개한다. | 배포 전 라이선스 점검 방향은 맞다. 설치 전에 출처와 코드를 검사해야 한다. | 예 | `181d5fa41517` |
| 3 | [openai/codex 0.177.0](https://github.com/openai/codex/releases/tag/rust-v0.177.0) | 도구 | SW | OpenAI Codex 0.177.0은 플러그인 검색, 대화 전환, 숫자 입력 등 새 기능을 추가했다. | 코딩 에이전트의 작업 전환 기능이 늘어 쓸 만하다. 아직 검토가 필요하다. | 예 | `662401a87425` |
