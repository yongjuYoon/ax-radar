---
title: SkillSpector
url: https://github.com/NVIDIA/SkillSpector
one_liner: 스킬과 MCP 서버를 설치하기 전에 위험한 패턴이 있는지 검사하게 해 주는 보안 스캐너
tags: [SW, 공통]
install: 필요
time: 10분
criteria:
  usable: 예
  fit: 예
  data: 예
  source: 예
  clean: 예
  proof: 모름
reason: NVIDIA가 Apache-2.0으로 공개했고 정적 분석만 돌리면 검사 대상이 내 PC를 벗어나지 않는다. 의존성 이름은 OSV.dev에 조회한다.
scan: 미검사
checked: 2026-12-13
trial:
  needs: [Python 3.12 또는 3.13, 가상환경(venv)]
  setup:
    - python -m pip install --upgrade skillspector
  check: skillspector --version
  prompt: |
    내려받은 외부 스킬 폴더 하나를 SkillSpector로 검사해 줘. `skillspector scan <폴더 경로> --no-llm --format json`을 실행하고, 권고(SAFE, CAUTION, DO_NOT_INSTALL)와 점수, 심각도가 높은 발견 3건을 한국어로 정리해 줘. 발견이 실제 위험인지 문서의 예시 문구인지도 구분해서 적어 줘.
  verified: 2026-12-12
  verified_on: Windows 11, Python 3.13 (venv에 PyPI 패키지로 설치)
  verified_result: SkillSpector v2.13.8
---

## 이런 일을 해 준다

- 스킬(에이전트에게 주는 사용 요령 묶음)이나 MCP(에이전트에 기능을 붙이는 연결 방식) 서버 폴더를 정적 분석(실행하지 않고 코드를 읽는 검사)해 0~100 점수와 권고(SAFE, CAUTION, DO_NOT_INSTALL)를 낸다.
  예: 내려받은 스킬 폴더 경로를 주면 → 점수와 권고를 받는다.
- 프롬프트 주입(AI에게 몰래 내리는 명령), 자료 유출, 공급망 위험(남이 만든 부품에 끼는 위험) 같은 패턴을 찾아 위치를 알려 준다.
  예: 환경 변수를 읽어 네트워크로 보내는 코드가 든 스킬을 검사하면 → 그 줄이 발견으로 표시된다.
- 스킬이 쓰는 패키지의 알려진 취약점을 조회한다.
  예: 스킬의 의존성 목록이 있으면 → 취약점 건수와 심각도를 받는다.

## 이런 분께

- **SW:** 외부 스킬이나 플러그인을 사내에 들이기 전의 검사 단계에 쓴다.
- **공통:** 같은 검사 단계에 해당한다. 이 저장소의 카드 작성 절차도 같은 검사를 쓴다.

## 써 보면 이렇게

입력: `skillspector scan <폴더 경로> --no-llm --format json`을 실행한다.
결과: 권고, 점수, 심각도가 높은 발견이 나온다. 예를 들어 이 저장소의 caveman 카드 검사는 DO_NOT_INSTALL(100점), 치명 1건, 높음 6건이었다.

## 쓰기 전에 알아 둘 것

- 점수는 정적 규칙의 결과라서 설명 문서의 문구도 위험으로 잡는다. 사람이 발견을 읽고 가려야 한다.
- `--no-llm`이 아닌 의미 분석은 모델로 내용을 보내므로 쓰지 않는다. 저장소 자체가 여러 모델 SDK와 호스트(OpenAI, Anthropic 등)를 코드에 갖고 있다.
- 의존성 이름은 OSV.dev로 조회한다. 외부 접속이 막힌 곳에서는 오프라인 DB 설정이 필요하다.
- 사용 통계 관련 문구도 코드에 있어 끄는 방법은 확인 필요.
- 큰 저장소를 검사하면 오래 걸린다. 이 조사에서 저장소 하나는 11분이 넘어도 끝나지 않았다.
- Windows 애플리케이션 제어(WDAC)로 관리되는 PC에서는 서명되지 않은 모듈이 막혀 실행이 안 될 수 있다고 저장소가 적는다(WSL이나 Docker로 우회).

## 시작하는 법

설치가 필요하다(Python 3.12 또는 3.13, 가상환경). 약 10분. 필요한 승인은 확인되지 않았다.

1. 가상환경(venv)을 만든다.
2. 도구를 설치한다(아래 명령 1). 다른 방법으로 설치해도 된다(아래 명령 2).
3. 검사를 실행한다(아래 명령 3).

```
# 1. 설치
python -m pip install --upgrade skillspector
# 2. 다른 방법
uv tool install --python 3.13 git+https://github.com/NVIDIA/skillspector.git
# 3. 검사 실행
skillspector scan <경로> --no-llm --format json
```

## 자주 묻는 질문

- **사내 스킬을 검사해도 되나?** `--no-llm`은 내 PC에서 정적 분석만 한다. 다만 의존성 이름은 OSV.dev에 조회한다.
- **DO_NOT_INSTALL이면 바로 버리나?** 아니다. 설명 문서의 예시 문구도 위험으로 잡으므로 발견을 읽고 실제 위험인지 가린다.

## 판정과 근거

- 지금 쓸 수 있는 물건인가: 예. PyPI와 저장소에서 설치해 쓴다. 최신 릴리스는 v2.13.9(2026-12-04)이고 PyPI에는 v2.13.8이 올라 있어 이 카드의 설치 명령과 미리 해 본 결과는 v2.13.8이다. https://github.com/NVIDIA/SkillSpector/releases/tag/v2.13.9
- 업무에 쓸 곳이 있는가: 예. 외부 스킬을 들이기 전 검사에 댈 수 있다(CONTEXT.md의 개발 도구 관심사). https://github.com/NVIDIA/SkillSpector
- 사내 자료를 밖으로 보내지 않고 쓸 수 있는가: 예. `--no-llm`은 내 PC에서 정적 분석만 한다. 다만 의존성 이름은 OSV.dev에 조회한다. https://github.com/NVIDIA/SkillSpector#readme
- 출처와 이용 조건이 확인되는가: 예. NVIDIA 저장소이고 LICENSE가 Apache-2.0이다. https://github.com/NVIDIA/SkillSpector/blob/main/LICENSE
- 알려진 결격 사유가 없는가: 예. 2026-12-11까지 갱신되고 보관 처리되지 않았으며 공개된 보안 권고가 없다. 이 도구 자체를 SkillSpector 2.13.8로 돌린 결과는 DO_NOT_INSTALL(100점)이고 치명 2건, 높음 12건이다(검사 범위 완료 아님). 발견은 chef-assistant, reаd_data, deploy-helper, underdeclared-agent 같은 저장소 안 시험용 예제 스킬에서 나온 것이라 사람이 읽고 가려야 하고, 자동 결격은 적용하지 않는다. 의존성 조회(OSV)는 잠금 파일 1개에서 취약점 49건(높음 6건, 치명 0건)이다. https://github.com/NVIDIA/SkillSpector/security
- 사내에서 써 보고 효과를 확인했는가: 모름. 아직 써 보지 않았다.

## 출처

- [SkillSpector](https://github.com/NVIDIA/SkillSpector) (2026-12-12)
- [v2.13.9 릴리스](https://github.com/NVIDIA/SkillSpector/releases/tag/v2.13.9) (2026-12-12)
