# AGENTS.md

## 이 저장소가 하는 일

공개 소스의 AI 도구와 사례를 매일 모으고, 에이전트가 분류하고, 사람이 판정한다. 결과는 주간 브리핑의 소개 카드와 판정 목록(`RADAR.md`)으로 남긴다.

## 주간 작업

먼저 `CONTEXT.md`를 읽는다. 저장소를 복제한 뒤 첫 명령은 `python3 tools/clone_setup.py`다(Windows는 `python tools/clone_setup.py`). Claude Code 세션이 시작될 때 훅이 자동으로 돌리지만, 훅이 꺼져 있으면 직접 돌린다. 그다음 작업에 맞는 스킬을 읽고 따른다.

- 분류: `skills/radar-triage/SKILL.md`
- 카드: `skills/radar-card/SKILL.md`

## 명령

```
pip install -e ".[dev]"
python3 -m pytest -q   # Windows: python -m pytest -q
```

- `ax-radar collect`: 소스에서 새 항목을 모은다.
- `ax-radar inbox`: 분류하지 않은 항목을 JSON으로 낸다.
- `ax-radar triage-apply`: 분류 JSON을 검증하고 저장한다.
- `ax-radar issue`: 주간 브리핑 README를 만든다. 사람 판정이 있는 카드는 `(사람 판정)`을 붙여 보인다.
- `ax-radar judge`: 그 주의 카드에서 판정을 계산해 `radar.yaml`에 반영한다.
- `ax-radar digest`: 그 주의 소개 카드를 메신저나 메일에 붙여 넣을 글로 낸다. 파일을 쓰지 않는다.
- `ax-radar render`: `radar.yaml`로 판정 목록 `RADAR.md`를 만든다.
- `ax-radar site`: 읽는 화면을 `site/index.html` 한 파일로 쓴다(git이 무시한다).
- `ax-radar serve`: 같은 화면을 HTTP로 내준다. 기본 `127.0.0.1:8000`이고 읽기 전용이다.
- `ax-radar admin`: 운영자 화면. `127.0.0.1`에만 열리고 시작할 때 열쇠 주소(`?k=`)를 출력한다. 연구 카드의 자동 확인은 기본으로 `rules/promote.yaml`의 규칙으로 한다. `--agent`(선택)를 주면 그 에이전트가 `skills/radar-promote/SKILL.md`를 따라 한 장을 확인한다.
- `ax-radar check-all`: GitHub 카드 전부의 근거를 병렬로 모은다(`--jobs`, `--only`). AI가 판정한 연구 카드만 규칙으로 답을 정하고 나머지는 근거 파일만 쓴다. 요약은 `admin-runs/check-all-<시각>/summary.json`. 운영자 화면의 작업과 잠금 파일 `admin-runs/.lock`을 같이 쓰므로 그 작업이 도는 동안에는 시작하지 않는다.
- `ax-radar egress-check`: 이 복제본에서 밖으로 나가는 경로가 막혀 있는지 본다. 부모 폴더로 올라가며 저장소를 찾고, `원격 저장소 푸시` 줄이 `git 저장소가 아님`이면 확인된 것이 아니다.

## 규칙

- 카드의 `trial` 블록은 화면의 "바로 써 보기"가 쓴다. `verified`는 실제로 돌린 경우에만 적고, 내려받은 스크립트를 바로 실행하는 명령은 쓰지 않는다(`skills/radar-card/SKILL.md`).
- 카드의 주차는 그 주차 안에 1차 출처에서 나온 것만 고른다. 초기 항목은 가장 최근 릴리스가 든 주차, 없으면 목록에 들어온 주차다.
- `data/*.jsonl`은 명령으로만 바꾼다.
- `RADAR.md`와 `issues/*/README.md`는 생성물이다. `radar.yaml`과 카드를 고친 뒤 다시 만든다.
- `radar.yaml`은 `ax-radar judge`가 쓴다. 사람이 판정을 바꾸면 `judged_by: 사람`으로 적고, 에이전트는 그 항목을 덮어쓰지 않는다.
- `ax-radar judge`는 `radar.yaml`을 고정된 머리 주석과 함께 처음부터 다시 쓰므로 손으로 적은 줄 주석은 남지 않는다. 남길 말은 항목의 `reason`에 적는다.
- 테스트는 네트워크를 쓰지 않는다.
- 비밀값과 내부 정보를 넣지 않는다.
- 사람이 읽는 글은 한국어로 쓴다. 식별자와 커밋 메시지는 영어로 쓴다.

## 개발 절차

코드, 테스트, 스킬, 설정을 바꾸는 일은 `docs/process/DEVELOPMENT.md`를 따른다. 반드시 지킬 것은 다섯이다.

1. 기능 변경은 설계 문서(`docs/superpowers/specs/`)와 계획(`docs/superpowers/plans/`)을 먼저 쓴다.
2. 테스트를 먼저 쓰고 실패를 본 뒤 구현한다.
3. Task마다 리뷰를 받고, 마지막에 브랜치 전체 리뷰를 받는다.
4. 테스트가 통과한 출력 없이 끝났다고 말하지 않는다.
5. `docs/superpowers/records/`에 개발 기록을 남긴다.

