# AX 레이더 설계

- 날짜: 2026-12-11
- 상태: 확정 (사람 승인 게이트 생략, 아래 "진행 방식" 참고)
- 워크플로: Superpowers v7.0.2 (brainstorming → writing-plans → subagent-driven-development)

## 의도

제조·생산기술 조직의 구성원이 최신 AI 도구와 사례를 따로 찾아다니지 않아도 되게 한다.
공개 소스에서 새 항목을 매일 모으는 일은 코드가 하고, 요약·분류·카드 작성은 코딩 에이전트가
스킬로 하며, 사람은 판정에만 시간을 쓴다. 결과는 주간 카드와 판정표(레이더)로 남는다.

## 목표

1. `collect`: 공개 소스(RSS/Atom 피드, GitHub 릴리스, GitHub 저장소 검색)에서 항목을 모아 새 항목만 저장한다. LLM을 쓰지 않는다.
2. `inbox`: 아직 분류하지 않은 항목을 에이전트가 읽을 JSON으로 내준다.
3. `triage-apply`: 에이전트가 만든 분류 결과를 검증해 저장한다.
4. `issue`: 주차별 폴더에 카드 목록과 후보 표를 만든다.
5. `render`: 판정 목록(`radar.yaml`)을 `RADAR.md`로 만든다.
6. 스킬 2개(`radar-triage`, `radar-card`)와 카드 양식으로 에이전트가 주간 작업을 수행한다.
7. GitHub Actions로 수집을 매일 돌리고, 푸시마다 테스트를 돌린다.
8. 시드: 접속을 확인한 공개 소스 목록, 판정 12건(0호).

## 비목표

- 웹 화면, 대시보드, 서버형 DB
- 파이썬 코드에서 LLM API를 직접 호출하는 기능
- 메신저·메일 발송 (배포 채널이 정해지지 않았다)
- 열람 수 같은 개인 단위 계측, 토큰 사용량 기록
- 수집한 도구의 자동 설치나 실행, SkillSpector 래퍼

## 하지 말 것

- 사내 자료나 비공개 자료를 수집 대상에 넣지 않는다.
- 비밀값(토큰, 키)을 저장소에 남기지 않는다. 토큰은 발급한 호스트 밖으로 보내지 않는다.
- 원문을 길게 옮겨 싣지 않는다. 300자 이내 발췌와 링크만 싣는다.
- 개인 순위를 만들지 않는다.

## 제약

- Python 3.11 이상. 런타임 의존성은 `feedparser`, `PyYAML` 둘뿐이다. 테스트는 `pytest`.
- 테스트는 네트워크를 쓰지 않는다. 네트워크 호출은 주입 가능한 `fetch` 함수 뒤에 둔다.
- 상태는 모두 git으로 추적할 수 있는 텍스트 파일(JSONL, YAML, Markdown)에 둔다.
- 파일은 UTF-8, 줄바꿈 LF로 읽고 쓴다. Windows(cp949)에서도 같은 결과가 나와야 한다.
- 사람이 읽는 출력과 문서는 한국어, 식별자와 코드는 영어.
- 명령은 여러 번 실행해도 결과가 같아야 한다(중복 저장 금지).
- 저장소는 공개 저장소다. 소속, 내부 정보, 개인 이메일을 넣지 않는다.

## 접근 방식

| 안 | 내용 | 장점 | 단점 |
| --- | --- | --- | --- |
| A | 파이썬 CLI가 LLM API를 직접 호출 | 완전 자동 | 키 관리와 비용 통제를 코드가 떠안는다. 에이전트마다 다시 만들어야 한다 |
| **B (선택)** | 결정적 파이썬 CLI + Agent Skills | 키가 필요 없다. Claude Code, Codex 등에서 같은 스킬을 쓴다. 수집과 집계를 코드가 해서 토큰이 적게 든다 | 분류와 카드는 에이전트를 실행해야 진행된다 |
| C | 코드 없이 스킬만으로 매번 웹을 읽음 | 가장 단순 | 결과가 매번 달라지고 토큰이 많이 들며 테스트할 수 없다 |

B를 고른 이유: 수집은 테스트 가능한 코드로 고정하고, 언어 작업만 에이전트에 맡기는 것이
비용과 재현성 모두에서 유리하다.

## 구조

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

### 데이터

- 항목(`data/items.jsonl`): `id`(정규화한 URL의 sha1 앞 12자), `source`, `title`, `url`, `published`(YYYY-MM-DD 또는 null), `summary`(HTML을 벗긴 300자 이내), `collected_at`(UTC).
- 분류(`data/triage.jsonl`): `id`, `summary_ko`, `kind`(도구/스킬/사례/기능/연구), `tags`(기구/공정/설비/로봇/SW/공통), `relevance`(0~5), `reason`, `installable`, 선택 `model`, `triaged_at`.
- 실행 기록(`data/runs.jsonl`): `ts`, `cmd`와 건수.
- 판정(`radar.yaml`): `name`, `url`, `what`, `verdict`(채택/시범/연구/참고/보류), `reason`, `tags`, `checked`, 선택 `issue`.
- 카드(`issues/<주차>/cards/<slug>.md`): 머리말(`title`, `url`, `one_liner`, `tags`, `verdict`, `status`, `scan`, `checked`)과 본문 여섯 항목(무엇인가, 우리 일의 어디에, 써 보려면, 판정과 근거, 주의, 출처).

