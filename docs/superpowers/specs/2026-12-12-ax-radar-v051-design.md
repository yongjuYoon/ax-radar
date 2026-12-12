# AX 레이더 v0.5.1 설계: 규칙으로 하는 자동 확인

## 요구

- 운영자 화면의 "자동 확인"이 에이전트에 기대지 않고 코드의 규칙으로 판정한다. 규칙은 고정이 아니라 언제든 고칠 수 있다.
- 에이전트(LLM)는 선택이다. 기본은 규칙이다. 사내에는 조직이 승인한 사내 LLM API가 있으므로 원하면 그것을 쓰는 에이전트를 고를 수 있다(이름은 저장소에 적지 않는다).
- 사내 규칙을 바로잡는다. 막을 것은 사내 데이터(파일, 키, 토큰, 내부 정보)가 밖으로 나가는 것이다. 웹을 열거나 공개 사이트에 접속하는 것 자체는 막지 않는다(사내망이 막는 사이트는 있을 수 있다).
- 이 기능만 고친다. 버전은 0.5.1이다.

지금 자동 확인은 `--agent`(기본 `claude -p`)를 실행한다. 사용량이 바닥나면 "You're out of usage credits"로 실패한다.

## 흐름

자동 확인을 누르면 다음 단계가 돈다. 단계 레일은 v0.5의 모양을 그대로 쓴다.

1. **준비**: 카드와 지금 답을 읽는다.
2. **근거 수집**(LLM 없음):
   - 카드 주소가 `https://github.com/<소유자>/<저장소>`(뒤에 `/tree/...`, `/blob/...`, `/releases/...`가 붙어도 된다)이면 `git clone --depth 1`로 `admin-runs/<작업>/src`에 받는다. 시간 제한 3분.
   - 받은 저장소에서 라이선스(LICENSE, LICENSE.md, LICENSE.txt, COPYING의 제목 문단, 곧 첫 문단 최대 10줄로 AGPL, LGPL, GPL, MPL-2.0, Apache-2.0, ISC, BSD, MIT를 가린다. 본문은 다른 라이선스를 인용하므로 보지 않고, 제목이 없을 때만 MIT, BSD, ISC의 허가 문구를 본다. 못 가리면 `확인 못함`)와 마지막 커밋 날짜(`git log -1 --format=%cI`)를 읽는다.
   - 보안 검사가 필요한 항목(`scan.applies: 예`)은 저장소 루트에 `SKILL.md`, `skills/`, `.claude-plugin/plugin.json`이 있거나, 카드의 태그나 제목, 요약에 `MCP`, `스킬`, `skill`, `플러그인`, `plugin`이 있거나, 카드의 `install`이 `필요`인 것이다. SkillSpector는 루트 표시가 있을 때만 `--no-llm --format json`으로 돌린다. 시간 제한 1800초. 루트 표시 없이 카드만 해당하면 건너뛰고(일반 저장소에서는 느리고 지적이 많다) 다른 곳에서 한 검사를 근거 폼에 적으라고 안내한다. 설치돼 있지 않거나 저장소 안(`.venv`)에만 있으면 건너뛰고 부족한 근거로 남긴다. 상태가 `complete`이거나 범위가 80% 이상이면 `complete: 예`다. 이때 밖으로 나가는 것은 공개 도구의 의존성 이름과 버전(OSV.dev 조회)뿐이다.
   - 결과는 `issues/<주차>/evidence/<slug>.yaml`에 쓴다. 운영자가 적은 값은 지우지 않는다.
3. **규칙 판정**: `rules/promote.yaml`의 규칙을 순서대로 본다. 질문마다 처음 맞는 규칙이 답을 정한다. 지금 `모름`인 답만 바꾼다. `proof`는 규칙이 정하지 않는다.
4. **다시 판정**: 바뀐 답으로 카드를 고치고 그 주를 `judge`한다. 바뀐 질문의 "판정과 근거" 줄은 맞은 규칙의 `reason`으로 다시 쓴다. 카드 머리말의 `reason`은 고치지 않고 결과 화면이 사람이 고치라고 안내한다. 끝까지 한 자동 검사가 있으면 머리말 `scan:`을 `권고 (점수점)`으로 고친다(한 줄 값일 때만).
5. **결과**: 맞은 규칙과 안 맞은 규칙, 바뀐 답, 판정 변화, 질문마다 부족한 근거와 얻는 방법.

