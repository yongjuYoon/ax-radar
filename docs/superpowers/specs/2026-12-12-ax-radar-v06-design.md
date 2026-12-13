# AX 레이더 v0.6 설계: 가벼운 검사, 외부 전송 확인, 전수 검사, 단계 상세

## 왜

v0.5.1의 자동 확인을 실제 저장소에 돌려 보니 문제가 셋 드러났다.

- SkillSpector로 저장소 전체를 검사하면 큰 저장소에서 범위가 10%를 넘지 못한다(caveman 1,092초, 6.5%). 그래서 판정 근거가 되지 못했다.
- 스킬이 없는 저장소는 검사할 도구가 없다.
- 운영자 화면은 PATH에서 도구를 찾는데, 이 PC에는 도구가 설치돼 있지 않았다.

사용자 요구:

1. 스킬 폴더만 따로 검사해 가볍게 한다.
2. 스킬이 없는 저장소에도 쓸 검사를 찾는다.
3. 도구를 이 PC에 설치한다.
4. 자동 확인의 단계마다 실행한 명령과 출력을 누르면 보이게 한다.
5. 카드 전체를 다시 검증해 틀린 표현과 개발 중 바뀐 내용을 고친다.
6. 개요의 레이더를 계속 돌게 하고 "검토 요청" 구역을 지운다.
7. 토큰을 쓰지 않는 검사라면 GitHub 저장소 카드를 모두 병렬로 검사한다.
8. 스킬로 바로 쓸 수 있는 카드는 그 사실을 카드에 보인다.
9. 외부 전송(`operator.data_out`)도 도구나 코드로 확인해 원클릭 자동 확인에 넣는다. 규칙 파일을 v1.1로 고친다.

## 도구(실측, 2026-12-12)

| 도구 | 버전 | 설치 | 보는 것 | 밖으로 가는 것 | 실측 |
|---|---|---|---|---|---|
| SkillSpector | 2.13.8 | `uv tool install skillspector` → `~/.local/bin` | 스킬 폴더 | 의존성 이름 → OSV.dev(`--no-llm`) | caveman `skills/` 폴더만 `--recursive`로 23초, 스킬 22개, 범위 86.4% |
| OSV-Scanner | 2.7.1 | winget `Google.OSVScanner` | lockfile 의존성의 알려진 취약점 | 패키지 이름과 버전 → api.osv.dev | caveman 8초, lockfile 6개 |
| Application Inspector | 1.10.5 (MIT) | GitHub 릴리스 zip(해시 확인) → 사용자 폴더에 풀고 PATH에 추가. .NET 10 런타임 필요(winget) | 기능 태그(`OS.Network.Connection.*`, `AI.Library.*`, `CloudServices.*`) | 없음(로컬 분석) | caveman 23초, 태그 103개 |

- 셋 다 LLM을 쓰지 않는다. GPU를 쓰는 도구는 없다.
- 셋 다 저장소 밖에 설치한다. 없으면 그 단계를 "건너뜀"으로 두고, 판정은 근거 부족으로 남는다.
- Application Inspector는 선택이다(사내에 .NET이 없을 수 있다). 외부 전송 확인은 내장 코드 점검만으로도 돈다.

## 근거 수집 바뀌는 것

1. **스킬 폴더 검사:** 받은 저장소에서 `SKILL.md`가 있는 폴더를 찾는다(`.git`, `node_modules`, 숨김 폴더 아래는 뺀다).
   - 루트에 `SKILL.md`가 있으면 루트를 스킬 하나로 검사한다.
   - 아니면 `SKILL.md` 폴더들의 부모 폴더마다 `skillspector scan <부모> --recursive --no-llm --format json`을 돌린다. 부모 하나에 32개가 넘으면 `--max-skills`를 그 수로 준다.
   - 부모가 여럿이면(예: `skills/`와 `plugins/x/skills/`) 각각 돌리고 합친다. 권고는 가장 나쁜 것, 지적 수는 합, 범위는 파일 수로 가중한 평균을 쓴다.
   - 저장소 전체 검사는 하지 않는다.
   - 다중 스킬 JSON은 `skills[]`에 스킬마다 `risk_assessment`와 지적이 있다. 구현자는 실제 출력을 보고 읽는다.
