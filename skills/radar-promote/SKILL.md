---
name: radar-promote
description: Use when the operator page's 자동 확인 hands you one research-verdict card to check against its remaining questions, so the card's answers can be raised from 모름 to 예 or 아니오 with first-party evidence.
---

# radar-promote

## 개요

운영자 화면(`ax-radar admin`)의 "자동 확인"이 운영자의 에이전트에게 연구 판정 카드 한 장을 맡길 때 따르는 순서다. 목표는 그 카드에서 `모름`인 질문을 1차 출처로 확인해 답을 `예`나 `아니오`로 바꾸는 것이다. 판정은 에이전트가 정하지 않는다. `ax-radar judge`가 카드의 답에서 계산한다.

## 받는 것

지시 글(표준 입력)에 다음이 있다.

- 이 스킬을 읽으라는 말
- 카드 경로(`issues/<주차>/cards/<slug>.md`)
- 단계 기록 경로(`admin-runs/<작업 id>/steps.json`)
- 구역(`public` 또는 `internal`)과 그 구역의 규칙
- 남은 질문과 질문마다 확인할 일

## 순서

1. `CONTEXT.md`와 카드를 읽는다. 카드의 `criteria`에서 `모름`인 질문이 남은 질문이다.
2. 남은 질문마다 아래 "질문별 확인할 일"대로 확인한다. 1차 출처(공식 저장소, 공식 문서, 공식 블로그, 릴리스)만 근거로 쓴다. 사내 데이터(파일, 키, 토큰, 내부 정보)를 밖으로 보내지 않는다. 공개 자료를 읽으러 웹에 접속하는 것은 된다(화면이 막는 것이 아니라 이 지시를 따르는 것이다). 검색어와 주소에 사내 데이터를 넣지 않는다. 확인하지 못한 질문은 `모름`으로 둔다.
3. 확인한 질문만 그 카드의 `criteria`에서 `예`나 `아니오`로 바꾸고, "판정과 근거"의 그 질문 줄에 근거와 출처를 적는다. 확인하지 못한 질문은 `모름`으로 두고 "확인 필요"로 적는다.
4. 단계마다 결과를 `admin-runs/<작업 id>/steps.json`에 쓴다. 형식은 다음 JSON 목록이다. `result`는 `통과`, `실패`, `확인 못함` 셋 가운데 하나다.

```json
[{"step": "질문 3 data", "result": "통과", "note": "문서에 외부 전송 설정이 없다(저장소 README)"}]
```

   - `통과`: 확인했고 답이 `예`로 바뀌었다.
   - `실패`: 확인했고 답이 `아니오`다(결격 사유를 찾았다).
   - `확인 못함`: 근거를 찾지 못했다. 답은 `모름`으로 남는다.

## 질문별 확인할 일

운영자 화면이 보이는 글과 같다(`ax_radar/rubric.py`의 `CHECK_TODO`).

| 질문 | 확인할 일 |
| --- | --- |
| 1 usable | 1차 출처에서 지금 내려받거나 접속할 수 있는지 본다 |
| 2 fit | CONTEXT.md의 직군 업무 가운데 쓸 곳 하나를 구체적으로 적는다 |
| 3 data | 설정과 문서에서 자료가 어디로 가는지 본다. 기본으로 켜진 사용 통계와 원격 호출을 찾는다 |
| 4 source | 만든 곳과 라이선스 파일을 1차 출처에서 확인한다 |
| 5 clean | 최근 1년 안의 갱신, 보관 여부, 공개 보안 권고, 스킬·플러그인·MCP면 보안 검사 결과를 본다 |
| 6 proof | 작은 업무 하나에 써 보고 결과를 적는다 |

질문 6은 사람이 써 보고 정한다. 에이전트는 `proof`를 바꾸지 않는다.

## 자동 확인 규칙(에이전트 없이)

`--agent`는 선택이다. 주지 않으면 운영자 화면의 "자동 확인(규칙)" 단추가 `rules/promote.yaml`의 규칙으로 `모름`인 답만 정한다. 이 스킬은 `--agent`를 줬을 때의 순서이고, 아래는 두 길이 같이 쓰는 규칙 파일과 근거 파일이다.

