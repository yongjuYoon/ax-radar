---
name: SkillSpector
repo: https://github.com/NVIDIA/SkillSpector
license: Apache-2.0
kind: 보안 검사
verdict: 조건부로 쓴다
version_used: 2.13.8 (PyPI. 같은 날 GitHub 최신은 2.13.9)
last_used: 2026-12-13
sends_data_out: 설정에 따라. 정적 분석(--no-llm)만 돌려도 의존성 이름을 OSV.dev에 조회한다. LLM 분석을 켜면 검사 대상 내용이 모델 제공자로 간다
---

# SkillSpector

## 한 줄 판단

남이 만든 스킬이나 플러그인을 들이기 전에 "어디를 읽어 봐야 하는지" 목록을 뽑는 용도로는 쓴다. 정적 분석의 점수와 권고를 그대로 판정으로 쓰지는 않는다.

## 쓸 때와 쓰지 말 때

- 쓸 때: 처음 보는 스킬, 플러그인, MCP 서버를 설치하기 전. 파일이 많아 사람이 다 읽기 어려울 때 읽을 곳을 좁히는 용도.
- 쓰지 말 때: 점수 하나로 설치 여부를 정하려 할 때. 외부 전송이 막힌 환경(OSV.dev 조회가 나간다. 오프라인 DB 설정이 따로 필요하다). 스킬 묶음이나 프레임워크 전체를 한 번에 판정하려 할 때(아래 결과 참고).

## 사용 이력

| 날짜 | 프로젝트 | 무슨 일에 | 어떻게 | 결과 |
| --- | --- | --- | --- | --- |
| 2026-12-11 | ax-radar | 조직 안에서 의무로 쓰려는 Superpowers 7.0.2 플러그인 검사 | `skillspector scan <플러그인 폴더> --recursive --no-llm --format json > report.json` | 점수 100, CRITICAL, DO_NOT_INSTALL. 지적 196건(HIGH 73, MEDIUM 120, LOW 3). 검사 범위 87.2%(부분), 104초 |
| 2026-12-12 | ax-radar | 카드에 올릴 스킬 저장소 둘(mattpocock/skills, AI-DLC) 검사 | `pip install skillspector`(PyPI v2.13.8)로 임시 가상 환경에 설치, `--no-llm` 정적 검사 | mattpocock/skills: DO_NOT_INSTALL, 100점, 발견 49건. CRITICAL 1건은 개발용 package-lock의 cross-spawn이고 HIGH 대부분은 문서 문구에 걸린 것이라 판정 근거로는 약했다(카드의 clean은 모름으로 둠). AI-DLC: 11분 넘게 끝나지 않아 멈췄고 결과 없음 |
| 2026-12-12 | ax-radar | v0.5.1 운영자 화면 자동 확인에 넣을지 재 봄(일반 코드 저장소와 스킬형 저장소) | `skillspector scan <src> --no-llm --format json`(stdout으로 받음, Windows에서 `--output`은 거절됨). `--exclude`는 스킬 폴더 하나에만 된다 | CodeGraph(MCP 도구, 2,467개 파일): 900초 제한에 두 번 걸림. 문서와 테스트를 뺀 사본(817개): 792초, 범위 4.7%(부분), HIGH 668건(대부분 일반 코드에 걸린 것). caveman(루트에 skills/, 1,950개): 1,092초, 범위 6.5%(부분), DO_NOT_INSTALL. 큰 저장소에서는 판정 근거가 되지 못해, 자동 확인은 끝까지 한 검사(완료 또는 범위 80% 이상)만 센다 |
| 2026-12-13 | ax-radar | v0.6 경량화(스킬 폴더만 검사)와 GitHub 카드 18장 전수 조사(`check-all`) | `uv tool install skillspector==2.13.8`로 PC에 설치. SKILL.md가 든 폴더의 부모마다 `skillspector scan <폴더> --recursive --no-llm --format json`을 돌려 합침 | caveman: 스킬 폴더만 23초, 범위 86.4%(저장소 전체는 1,092초, 6.5%). 18장 전수가 토큰 없이 돌았다. 오탐으로 3장(caveman, hangeul-gosu, mattpocock-skills)이 연구에서 보류로 떨어져 되돌렸다: 환경 변수의 키로 API를 부르는 코드, `dict(os.environ)` 전달, `~/.claude/settings.json`을 언급하는 문서, "always answer" 문구. 같은 지적이 두 번 세어지는 것도 있었다. 이후 지적은 자동 결격에 쓰지 않고 사람이 읽을 목록(`scan.top`)으로만 쓴다 |