2. **의존성 검사:** 모든 GitHub 저장소에 `osv-scanner scan source -r <src> --format json`을 돌린다. 취약점이 있으면 종료 코드가 1이고, 이것은 실패가 아니다. 근거 `deps`:
   - `applies: 예/아니오`(lockfile이 없으면 아니오), `tool`, `lockfiles`(수), `vulns`(취약점 묶음 수), `high`(max_severity 7.0 이상), `critical`(9.0 이상)
   - `runtime_critical`: dev 그룹이 아니고 경로에 `test`, `bench`, `example`, `docs`가 없는 lockfile의 9.0 이상 수
   - `top`: 상위 5개 "패키지@버전 (점수)"
3. **외부 전송 확인(내장 코드, `ax_radar/netcheck.py`):** 받은 소스의 텍스트 파일(크기 1 MiB 이하, `.git`, `node_modules`, `vendor`, `dist`, 테스트 폴더 제외)에서 다음을 찾는다.
   - `telemetry`: 사용 통계와 오류 보고 SDK와 설정. 이름은 목록으로 둔다(PostHog, Segment, Mixpanel, Amplitude, Sentry, Bugsnag, Rollbar, Datadog RUM, Application Insights, Google Analytics/gtag, Statsig, LaunchDarkly, OpenTelemetry exporter, Plausible). 코드와 설정의 `telemetry` 키나 함수도 포함한다.
   - `model_hosts`: 외부 모델 API 주소(api.openai.com, api.anthropic.com, generativelanguage.googleapis.com, api.mistral.ai, api.cohere.ai, api.groq.com, openrouter.ai, api.deepseek.com 등)
   - `hosts`: 코드에 적힌 그 밖의 외부 http(s) 주소의 호스트. github.com, 문서와 예제 호스트, localhost, 사설 IP, example.com, 스키마 주소는 뺀다. 상위 20개를 적는다.
   - `opt_out`: 끄는 방법의 흔적(`DO_NOT_TRACK`, `--no-telemetry`, `TELEMETRY_DISABLED`, `telemetry off`)
   - 근거 `net`: `checked: 예`, 위 목록, `files`(본 파일 수), `signals`(telemetry+model_hosts+hosts 수)
   - Application Inspector가 있으면 `appinspector analyze -s <src> -f json -o <run_dir>/appinspector.json -g **/.git/**,**/node_modules/**`를 돌린다. `net.tags`에 `OS.Network.Connection.*`, `AI.*`, `CloudServices.*` 태그만 적는다. 큰 JSON은 run_dir에만 두고 근거에는 태그만 적는다.
4. **저장소 형태(8번):** 근거 `repo.kind`: `marketplace`(`.claude-plugin/marketplace.json`), `plugin`(`.claude-plugin/plugin.json`), `skills`(`SKILL.md` 폴더가 하나 이상), `none`. `repo.skills`는 `SKILL.md` 수다.
5. **단계 기록(4번):** 각 단계(`steps`)에 실행한 명령마다 `{argv 문자열, 종료 코드, 초, 출력 끝 40줄}`을 남긴다. 출력은 `run_dir`의 단계별 로그 파일에서 읽는다.
6. `scan.applies`(v0.5.1)는 그대로 둔다. 스킬 폴더가 있으면 검사하고, 없는데 카드가 MCP, 스킬, 플러그인이거나 `install: 필요`이면 "다른 곳에서 한 검사 필요"로 둔다.

## 규칙 v1.1(`rules/promote.yaml`, `version: 1.1`)