Superpowers 플러그인이 있으면 그 스킬(brainstorming, writing-plans, subagent-driven-development, verification-before-completion)을 쓴다. 없으면 `DEVELOPMENT.md`를 손으로 따른다.
`tools/process_gate.py`가 CI와 푸시 전 훅에서 위 산출물이 있는지 검사한다. 검사를 끄거나 피하지 않는다.

## 도구 기록

- `docs/tool-log/`가 기록의 정본이다. 저장소 밖에 사본을 두지 않는다.
- 오픈소스 AI 도구를 쓸 만한 작업을 시작하기 전에 `docs/tool-log/README.md`의 목록을 읽고 판단(쓴다, 조건부로 쓴다, 쓰지 않는다)을 따른다.
- 쓴 뒤에는 그 도구 파일에 이력 한 줄과 실제로 얻은 것, 비효율을 근거와 함께 적는다. 써 보지 않은 것을 써 본 것처럼 적지 않는다. 데이터가 밖으로 나가는지 적는다.
- 사내 구역에서 적은 것은 밖으로 내보내지 않는다.

## 외부 전송 금지

- 사내 데이터(파일, 키, 토큰, 내부 정보)를 밖으로 보내지 않는다. 공개 자료를 읽으러 웹에 접속하는 것은 된다.
- 밖으로 접속하는 곳은 넷이다. `ax_radar/collect.py`의 `fetch_url`(`AX_RADAR_ALLOW_NETWORK=1`일 때만 돈다. 공개 피드에 더해 자동 확인이 GitHub API로 공개 저장소의 보관 여부와 보안 공지를 읽는다. 보내는 것은 소유자와 이름뿐이고 토큰은 쓰지 않는다), 자동 확인의 `git clone`(공개 GitHub 저장소), SkillSpector `--no-llm`(공개 의존성 이름만 보낸다), OSV-Scanner(받은 공개 저장소의 패키지 이름과 버전을 api.osv.dev에 조회). Application Inspector와 내장 점검(`ax_radar/netcheck.py`)은 밖으로 보내지 않는다. 사내 코드나 문서를 외부 검사기와 외부 모델에 넣지 않는다.
- 프로세스를 띄우는 곳은 `ax_radar/admin.py` 하나다. 자동 확인과 `ax-radar check-all`이 git, SkillSpector, OSV-Scanner, Application Inspector를 실행하고, 운영자가 `--agent`로 골랐을 때만 그 에이전트를 실행한다. 화면이 되돌리는 것은 `issues/`, `radar.yaml`, `RADAR.md`뿐이다. git status가 보여 주는 그 밖의 파일을 바꾸거나 커밋을 만들면 작업이 실패하고 바뀐 파일을 화면에 적으니 운영자가 git으로 되돌린다. 이 점검이 보지 못하는 것: `.git/` 안(훅, `.git/config`, 같은 커밋에 만든 새 브랜치와 태그), git이 무시하는 파일(`.venv/`, `site/`, `admin-runs/`, `.claude/settings.local.json`), 내용이 같은 채로 index만 바뀐 것, 저장소 밖(전역 설정, 다른 폴더). git이 없거나 저장소가 아니면 `issues/`, `radar.yaml`, `RADAR.md`만 본다. 시간 제한을 넘기면 어느 운영체제에서나 에이전트와 그 자식 프로세스를 모두 끝낸다(스스로 새 세션으로 떨어져 나간 프로세스는 끝내지 못한다). 에이전트가 스스로 끝난 뒤에는 Linux와 macOS에서만 남은 프로세스를 정리한다. Windows에서는 에이전트가 끝난 뒤 남은 자식 프로세스가 계속 돌 수 있다. 에이전트에게 주는 "사내 데이터를 밖으로 보내지 않는다"는 말은 지시이지 차단이 아니다. 에이전트에 쓸 수 있는 통제는 조직이 승인한 에이전트를 `--agent`로 고르는 것뿐이다.
- 사내 구역(조직 안의 복제본)에서는 토큰 변수(`GITHUB_TOKEN`, `GH_TOKEN`)를 두지 않는다. 조직이 승인한 모델만 쓰고, 공개 원격으로 푸시하지 않는다. `AX_RADAR_ALLOW_NETWORK=1`은 공개 피드와 GitHub API(공개 저장소의 보관 여부와 보안 공지. 보내는 것은 소유자와 이름뿐이고 토큰은 쓰지 않는다)만 읽으므로 켤 수 있다.
- 새 네트워크 코드, 새 의존성, 외부 자원을 부르는 화면을 더하지 않는다.
- `ax-radar egress-check`로 확인한다. 자세한 것은 `docs/egress.md`.
- 화면 서버(`serve`)는 들어오는 접속만 받으므로 막지 않는다.