실패하거나 시간을 넘기면 v0.5처럼 `issues/`, `radar.yaml`, `RADAR.md`를 되돌린다.

## 근거 파일

```yaml
# issues/2026-W49/evidence/codegraph.yaml
repo:
  license: MIT              # 자동
  last_commit: 2026-12-01   # 자동
  collected: 2026-12-12     # 자동
scan:                       # 자동(SkillSpector), 해당 없으면 applies: 아니오
  applies: 예
  tool: SkillSpector 2.13.8
  date: 2026-12-12
  recommendation: DO_NOT_INSTALL
  code_critical: 0          # surface가 code나 instructions인 CRITICAL
  code_high: 0
  dependency_critical: 1    # surface가 config인 Supply Chain CRITICAL
  docs_high: 5              # surface가 docs나 comments인 HIGH 이상
  coverage: 99.1
  complete: 예              # 상태 complete이거나 범위 80% 이상
  score: 100
operator:                   # 운영자가 화면에서 적는다
  archived: 아니오          # 예 / 아니오
  advisories: 없음          # 있음 / 없음
  data_out: 없음            # 없음 / 있음 (사내 자료가 밖으로 가는가)
  source_link: https://...
  scan_tool: SkillSpector 2.13.8 (다른 PC)   # 다른 곳에서 한 검사
  scan_date: 2026-12-10
  scan_recommendation: SAFE
  scan_code_critical: 0
  scan_code_high: 0
  date: 2026-12-12
```

## 규칙 파일

`rules/promote.yaml`은 사람이 고치는 파일이다. 저장소에 두고 git으로 이력을 남긴다.

```yaml
version: 1
rules:
  - id: clean-code-critical
    question: clean
    answer: 아니오
    when:
      - {field: scan.code_critical, op: gt, value: 0}
    reason: 실행되는 코드나 지시문에 CRITICAL 지적이 있다
  - id: clean-ok-scanned
    question: clean
    answer: 예
    when:
      - {field: scan.applies, op: eq, value: 예}
      - {field: scan.code_critical, op: eq, value: 0}
      - {field: scan.code_high, op: eq, value: 0}
      - {field: repo.last_commit, op: within_days, value: 365}
      - {field: operator.archived, op: eq, value: 아니오}
      - {field: operator.advisories, op: eq, value: 없음}
    reason: 실행 코드에 높은 지적이 없고 최근 1년 안에 갱신됐으며 보관·보안 공지가 없다
```

- 조건(`when`)은 모두 맞아야 한다. 연산은 `exists`, `eq`, `ne`, `gt`, `lt`, `within_days`, `older_than_days`, `in`, `matches`다.
- 필드가 없으면 그 조건은 맞지 않는다(`exists`만 예외). 그래서 근거가 모자라면 규칙이 답을 정하지 않는다.
- 규칙마다 `missing`으로 부족할 때 보일 안내를 적을 수 있다. 없으면 필드 이름으로 기본 안내를 만든다.
- 파일을 읽을 때 검사한다. 모르는 질문, 모르는 연산, 잘못된 답, 중복 id, `proof`를 정하는 규칙은 거절하고 운영자 화면에 오류를 보인다.

처음 규칙(전부 고칠 수 있다):