규칙 파일 `rules/promote.yaml`은 `version`(지금 v1.3)과 `rules` 목록이다. 규칙의 필드는 다음과 같다.

| 필드 | 뜻 |
| --- | --- |
| `id` | 규칙 이름(겹치지 않게) |
| `question` | 답을 정할 질문(`usable`, `fit`, `data`, `source`, `clean`. `proof`는 정할 수 없다) |
| `answer` | `예` 또는 `아니오` |
| `when` | 조건 목록. 항목마다 `field`, `op`, `value`. 모두 맞아야 한다 |
| `reason` | 결과 화면에 보일 이유 |
| `missing` | 근거가 모자랄 때 보일 안내(선택) |

- 연산(`op`)은 `exists`, `eq`, `ne`, `gt`, `lt`, `within_days`, `older_than_days`, `in`, `matches`다. 필드가 없으면 그 조건은 맞지 않는다(`exists`만 예외).
- 질문마다 위에서부터 보고 첫 번째로 맞는 규칙이 답을 정한다. 지금 `모름`인 답만 바뀌고 `proof`와 이미 정해진 답은 바뀌지 않는다.
- 예(줄 하나): `{field: scan.code_high, op: gt, value: 0}`. 필드는 `repo.license`, `repo.last_commit`, `scan.code_high`, `operator.archived`, `card.trial.verified`처럼 근거 파일의 절 이름과 항목 이름을 점으로 잇는다.
- 규칙을 고치면 파일을 읽을 때 검사하고, 오류가 있으면 운영자 화면이 자동 확인 단추를 끄고 오류를 보인다.

규칙은 근거 파일 `issues/<주차>/evidence/<slug>.yaml`을 본다. 절은 다섯이다. `operator` 밖의 넷은 자동 확인과 `ax-radar check-all`이 다시 모을 때마다 통째로 바뀐다.

- `repo`: 받은 저장소에서 읽은 `license`, `last_commit`, `collected`, `repo.kind`(`marketplace`, `plugin`, `skills`, `none`), `repo.skills`(`SKILL.md` 수).
- `scan`: SkillSpector 결과. `applies`(보안 검사가 필요한가), `complete`(끝까지 했는가), `coverage`(검사 범위 %), `code_critical`, `code_high`, `recommendation`, `top`(CRITICAL, HIGH 지적 최대 8줄) 등. 같은 지적은 한 번만 센다. SkillSpector 지적은 정적 검사의 오탐일 수 있어 자동으로 `clean`을 `아니오`로 만들지 않는다. 지적이 있으면 `clean`은 `모름`으로 남고, 사람이 `scan.top`을 읽고 판단한다.
- `deps`: OSV-Scanner 결과. `applies`(lockfile이 있으면 `예`), `lockfiles`, `vulns`, `high`, `critical`, `runtime_critical`(실행에 쓰는 의존성의 9.0 이상), `unscored`(실행에 쓰는 의존성에서 점수가 없는 취약점 묶음 수), `top`.
- `net`: 내장 점검과 Application Inspector 결과. `checked`, `files`, `telemetry`, `model_hosts`, `model_sdks`, `hosts`, `opt_out`, `signals`(telemetry, model_hosts, model_sdks, hosts 수의 합), `truncated`, `doc_mentions`(문서에만 나온 이름, 신호가 아니다. `SKILL.md`, `commands/`·`agents/`·`hooks/`·`prompts/`의 마크다운, `SKILL.md`가 있는 폴더의 마크다운은 문서가 아니라 코드로 센다), `tags`.
- `repo`의 자동 메타: `archived`(예/아니오), `advisories`(없음/있음), `advisories_open`, `meta_source`, `meta_date`. 읽지 못하면 `meta_error`만 남는다. 규칙의 `check.archived`, `check.advisories`는 운영자 값이 있으면 그 값, 없으면 이 값이다.
- `operator`: 운영자가 화면에서 적은 값. `archived`, `advisories`, `data_out`, `source_link`, `scan_reviewed`(보안 검토(사람): 예/아니오), `scan_review_note`와 다른 곳에서 한 보안 검사 결과 `scan_tool`, `scan_date`, `scan_recommendation`, `scan_code_critical`, `scan_code_high`.