- 엔진의 `version`은 숫자나 문자열을 받는다. 화면에는 `rules/promote.yaml v1.1`로 보인다.
- **clean:**
  - `clean-deps-runtime-critical`은 만들지 않는다. 의존성 취약점은 자동으로 결격 처리하지 않는다. lockfile이 사용자가 설치할 버전과 다를 수 있다.
  - 운영자의 `advisories: 없음` 대신 `deps.applies 예` + `deps.runtime_critical eq 0`도 보안 공지 확인으로 본다. 그래서 기존 ok 규칙마다 운영자판과 자동판 두 벌을 둔다(엔진은 AND만 있다).
  - `deps.runtime_critical gt 0`이면 clean은 모름이다. 안내에 `deps.top`을 보인다.
  - `deps.applies 아니오`(lockfile 없음)면 자동판이 맞지 않는다. 운영자 확인이 필요하다.
  - SkillSpector 지적은 자동으로 결격 처리하지 않는다. 정적 검사라 오탐이 많다(환경변수에서 API 키 읽기, 하위 프로세스에 `os.environ` 전달, 설치 문서의 설정 파일 경로, "always answer" 같은 문구). 그래서 `clean-code-critical`, `clean-code-high`를 지우고, 지적이 있으면(`code_critical`, `code_high` > 0) ok 규칙이 맞지 않아 clean은 모름으로 남는다. 안내는 "보안 검사 지적 N건을 사람이 읽고 판단한다(scan.top)"이고 `scan.top`(코드·지시문의 CRITICAL, HIGH 지적 최대 8줄, 패턴 120자 이내, 심각도와 확신이 높은 것부터)을 보인다. 운영자가 적은 검사 규칙(`clean-operator-scan-*`)은 그대로다.
  - 사람 검토 경로: 운영자 근거 폼에 `scan_reviewed`(예: 지적을 읽고 문제없다고 봤다 / 아니오: 지적이 실제 문제다 / 적지 않음)와 `scan_review_note`(300자 이내)를 둔다. `clean-reviewed-bad`는 `scan_reviewed eq 아니오`이면 clean 아니오다. `clean-ok-reviewed`는 `scan.complete 예`, `scan_reviewed 예`, `repo.last_commit within_days 365`, `archived 아니오`, 보안 공지 없음(운영자 `advisories 없음`, 또는 `-auto`판의 `deps.applies 예`, `deps.runtime_critical 0`, `deps.unscored 0`)이면 clean 예다. 운영자 규칙이 자동 규칙보다 앞에 온다. 안내는 "보안 검사 지적 N건을 사람이 읽고 근거 폼의 '보안 지적 검토'에 적는다(scan.top)"이다.
  - 지적은 (스킬 이름, 파일, 시작 줄, 분류, 패턴)이 같거나 `finding_id`가 같으면 한 번만 센다(보고서 안과 스킬 폴더 부모를 합칠 때 모두). 한 스킬이 `skills/x`와 `plugins/p/skills/x`에 있어도 한 번이다.
  - 근거 수집에서 OSV-Scanner는 `--no-ignore`로 돌린다(복제본이 git이 무시하는 `admin-runs/` 안에 있어 .gitignore를 따르면 아무것도 보지 않는다). 복제는 `-c core.longpaths=true`로 해 Windows의 긴 경로 오류를 피한다.
- **운영자 검사 결과:** `clean-ok-operator-scan`에 `operator.scan_tool exists`와 `operator.scan_date within_days 365`를 더한다. 1년 지난 결과는 쓰지 않는다.
- **data(9번):**
  - `data-local-auto`(예): `net.checked 예`, `net.signals eq 0`, `net.tags`에 네트워크 태그 없음. Application Inspector가 없으면 태그 조건은 비어 있는 것으로 본다. 이유는 "코드에서 외부 주소, 사용 통계, 외부 모델 호출을 찾지 못했다"이다.
  - 자동으로 `아니오`는 주지 않는다. 사내 자료를 넣지 않는 용도로도 쓸모가 있을 수 있어서다(판정 기준 data의 "예" 설명). 신호가 있으면 data는 모름으로 남고, 안내에 찾은 신호를 보인다. 운영자 폼의 data_out이 최종이다.
  - 운영자 규칙(`data-out`, `data-local`)이 자동 규칙보다 앞에 온다.
- **source:** 허용 목록에 `0BSD`, `Unlicense`를 더한다. 제목 판별을 `detect_license`에 더한다.
- 그 밖에 구현 중 찾은 개선은 같은 원칙(모름만 바꿈, proof 안 바꿈, 자동 아니오는 확실할 때만)으로 넣고 기록에 적는다.

## 화면

