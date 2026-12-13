---
name: Microsoft Application Inspector
repo: https://github.com/microsoft/ApplicationInspector
license: MIT
kind: 보안 검사
verdict: 조건부로 쓴다
version_used: 1.10.5 (GitHub 릴리스 zip, SHA-256 확인)
last_used: 2026-12-13
sends_data_out: 아니오. 내 PC에서 규칙으로 코드를 훑는다
---

# Microsoft Application Inspector

## 한 줄 판단

받은 코드가 네트워크 접속, 생성형 AI 라이브러리, 클라우드 서비스를 쓰는지 꼬리표로 보고 싶을 때 쓴다. 꼬리표는 "밖으로 나갈 수 있다"는 단서이지 판정이 아니다.

## 쓸 때와 쓰지 말 때

- 쓸 때: 들일 도구의 데이터 외부 전송 여부를 사람이 판단하기 전에 읽을 곳을 좁힐 때. 외부 전송이 막힌 환경에서도 된다.
- 쓰지 말 때: .NET 10 런타임을 설치할 수 없는 PC. 꼬리표 하나로 "밖으로 보낸다"를 정하려 할 때.

## 사용 이력

| 날짜 | 프로젝트 | 무슨 일에 | 어떻게 | 결과 |
| --- | --- | --- | --- | --- |
| 2026-12-13 | ax-radar | v0.6 자동 확인과 `check-all`의 외부 전송 점검(`net.tags`) | `ApplicationInspector.CLI.exe analyze -s <받은 저장소> -f json -o <파일>`. `OS.Network.Connection.*`, `AI.Library.GenerativeAI`, `CloudServices.*` 꼬리표만 추림 | caveman 23초. 18장 전수에서 내장 점검(`netcheck`)과 함께 돌았다. 네트워크 꼬리표가 있으면 데이터 질문의 자동 "예"를 막는다 |

## 실제로 얻은 것

- 직접 쓴 내장 점검이 놓치는 형태(라이브러리 호출 계열)를 규칙 묶음으로 덧댔다. 밖으로 아무것도 보내지 않아 사내에서도 쓸 수 있다.

## 비효율과 한계

- .NET 10 런타임이 따로 필요하다(`winget install Microsoft.DotNet.Runtime.10`).
- 내려받은 실행 파일을 처음 돌릴 때 Claude Code의 자동 모드 검사기가 막았다. 사람이 승인한 뒤 돌렸다.
- 꼬리표는 파일 단위의 패턴 일치라 문서와 예제에서도 걸린다. 실제 전송 여부는 사람이 코드를 읽어야 한다. 오탐 비율은 재지 않았다.

## 다음에 쓸 때 요령

- 릴리스 zip의 SHA-256을 확인하고 사용자 프로그램 폴더에 풀어 PATH에 더한다.
- `-g`로 제외 경로(테스트, 문서)를 주면 소음이 준다. 실패해도 다른 점검을 막지 않게, 실패 때는 꼬리표 근거를 비워 둔다.