`scan.applies`는 받은 저장소에 `SKILL.md` 폴더가 있거나, 루트에 `skills/`나 `.claude-plugin/plugin.json`이 있거나, 카드의 제목, 요약, 태그에 MCP, 스킬(skill), 플러그인(plugin)이 있거나, 카드의 `install`이 `필요`이면 `예`다. SkillSpector는 `SKILL.md` 폴더만 `--no-llm`으로 검사하고(부모 폴더마다 `--recursive`, 결과는 합친다), 시간 제한은 1800초다. `SKILL.md` 폴더 없이 카드만 해당하면 검사를 건너뛰고 `clean`은 `모름`으로 남는다. SkillSpector가 상태를 `complete`로 알리거나 검사 범위가 80% 이상이면 `scan.complete`가 `예`이고, 그 밖의 부분 검사는 `아니오`라서 지적 수를 세지 않는다(규칙이 `scan.complete = 예`를 요구한다). SkillSpector 지적이 있으면 `clean`은 `모름`으로 남는다. 사람이 `scan.top`을 읽고 근거 폼의 '보안 검토(사람)'에 `예`(문제없다) 또는 `아니오`(실제 문제다)를 적으면 `clean-ok-reviewed`(`scan.complete: 예` 필요, 저장소 형태가 `none`이면 `clean-ok-reviewed-none`)나 `clean-reviewed-bad`가 답을 정한다. 사람이 검토한 규칙은 의존성을 따지지 않는다. 부분 검사일 때는 운영자가 다른 곳에서 끝까지 한 검사 결과를 `operator.scan_*`에 적을 수 있다. 저장소 안(예: `.venv`)에 설치한 도구와 git은 쓰지 않는다(`uv tool install skillspector`처럼 저장소 밖에 설치한다).

v1.3의 바뀐 점: `clean-ok-reviewed-partial`이 `clean-ok-reviewed` 바로 뒤에 더해졌다. 보안 검사를 끝까지 하지 못했어도(`scan.complete: 아니오`) 사람이 검사기가 다 보지 못한 파일(`scan.partial_files`, 최대 10개)과 지적을 읽고 `scan_reviewed: 예`를 적으면, 최근 1년 안의 커밋과 `check.archived: 아니오`, `check.advisories: 없음`을 함께 보고 `clean`을 `예`로 한다(의존성은 따지지 않는다). 검사 범위(`scan.coverage`)는 스킬별 값을 구성 요소 수로 가중 평균한 값이다. 부분 검사의 할 일은 검사기가 다 보지 못한 파일을 먼저 읽는 것이고, 다른 곳에서 한 보안 검사를 적는 길은 그다음이다. 단계 결과 글자는 끝낸 단계가 `실행함`, 일부만 본 보안 검사가 `일부만 검사함`이다(옛 기록의 `통과`는 `실행함`으로 보인다).
v1.2의 바뀐 점: `clean` 규칙이 `check.archived`, `check.advisories`를 본다(사람이 적은 값이 이긴다). `repo.kind`가 `none`인 저장소는 `scan_reviewed: 예`로 `clean-ok-reviewed-none`이 맞는다. 사람이 읽지 않은 자동 `clean-ok-*` 규칙은 모두 `check.advisories: 없음`과 안전한 의존성(`deps.applies: 아니오`, 또는 `-auto`판의 `runtime_critical: 0`과 `unscored: 0`)을 함께 요구한다. 사람이 검토한 규칙(`clean-ok-reviewed*`)은 의존성을 따지지 않는다. GitHub 읽기는 로그인 없이 시간당 60번이라 한도에 걸리면 그 실행에서는 더 읽지 않는다(`repo.meta_error`). 보안 공지는 첫 100건만 읽는다. 실행 의존성에서 `site`, `website`, `www`, `doc(s)`, `documentation`, `demo(s)`, `playground`, `sample(s)`, `__tests__`, `e2e` 폴더의 lockfile도 뺀다. 홈페이지 폴더(`website`, `www`, `site`)에 진짜 앱이 들어 있는 저장소는 그 의존성이 실행 의존성 수에서 빠지니, 그런 저장소는 사람이 의존성을 직접 본다.

