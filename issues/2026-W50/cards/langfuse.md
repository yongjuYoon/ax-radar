---
title: Langfuse
url: https://langfuse.com/
one_liner: LLM 호출을 추적하고 평가하는 계측 도구. 자체 호스팅을 할 수 있다
tags: [SW, 공통]
install: 필요
time: 1시간
criteria:
  usable: 예
  fit: 예
  data: 예
  source: 예
  clean: 예
  proof: 모름
reason: 자체 호스팅하면 추적 내용이 내 서버에만 남는다. 핵심 부분은 MIT이고 공개된 보안 권고 4건이 모두 고쳐졌다. 사용 통계 전송은 끄는 설정이 있다.
scan: 미검사
checked: 2026-12-12
---

## 무엇인가

LLM 앱과 에이전트가 모델을 부른 기록(프롬프트, 응답, 비용, 지연)을 모아 보여 주고, 평가와 프롬프트 버전 관리까지 하는 오픈소스 플랫폼이다. OpenTelemetry 기반이다. 저장소 README는 클라우드판과 자체 호스팅을 모두 안내한다. 2026년 1월부터 ClickHouse에 속한 팀이 만든다고 적는다.

## 우리 일의 어디에

사내에서 LLM 앱이나 에이전트를 만드는 SW 직군이 호출 비용과 품질을 확인하는 데 쓴다. 에이전트 스킬의 버전을 관리하는 기능(베타)도 있다. 개발자가 아닌 직군이 바로 쓰는 도구는 아니다.

## 써 보려면

설치나 코딩 없이는 쓸 수 없다. 앱에 SDK를 붙이고 서버를 띄워야 한다. 서버는 `git clone` 후 `docker compose up`으로 한 대에서 띄울 수 있다고 공식 문서가 안내한다. Docker가 필요하고, 운영에는 Helm(쿠버네티스)을 권한다. 클라우드판 가입은 사내 자료가 밖으로 나가므로 맞지 않는다.

## 판정과 근거

- 지금 쓸 수 있는 물건인가: 예. 최신 릴리스 v4.98.0(2026-12-12 KST)이 나와 있다. https://github.com/langfuse/langfuse/releases/tag/v4.98.0
- 우리 업무에 쓸 곳이 있는가: 예. LLM 앱 개발과 운영의 비용, 품질 추적에 댈 수 있다(CONTEXT.md의 비용 관리 관심사). https://github.com/langfuse/langfuse
- 사내 자료를 밖으로 보내지 않고 쓸 수 있는가: 예. 자체 호스팅이면 추적 내용이 내 서버에 남는다. 사용 통계가 기본으로 PostHog(eu.posthog.com)로 나가므로 `TELEMETRY_ENABLED=false`로 꺼야 한다. 문서는 원본 추적과 프롬프트는 보내지 않는다고 적는다. https://langfuse.com/self-hosting/security/telemetry
- 출처와 이용 조건이 확인되는가: 예. LICENSE가 MIT이고, `ee/` 폴더 같은 일부는 별도 상용 라이선스다. 자체 호스팅 핵심 기능에는 지장이 없다고 읽히나 쓰려는 기능이 `ee/`인지는 확인 필요. https://github.com/langfuse/langfuse/blob/main/LICENSE
- 알려진 결격 사유가 없는가: 예. 2026-12-12에도 갱신되고 보관 처리되지 않았다. 공개된 보안 권고 4건(낮음 1, 중간 3)이 있고 모두 고쳐졌다고 표시된다. 스킬, 플러그인, MCP 서버가 아니다. https://github.com/langfuse/langfuse/security/advisories
- 우리 조직에서 써 보고 효과를 확인했는가: 모름. 아직 써 보지 않았다.

## 주의

- 이 PC에는 Docker가 없어 서버를 띄워 보지 못했다. 설치 시간과 필요한 사양은 확인 필요.
- 엔터프라이즈 자체 호스팅은 통계 전송을 끌 수 없다고 문서가 적는다.
- 추적에는 프롬프트와 응답이 통째로 쌓인다. 사내 자료를 넣는다면 서버 접근 권한을 따로 정해야 한다.

## 출처

- [Langfuse 저장소](https://github.com/langfuse/langfuse) (2026-12-12)
- [v4.98.0 릴리스](https://github.com/langfuse/langfuse/releases/tag/v4.98.0) (2026-12-12)
- [텔레메트리 문서](https://langfuse.com/self-hosting/security/telemetry) (2026-12-12)
- [LICENSE](https://github.com/langfuse/langfuse/blob/main/LICENSE) (2026-12-12)