## 실제로 얻은 것

- 파일 237개 가운데 에이전트가 실제로 읽는 폴더(skills, hooks)의 지적 41건으로 읽을 곳이 좁혀졌다. 에이전트 설정 폴더를 언급하는 곳, `rm`을 돌리는 스크립트, 외부 모델을 고르는 곳이 한 목록으로 나왔다.
- 실행 스크립트와 훅이 들어 있다는 사실, 플러그인이 여러 하네스용 설치 파일을 함께 들고 있다는 사실을 바로 알 수 있었다.
- JSON 보고서에 파일, 줄, 코드 조각, 신뢰도가 있어 후처리하기 쉽다.

## 비효율과 한계

- **정적 분석의 결론이 쓸 수 없었다.** 널리 쓰이는 플러그인이 "설치 금지, 100점"으로 나왔다. skills 폴더의 HIGH 21건을 읽어 보니 모두 문서 글이나 예시 코드가 패턴에 걸린 것이었다(스킬을 고치는 법을 설명한 문서가 "자기 수정"으로, 디버깅 예시의 키체인 명령이 "자격 증명 접근"으로, 이슈 양식의 HTML 주석이 "숨은 지시"로). 다만 이것은 조각을 읽은 판단이고 전체 감사는 아니다.
- 지적의 3분의 2가 tests, docs 같은 실행되지 않는 폴더에서 나왔다. 폴더를 가려 주지 않으면 소음이 크다.
- `--recursive`를 줬지만 하위 스킬을 찾지 못해 플러그인 전체를 스킬 하나로 검사했다.
- 일부 정적 분석기가 "degraded"로 끝나 검사 범위가 87%였다. 이유는 보고서만으로는 알 수 없었다.
- Windows에서 `--output 파일`이 동작하지 않는다("Safe file output is unsupported on this platform"). 표준 출력을 파일로 돌려야 한다.
- 설치가 무겁다. 패키지 79개, 284MB. Python 3.12나 3.13이 필요하다.
- LLM 분석을 켜면 오탐이 줄 것으로 보이지만 써 보지 않았다. 검사 대상 내용이 모델 제공자로 나가므로 외부 전송이 막힌 곳에서는 쓸 수 없다.

## 다음에 쓸 때 요령

- 스킬이 든 저장소는 SKILL.md가 있는 폴더의 부모만 `--recursive`로 검사한다. 저장소 전체를 넣지 않는다. 이 도구는 .gitignore를 따르지 않는다.
- 자동 판정에 쓰지 않는다. 지적은 위치와 함께 사람이 읽을 목록으로만 쓴다.

- 별도 가상 환경에 설치한다(`python -m venv` 뒤 `pip install skillspector`). 프로젝트 환경에 섞지 않는다.
- 플러그인 전체가 아니라 에이전트가 읽는 폴더(skills, hooks, scripts)만 검사한다.
- 파일이 천 개를 넘는 저장소는 30분 안에 범위 10%도 넘지 못했다. 결과의 `analysis_completeness`를 먼저 보고, 부분 검사는 판정 근거로 쓰지 않는다.
- 결과는 `location.file`의 폴더별로 묶고 HIGH만 추려 사람이 읽는다. 점수는 참고만 한다.
- Windows에서는 `--format json > report.json`으로 받는다. 보고서를 요약하는 스크립트는 `sys.stdout.reconfigure(encoding="utf-8")`를 넣는다(콘솔 기본 인코딩 cp949에서 출력 오류가 났다).