v1.1의 바뀐 점: `clean`의 ok 규칙마다 `-auto`판이 있어 `deps.applies: 예`, `deps.runtime_critical: 0`, `deps.unscored: 0`을 본다(v1.2부터는 `-auto`판도 `check.advisories: 없음`을 함께 보고, 사람이 검토한 규칙의 `-auto`판은 없다). 의존성 취약점만으로 자동 `아니오`는 주지 않는다. `data-local-auto`는 `net.checked: 예`, `net.truncated: 아니오`, `net.signals: 0`, `net.tags: []`이면 `data`를 `예`로 한다. 신호가 있으면 `data`는 `모름`으로 남는다. 자동 `data` `예`는 정적 신호로 한 추정이고, 운영자의 `data_out` 답이 최종이다. 운영자 규칙(`data-out`, `data-local`)이 앞에 온다. 에이전트로 확인할 때도 근거 파일에 `net` 신호(사용 통계, 외부 모델 API, 모델 SDK, 외부 주소)가 있으면 질문 3에서 그 신호가 실제로 사내 자료를 내보내는지 1차 출처로 본다.

규칙이 답을 바꾸면 화면이 그 질문의 "판정과 근거" 줄을 맞은 규칙의 `reason`으로 다시 쓴다. 카드 머리말의 `reason`은 고치지 않으므로 `reason`을 사람이 고쳐야 한다. 결과 화면도 그렇게 안내한다.

## 하지 않는 것

- 지시가 준 카드 한 장만 고친다. 그 카드의 `criteria`와 "판정과 근거" 줄 밖은 고치지 않는다. 다른 파일(`radar.yaml`, `data/`, 다른 카드, 코드)은 만들지도 고치지도 않는다. 단계 기록 파일만 쓴다.
- 소프트웨어를 설치하거나 실행하지 않는다. 읽고 확인만 한다.
- `git commit`, `git push`, 그 밖의 git 쓰기 명령을 쓰지 않는다. 커밋이 생기면 작업이 실패한다.
- `proof`를 바꾸지 않는다. 써 본 기록이 없으면 `모름`이다.
- 판정 낱말(채택, 시범, 연구, 참고, 보류)을 카드에 쓰지 않는다. 판정은 `judge`가 계산한다.
- 카드 제목을 바꾸지 않는다.
- 근거를 지어내지 않는다. 확인하지 못했으면 `확인 못함`이다.

## 그 뒤

운영자 화면이 점검한다. 끝난 뒤 카드 밖의 파일이 하나라도 바뀌었거나 커밋이 생겼거나 카드가 검증을 통과하지 못하거나 `proof`나 이미 `예`, `아니오`로 정한 답이 바뀌면 작업이 실패한다. 바꿀 수 있는 것은 `모름`이던 질문 1~5뿐이다. 이때 `issues/`, `radar.yaml`, `RADAR.md`만 처음대로 되돌리고, 그 밖의 바뀐 파일은 되돌리지 않고 목록으로 보여 운영자가 git으로 되돌리게 한다. 화면은 git status가 보여 주는 파일과 `HEAD`만 본다. `.git/` 안(훅, 설정)과 git이 무시하는 파일은 보지 못하니 건드리지 않는다. 시간 제한을 넘기면 어느 운영체제에서나 에이전트와 그 자식 프로세스를 모두 끝낸다(스스로 새 세션으로 떨어져 나간 프로세스는 끝내지 못한다). 에이전트가 스스로 끝난 뒤에는 Linux와 macOS에서만 남은 프로세스를 정리한다. Windows에서는 에이전트가 끝난 뒤 남은 자식 프로세스가 계속 돌 수 있다. 통과하면 화면이 그 주차에 `judge`, `render`, `issue`를 돌려 판정을 반영한다.