| id | 질문 | 답 | 조건 |
| --- | --- | --- | --- |
| clean-code-critical | clean | 아니오 | 끝까지 한 검사(scan.complete = 예)에서 scan.code_critical > 0 |
| clean-code-high | clean | 아니오 | 끝까지 한 검사에서 scan.code_high > 0 |
| clean-operator-scan-critical | clean | 아니오 | 운영자가 적은 검사의 operator.scan_code_critical > 0 |
| clean-operator-scan-high | clean | 아니오 | 운영자가 적은 검사의 operator.scan_code_high > 0 |
| clean-archived | clean | 아니오 | operator.archived = 예 |
| clean-advisories | clean | 아니오 | operator.advisories = 있음 |
| clean-stale | clean | 아니오 | repo.last_commit이 365일보다 오래됨 |
| clean-ok-scanned | clean | 예 | 스킬류이고 끝까지 한 검사(scan.complete = 예)에서 실행 코드 지적 0, 1년 안 갱신, 보관 아님, 공지 없음 |
| clean-ok-operator-scan | clean | 예 | 운영자가 적은 검사가 SAFE이고 지적 0, 1년 안 갱신, 보관 아님, 공지 없음 |
| clean-ok-not-skill | clean | 예 | 스킬류 아님(scan.applies = 아니오), 1년 안 갱신, 보관 아님, 공지 없음 |
| source-ok-license | source | 예 | repo.license ∈ {MIT, Apache-2.0, BSD-2-Clause, BSD-3-Clause, ISC, MPL-2.0} |
| source-agpl | source | 아니오 | repo.license가 AGPL로 시작(AGPL-3.0 등) |
| data-out | data | 아니오 | operator.data_out = 있음 |
| data-local | data | 예 | operator.data_out = 없음 |
| usable-verified | usable | 예 | 카드의 trial.verified가 있음 |

의존성 CRITICAL(개발용 lockfile에서 자주 나온다)과 문서의 HIGH는 처음 규칙에서 결격으로 보지 않고 결과 화면에 경고로만 보인다. 엄격하게 하려면 규칙을 하나 더하면 된다.

## 운영자 화면

- 연구 항목마다 "자동 확인(규칙)" 단추. `--agent`를 줬을 때만 "에이전트로 확인" 단추가 따로 보인다.
- 항목을 펼치면 근거 표(자동으로 모은 값, 운영자가 적은 값)와 근거 입력 폼(보관 여부, 보안 공지, 자료 반출, 출처 주소)이 있다. 저장하면 근거 파일에 쓰고 바로 규칙을 다시 돌려 볼 수 있다.
- 결과 화면에 규칙 파일의 버전과 각 규칙의 맞음/안 맞음, 질문별 부족한 근거를 보인다.
- 규칙 파일에 오류가 있으면 자동 확인 단추를 끄고 오류를 보인다.
- `ax-radar admin`의 `--agent` 기본값은 없음이다. 시작할 때 "자동 확인: 규칙(rules/promote.yaml v1)"과 에이전트 사용 여부를 출력한다.

## 사내 규칙 바로잡기

- "웹을 열지 않는다"를 "사내 데이터(파일, 키, 토큰, 내부 정보)를 밖으로 보내지 않는다. 공개 자료를 읽으러 웹에 접속하는 것은 된다"로 바꾼다. AGENTS.md, README, docs/egress.md, 스킬 셋, 에이전트 프롬프트(admin.py)에 같이 적용한다.
- 그대로 둘 것: 사내에서 토큰 변수(`GITHUB_TOKEN`, `GH_TOKEN`)를 두지 않는다. 공개 원격으로 푸시하지 않는다. 사내 코드나 문서를 외부 검사기, 외부 모델에 넣지 않는다.
- `AX_RADAR_ALLOW_NETWORK`: 사내에서도 켤 수 있다(공개 피드만 읽는다). egress-check는 이 변수를 "열림"이 아니라 "공개 자료 읽기 허용"으로 알린다.
- 밖으로 접속하는 곳은 `collect.fetch_url`과, 운영자 화면 자동 확인의 `git clone`(공개 저장소)과 SkillSpector(공개 의존성 이름) 셋이다. `docs/egress.md` 표에 더한다.

## 검증

- 규칙 엔진은 순수 함수로 테스트한다(네트워크 없음). git clone과 SkillSpector는 가짜 실행 파일로 테스트한다.
- 실제로 공개 저장소 하나(CodeGraph)에 대해 자동 확인을 끝까지 돌려 본다.
