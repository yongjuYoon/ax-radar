# AX 레이더

공개 소스의 AI 도구와 사례를 매일 모은다. 에이전트가 분류하고, 사람이 판정해 주간 카드와 판정표로 남긴다.

## 흐름

```mermaid
flowchart LR
    A["수집<br/>(매일, 코드)"] --> B["분류<br/>(주 1회, 에이전트)"]
    B --> C[후보]
    C --> D["카드<br/>(에이전트 초안, 사람 편집)"]
    D --> E["판정<br/>(사람)"]
    E --> F[판정표]
```

## 빠른 시작

1. Python 3.11 이상을 준비하고 `pip install -e ".[dev]"`로 설치한다.
2. `ax-radar collect`로 항목을 모은다.
3. 에이전트에게 "skills/radar-triage/SKILL.md를 따라 이번 주 항목을 분류해 줘"라고 시킨다.
4. `ax-radar issue`로 주간 후보 목록을 만든다.
5. 후보 중 고른 것의 카드를 쓴다. `skills/radar-card/SKILL.md`를 따른다.
6. `radar.yaml`을 고치고 `ax-radar render`로 판정표를 만든다.

## 명령

| 명령 | 하는 일 | 주요 옵션 |
| --- | --- | --- |
| `ax-radar collect` | 소스에서 새 항목을 모은다 | |
| `ax-radar inbox` | 분류하지 않은 항목을 JSON으로 낸다 | `--limit`(기본 50), `--out` |
| `ax-radar triage-apply` | 분류 JSON을 검증하고 저장한다 | 인자: 분류 JSON 파일 |
| `ax-radar issue` | 주간 이슈 README를 만든다 | `--week`(YYYY-Www), `--top`(기본 10) |
| `ax-radar render` | `radar.yaml`로 `RADAR.md`를 만든다 | |

모든 명령은 `--root`로 저장소 루트를 받는다. 기본은 현재 폴더다. `--root`는 하위 명령 앞에 쓴다(`ax-radar --root DIR collect`). `--out FILE`과 `triage-apply`의 파일 경로는 `--root`가 아니라 현재 폴더 기준이다.

## 주간 운영

| 주기 | 할 일 | 맡는 쪽 |
| --- | --- | --- |
| 매일 | 수집 | 자동 |
| 주 1회 | 분류와 후보 만들기 | 에이전트 |
| 주 1회 | 카드 3~5건 | 에이전트가 초안을 쓰고 사람이 고친다 |
| 주 1회 | 판정과 판정표 | 사람 |
| 월 1회 | 시연 | 사람 |

판정표의 현재 상태는 [RADAR.md](RADAR.md)에 있다.

## 파일 구조

```
ax_radar/            vocab.py  store.py  collect.py  render.py  triage.py  issue.py  cli.py  __main__.py
tests/               fixtures/ 포함
skills/              radar-triage/SKILL.md  radar-card/SKILL.md  radar-card/card-template.md
CONTEXT.md           조직 맥락 (분류와 카드 작성 때 에이전트가 읽는다)
sources.yaml         수집 소스와 키워드
radar.yaml           판정 목록 (사람이 관리)
RADAR.md             판정표 (render가 생성)
data/                items.jsonl  triage.jsonl  runs.jsonl
issues/<주차>/        README.md  cards/<slug>.md
.github/workflows/   ci.yml  collect.yml
AGENTS.md  CLAUDE.md  README.md  pyproject.toml
```

## 설정

- `sources.yaml`: 수집 소스. `type`은 `feed`, `github_releases`, `github_search` 셋이다. `filter: false`는 키워드 거름을 끈다. `keywords`는 거름에 쓰는 단어이고, `max_age_days`보다 오래된 항목은 버린다.
- `radar.yaml`: 판정 목록. 필드는 `name`, `url`, `what`, `verdict`, `reason`, `tags`, `checked`, 선택 `issue`이다. `verdict`는 채택, 시범, 연구, 참고, 보류 중 하나이고 `tags`는 기구, 공정, 설비, 로봇, SW, 공통 중에서 고른다.
- `CONTEXT.md`: 조직 맥락. 분류와 카드 작성 때 에이전트가 읽는다.
- 값 목록을 바꾸려면 `ax_radar/vocab.py`를 고친다.

## 자동 수집

`.github/workflows/collect.yml`이 매일 21:17 UTC(06:17 KST)에 돌고 `data/`를 커밋한다. Actions 탭에서 수동으로 실행할 수도 있다. 실패한 소스는 `data/runs.jsonl`의 `failed`에 남는다. 처음 며칠은 이 기록을 보고 죽은 소스를 정리한다. 워크플로가 매일 `data/`를 커밋하므로 로컬에서 `ax-radar collect`나 `ax-radar triage-apply`를 돌리기 전에 `git pull`을 먼저 한다. 워크플로가 매일 수집하므로 로컬 `collect`는 선택이다.

## 소스 확인 상태

2026-12-11 첫 실제 수집에서 소스 26개(피드 16개, GitHub 릴리스 6개, GitHub 검색 4개)가 모두 응답했다. 그 뒤의 상태는 `data/runs.jsonl`의 `failed`로 확인한다.

Windows에서 `CERTIFICATE_VERIFY_FAILED`로 실패하는 소스가 있으면 그 주소를 브라우저로 한 번 열고 다시 돌린다. Windows는 루트 인증서를 처음 쓸 때 내려받는데 Python은 그 과정을 시작하지 못한다.

## 스킬을 에이전트에 연결하기

스킬은 `skills/`에 있고 `AGENTS.md`가 가리킨다. 쓰는 도구가 스킬 폴더를 자동으로 찾게 하려면 그 도구의 스킬 위치에 두 폴더를 복사한다. 위치는 도구마다 다르므로 각 도구의 문서를 확인한다.

## 주의

- 공개 소스만 모은다. 원문은 300자 이내 발췌와 링크만 남긴다.
- 별 수는 부풀릴 수 있다. 새 저장소는 검사와 판정을 거친 뒤에만 쓴다.
- 판정은 사람이 한다.
- `radar.yaml`의 12건은 0호 초안이다.

## 하지 않는 것

웹 화면, LLM API 직접 호출, 메신저 발송, 개인 단위 계측, 자동 설치.

## 만든 방법

aidlc.sh 추천기에서 고른 Superpowers 워크플로(설계, 계획, 서브에이전트 구현, 리뷰)로 만들었다. 설계는 `docs/superpowers/specs/2026-12-11-ax-radar-design.md`, 계획은 `docs/superpowers/plans/2026-12-11-ax-radar-mvp.md`에 있다.