- **작업 화면(4번):** 단계 레일의 단계마다 `<details>`를 두고 기본은 접는다. 펼치면 명령(복사 단추가 있는 코드 블록), 종료 코드, 걸린 시간, 출력 끝 40줄(`<pre>`, 이스케이프)이 보인다. 에이전트 흐름도 실행 명령과 로그 끝을 같은 방식으로 보인다.
- **개요(6번):** 레이더의 sweep 애니메이션은 `infinite`로 계속 돈다. `prefers-reduced-motion`이면 돌지 않는다. "검토 요청" 구역과 그에 딸린 CSS, 링크, 테스트를 지운다.
- **스킬 배지(8번):** 근거 파일의 `repo.kind`가 `marketplace`, `plugin`, `skills`이면 읽는 화면의 행, 서랍, 운영자 화면 행에 "스킬로 바로 사용" 배지를 단다. 서랍에 설치 방법 코드 블록을 보인다.
  - marketplace: `/plugin marketplace add owner/repo`
  - plugin: 저장소의 플러그인 안내 링크
  - skills: `git clone`한 뒤 `SKILL.md` 폴더를 `~/.claude/skills/`에 복사
  - 근거가 없으면 배지를 달지 않는다.

## 전수 검사(7번): `ax-radar check-all`

- GitHub 저장소 카드 가운데 판정이 AI 판정 연구인 것은 규칙 흐름 전체를 돈다(근거 수집 → 규칙 → 카드 → 다시 판정).
- 나머지 GitHub 카드(시범, 보류 등)는 근거만 수집해 근거 파일과 배지를 채운다. 답과 판정은 바꾸지 않는다.
- 근거 수집(받기, 스킬 검사, OSV, 내장 점검, Application Inspector)은 `--jobs N`(기본 CPU 수 - 1, 최대 8)으로 병렬로 한다. 근거 파일 쓰기, 규칙, 카드 쓰기, 다시 판정은 차례로 한다.
- 각 카드 결과를 한 줄씩 출력하고 `admin-runs/check-all-<시각>/summary.json`에 남긴다.
- 운영자 화면과 같은 보호(공유 파일 복원, 바깥 변경 점검)를 쓴다. 바깥 변경이 있으면 그 카드만 실패하고 되돌린다.
  - 구현에서 정한 것: 적용(한 장씩) 중의 오류나 바깥 변경은 그 카드만 실패하고 그 카드가 바꾼 것만 되돌린다. 적용 중에는 `judge`가 쓰는 `data/runs.jsonl`도 바깥으로 보지 않는다. 병렬 수집 중의 바깥 변경은 어느 카드가 냈는지 가릴 수 없으므로 그때 수집한 카드를 모두 실패로 적는다. `--only <slug|주차/slug>`(여러 번)로 일부만 돌린다. 카드별 단계 기록은 `<주차>-<slug>/result.json`에 남는다.
- 테스트는 가짜 도구로 한다. 실제 실행은 개발 끝에 이 PC에서 한 번 하고, 결과(카드 변경, 근거 파일)를 커밋한다.

## 카드 재검증(5번)

- 7번 실행 뒤 30장 전부를 대상으로 한다. 1차 출처(저장소 README, 라이선스, 릴리스)와 근거 파일을 대조한다.
- 틀린 사실, 오래된 수치, 근거 파일과 어긋나는 문장을 고친다. 예: "보안 검사를 하지 않았다"인데 검사 근거가 있는 경우, 스킬 배지 정보.
- 머리말 `reason`, 본문, `trial`이 대상이다. `criteria`는 사람이 정한 답(`judged_by: 사람`)과 `proof`를 바꾸지 않는다.
- 고친 뒤 `ax-radar judge`(주차별)와 `issue`, `render`로 생성물을 다시 만든다.

## 외부 전송 경로(문서)

네 경로를 적는다.

1. `collect.fetch_url`
2. 공개 GitHub 저장소 `git clone`
3. SkillSpector(의존성 이름)
4. OSV-Scanner(패키지 이름과 버전)

Application Inspector와 내장 점검은 밖으로 보내지 않는다. 사내 코드와 문서는 어느 도구에도 넣지 않는다.

## 하지 않는 것

- SkillSpector 저장소 전체 검사, LLM 분석
- 의존성 취약점만으로 자동 결격
- GitHub가 아닌 카드의 근거 수집
- 브라우저 확장, 실행 중 서버 검사(Cisco mcp-scanner)
- Gitleaks, Semgrep

## 검증

- 단위 테스트는 가짜 도구(sh/cmd 심)로 한다. 네트워크를 쓰지 않는다.
- 실제 전수 검사를 이 PC에서 돌린다. 걸린 시간과 결과를 기록에 적는다.
- 브라우저(Playwright, 저장소 밖)로 작업 화면 단계 펼침, 개요 레이더, 배지를 확인한다.