### 수집 규칙

- 소스 종류는 `feed`(RSS/Atom), `github_releases`(GitHub API로 받는 정식 릴리스. 프리릴리스와 초안은 건너뛴다), `github_search` 셋이다.
- 소스 하나가 실패해도 나머지는 계속 모은다. 모든 소스가 실패했을 때만 종료 코드 1.
- 게시일이 14일보다 오래된 항목은 버린다. 게시일이 없으면 받는다.
- 키워드 거름: 소스에 `filter: false`가 없으면 제목+요약에 키워드가 하나라도 단어 첫머리에서 일치해야 한다.
- 중복 판단: URL에서 fragment, `utm_*` 파라미터, 끝 슬래시를 뗀 뒤의 id 기준.
- `github_search`는 검색어 뒤에 `created:>기준일`을 붙여 새 저장소만 찾는다.
- 환경 변수 `GITHUB_TOKEN`이 있으면 `api.github.com` 요청에만 인증 헤더로 붙인다.

### 판정과 사람의 역할

- 분류(요약, 직군 표시, 관련도)는 에이전트가 한다.
- 판정은 사람이 한다. 에이전트는 카드에 잠정 판정(`status: 잠정`)을 제안할 수 있고, `radar.yaml`에는 사람이 확정한 것만 올린다.
- 설치형 도구와 스킬은 SkillSpector가 깔려 있으면 검사해 결과를 카드의 `scan`에 적는다. 없으면 `미검사`로 적는다.
- `checked`가 180일을 넘긴 판정은 판정표에 "재확인 필요"로 표시한다.

## 검토 중점

스펙이 함의하지만 놓치기 쉬운 입력과 실패 양상이다. 계획에서 각 항목을 테스트로 고정한다.

1. 날짜가 없거나 HTML이 섞인 피드 항목 → 항목은 저장되고 `published`는 null, 요약은 태그 없이 300자 이내다.
2. 소스 하나가 죽었거나 피드 대신 HTML 오류 페이지를 돌려줌 → 그 소스만 실패로 보고되고 나머지는 수집된다.
3. `GITHUB_TOKEN`이 설정된 환경 → 토큰은 `api.github.com` 요청에만 붙고 다른 호스트로는 가지 않는다.
4. 분류 파일의 일부 기록만 잘못됨 → 파일 전체를 거부하고 아무것도 쓰지 않는다.
5. Windows(cp949) 콘솔이나 리다이렉트에서 한글·이모지가 든 항목을 출력 → 죽지 않고 UTF-8로 온전히 나온다.

## 빌더 체크에서 나온 질문과 결정

설계 문서를 처음 보는 서브에이전트에게 계획을 세우기 전에 물을 것을 받았다(1회). 질문과 결정은 다음과 같다.

| 질문 | 결정 |
| --- | --- |
| 시드 소스 목록과 `sources.yaml` 형식 | 진행자가 접속을 확인한 목록을 `sources.yaml`로 직접 써서 넘긴다. 형식은 계획의 Task 1에 적는다 |
| 시드 판정 12건의 내용 | 앞서 검토한 도구 12건의 판정을 0호 초안으로 넣는다. 진행자가 `radar.yaml`로 직접 써서 넘긴다. 운영자가 고쳐 쓰는 출발점이다 |
| 명령 인자, 입출력 형식, 표 모양 | 계획의 각 Task에 시그니처와 기대 출력을 테스트 코드로 적는다 |
| `issue`의 후보 기준과 카드 작성 주체 | 후보는 그 주에 분류한 기록 중 관련도 3 이상, 높은 순 10건. 카드 파일은 `radar-card` 스킬이 쓰고, `issue`는 목록만 다시 만든다 |
| 푸시 | 계획 밖이다. 진행자가 마지막에 수행한다 |
| 수집 주기와 커밋 | 매일 21:17 UTC(06:17 KST). 워크플로가 `data/`를 커밋한다. `GITHUB_TOKEN`으로 한 푸시는 다른 워크플로를 깨우지 않으므로 반복 실행이 없다 |
| 실행 기록 필드와 기준 시각 | `collect`는 소스 수, 실패한 소스 이름, 가져온 건수, 새 건수를 남긴다. 시각은 주입할 수 있다. `collected_at`과 `ts`는 UTC, `triaged_at`과 주차는 실행한 곳의 날짜를 쓴다 |

## 구현자에게 맡기는 것

- 함수 내부 구현, 도움말 문구, 스킬과 README의 문장.
- 계획에 적힌 시그니처, 출력 문구, 파일 경로, 값 목록은 그대로 따른다.

## 진행 방식

사용자가 질문 없이 끝까지 진행하라고 지시했으므로 설계 승인 게이트는 생략한다.
결정이 필요한 곳은 진행자가 정하고 실행 원장(ledger)에 `Ruling:`으로 남긴다.
원격 저장소 푸시는 사용자가 요청한 작업이므로 마지막 단계에서 수행한다.
