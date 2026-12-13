# AX 레이더

공개 소스의 AI 도구와 사례를 매일 모은다. 에이전트가 분류하고 카드를 쓰며, 카드의 여섯 질문 답에서 판정이 계산된다. 사람은 판정을 바꿀 수 있다. 결과는 주간 브리핑의 소개 카드와 판정 목록으로 남는다.

읽는 사람은 세 무리다. SW 개발자, SW 개발자가 아닌 엔지니어(기구, 공정, 설비, 로봇), 스태프(인사, 회계, 전략, 구매 같은 지원 업무)와 마케팅(시장 조사, 콘텐츠, 고객 자료)이다. 개발자가 아니면 아래 "화면으로 보기"만 읽으면 된다.

> 사내 데이터를 밖으로 보내지 않는다. 공개 자료를 읽으러 웹에 접속하는 것은 된다. 외부 접속은 기본으로 꺼져 있고, 환경 변수 `AX_RADAR_ALLOW_NETWORK=1`을 줄 때만 `ax-radar collect`가 공개 피드를 읽는다(아래 "두 구역과 외부 전송"). 운영자 화면은 `127.0.0.1`에만 열린다.

## 목차

- [처음 보는 사람을 위한 길잡이](#처음-보는-사람을-위한-길잡이)
- [어떻게 돌아가나](#어떻게-돌아가나)
- [빠른 시작](#빠른-시작)
- [쓰는 법](#쓰는-법)
- [두 구역과 외부 전송](#두-구역과-외부-전송)
- [주의와 하지 않는 것](#주의와-하지-않는-것)
- [개발에 참여하기](#개발에-참여하기)
- [파일 구조](#파일-구조)
- [라이선스](#라이선스)

## 처음 보는 사람을 위한 길잡이

개발자가 아니면 "쓰는 법"의 "화면으로 보기"만 읽으면 된다. 역할마다 읽을 곳은 이렇다.

| 나는 | 읽을 곳 |
| --- | --- |
| 개발자가 아닌 엔지니어, 스태프, 마케팅 | 쓰는 법의 "화면으로 보기"와 "바로 써 보기와 주차 기준" |
| 판정을 올리는 운영자 | 쓰는 법의 "운영자 화면", 어떻게 돌아가나의 "판정 기준" |
| 매주 분류와 카드를 맡는 사람 | 빠른 시작, 쓰는 법의 "명령"과 "스킬을 에이전트에 연결하기" |
| 사내에 복제해 쓰는 사람 | 두 구역과 외부 전송, `docs/egress.md` |
| 코드를 고치는 개발자 | 개발에 참여하기, 파일 구조 |

## 어떻게 돌아가나

```mermaid
flowchart LR
    A["수집<br/>(매일, 코드)"] --> B["분류<br/>(주 1회, 에이전트)"]
    B --> C[후보]
    C --> D["카드<br/>(에이전트 초안, 사람 편집)"]
    D --> E["판정<br/>(질문 답에서 계산, 사람이 바꿀 수 있음)"]
    E --> F[판정 목록]
```

### 주간 운영

| 주기 | 할 일 | 맡는 쪽 |
| --- | --- | --- |
| 매일 | 수집 | 자동 |
| 주 1회 | 분류와 후보 만들기 | 에이전트 |
| 주 1회 | 카드 3~5건 | 에이전트가 초안을 쓰고 사람이 고친다 |
| 주 1회 | 판정 계산과 판정 목록. 사람은 판정을 바꿀 수 있다 | `ax-radar judge`와 사람 |
| 월 1회 | 시연 | 사람 |

판정 목록의 현재 상태는 [RADAR.md](RADAR.md)에 있다.

### 판정 기준

판정은 여섯 질문에 `예`, `아니오`, `모름`으로 답하고, 규칙 아홉 개를 위에서부터 맞춰 처음 맞는 것으로 정한다. 질문은 이렇다.

1. 지금 쓸 수 있는 물건인가
2. 업무에 쓸 곳이 있는가
3. 사내 자료를 밖으로 보내지 않고 쓸 수 있는가
4. 출처와 이용 조건이 확인되는가
5. 알려진 결격 사유가 없는가
6. 사내에서 써 보고 효과를 확인했는가

판정은 다섯이다.

- 채택: 사내에서 써 보고 효과를 확인했다. 해당 업무에 바로 쓴다.
- 시범: 쓸 조건은 갖췄지만 사내 결과는 아직 없다. 작은 일 하나에 써 보고 결과를 운영자에게 알린다.
- 연구: 쓰기 전에 확인할 것이 남았다. 아직 쓰지 않는다. 확인이 끝나면 판정이 바뀐다.
- 참고: 지금 쓸 물건이 아니거나 업무에 쓸 곳을 찾지 못했다. 이런 것이 있다는 것만 알아 둔다.
- 보류: 사내 자료를 밖으로 보내야 하거나 결격 사유가 있다. 쓰지 않는다. 이유가 풀리면 다시 본다.

써 본 기록이 없으면 AI는 마지막 질문에 언제나 `모름`으로 답하므로, AI 판정은 시범을 넘지 않는다. 채택은 사내에서 써 보고 효과를 확인한 것에만 붙는다. 질문의 전문과 규칙은 `skills/radar-card/SKILL.md`와 화면의 `판정 기준 보기` 단추에 있다. 같은 자료가 `ax_radar/rubric.py`에 있다.

## 빠른 시작

1. 복제한 폴더에서 `python3 tools/clone_setup.py`를 돌린다(Windows는 `python tools/clone_setup.py`). Claude Code 세션이 시작될 때 자동으로 돌지만 조직이나 사용자 설정에서 훅이 꺼져 있으면 돌지 않으므로 직접 돌린다. 푸시 전 훅을 켜고, 사내 구역이면 공개 원격의 푸시를 막고, 끝에 `ax-radar egress-check`를 돌린다. 패키지는 다음 단계에서 설치하므로 이 단계의 마지막 줄은 `점검을 돌리지 못함 …`이다. 2단계 뒤에 같은 명령을 다시 돌리거나 `ax-radar egress-check`를 돌리면 사라진다. 출력의 뜻은 `docs/egress.md`에 있다. 공개 구역(개인 PC)에서 쓰려면 `python3 tools/clone_setup.py --zone public`(Windows는 `python tools/clone_setup.py --zone public`)을 한 번 돌린다.
2. Python 3.11 이상을 준비하고 가상 환경에 설치한다.
   - Ubuntu: `python3 -m venv .venv`, `source .venv/bin/activate`, `.venv/bin/pip install -e ".[dev]"`. `venv`가 없다고 나오면 `sudo apt install python3-venv`를 먼저 돌린다.
   - Windows(PowerShell): `py -m venv .venv`, `.venv\Scripts\Activate.ps1`, `.venv\Scripts\pip install -e ".[dev]"`.
3. 항목을 모은다. 외부 접속은 기본으로 꺼져 있으므로 환경 변수를 주고 돌린다. PowerShell은 `$env:AX_RADAR_ALLOW_NETWORK = "1"; ax-radar collect`, bash는 `AX_RADAR_ALLOW_NETWORK=1 ax-radar collect`다. 변수 없이 `ax-radar collect`를 돌리면 `오류: 외부 접속이 꺼져 있음`으로 끝나고 아무것도 쓰지 않는다. 이 명령은 공개 피드만 읽으므로 사내 구역에서도 돌릴 수 있다(같은 변수로 자동 확인은 GitHub API에서 공개 저장소의 보관 여부와 보안 공지도 읽는다. 보내는 것은 소유자와 이름뿐이다). 어느 구역이 모을지는 아래 "두 구역과 외부 전송"의 나눔을 따른다.
4. 에이전트에게 "skills/radar-triage/SKILL.md를 따라 이번 주 항목을 분류해 줘"라고 시킨다.
5. `ax-radar issue`로 주간 브리핑을 만든다. `radar.yaml`에 사람 판정이 있는 카드는 그 판정에 `(사람 판정)`을 붙여 보인다.
6. 후보의 위에서부터 카드가 없는 3건의 카드를 쓴다. `skills/radar-card/SKILL.md`를 따른다.
7. `ax-radar judge`로 카드의 답에서 판정을 계산해 `radar.yaml`에 반영하고, `ax-radar render`로 판정 목록(`RADAR.md`)을 만든다. 메신저나 메일로 알리려면 `ax-radar digest`가 붙여 넣을 글을 낸다.

## 쓰는 법

### 화면으로 보기

읽는 화면은 왼쪽 목차(개요, 이번 주, 주차별, 월별 추천, 판정 목록, 판정 기준)와 한 번에 한 구역만 보이는 본문으로 되어 있다. 카드와 판정 목록의 항목은 한 줄로 보이고, 누르면 오른쪽 서랍에 전체 내용이 열린다. 개요에는 레이더 그림(고리가 판정이고 점이 도구 하나), `처음이라면` 단계, 판정 타일 다섯, 최근 항목 최대 다섯 줄이 있다. 직군으로 거르는 단추와 찾기 칸은 개요 위에 있다. `이번 주`, `주차별`, `월별 추천`, `판정 목록`은 개요가 아닌 따로 열리는 구역이고, 이번 주 소개 카드와 눈여겨볼 소식은 `이번 주`에서 본다. `판정 기준 보기` 단추는 판정 기준을 보여 준다. 읽기 전용이고 외부 자원을 부르지 않는다. 이 컴퓨터의 `127.0.0.1`에서 열었을 때만 왼쪽 아래에 `운영자 화면` 단추가 보이고, 다른 주소에서 열면 보이지 않는다.

```
ax-radar serve
```

그러면 `화면 제공: http://127.0.0.1:8000/`가 나오고, 브라우저로 그 주소를 열면 된다. 멈추려면 Ctrl+C를 누른다.

- 기본값은 이 컴퓨터에서만 열린다. 집이나 공용 네트워크에서는 기본값을 쓴다.
- 다른 사람에게 열려면 사내 호스트에서 `ax-radar serve --host 0.0.0.0`을 돌린다. 이때 그 컴퓨터에 닿을 수 있는 누구나 화면을 볼 수 있다. 로그인이 없고 사내망 경계가 바깥 접근을 막는다는 전제다.
- 서버는 요청마다 저장소의 파일을 읽어 화면을 만든다. `git pull`만 하면 다음 요청부터 새 내용이 보인다. 서버를 다시 띄우지 않는다.
- 서버 없이 파일이 필요하면 `ax-radar site`를 돌린다. `site/index.html`이 생긴다. 이 파일은 git이 무시한다.
- 접속 기록을 남기지 않는다. 누가 봤는지는 재지 않는다.

### 바로 써 보기와 주차 기준

카드에 `trial` 블록이 있고 판정이 채택, 시범, 연구이면 화면에 "바로 써 보기" 단추가 보인다. 누르면 팝업이 열리고, 미리 해 본 결과, 내 에이전트(Claude Code, Codex, Antigravity)에 붙여 넣을 "설치하고 점검하기" 지시(복사 단추 하나), 설치 뒤 써 볼 예시 요청이 차례로 나온다. 화면은 방문자의 PC에서 아무것도 실행하지 않는다. 설치와 점검은 방문자의 에이전트가 방문자의 PC에서 한다. 직접 돌려 본 것만 "미리 해 본 결과"에 적고, 안 돌렸으면 "아직 설치해 검증하지 않았다"로 보인다.

소개 카드는 주차별로 본다. 주차는 ISO 주(월요일부터 일요일)이고 달은 그 주 목요일이 속한 달이다. 지난 주차의 카드는 그 주차 안에 1차 출처에서 발표되거나 나온 것만 고른다(그 주차 안에 나왔다는 날짜를 1차 출처로 증명하지 못하면 고르지 않는다). `radar.yaml`의 `week`는 그 항목을 소개한 카드의 주차다. 기준은 `skills/radar-card/SKILL.md`에 있다.

### 운영자 화면

> 이 화면은 운영자만 쓴다. `127.0.0.1`에만 열리고 주소를 바꾸는 옵션이 없다.

```
ax-radar admin
```

그러면 `http://127.0.0.1:8001/?k=<열쇠>`가 출력된다(멈추려면 Ctrl+C).

- 열쇠는 시작할 때마다 새로 만든다. 열쇠 주소로 한 번 열면 브라우저에 쿠키가 남아 같은 탭이 아니어도 이어서 쓸 수 있다. 쿠키는 브라우저를 닫거나 `ax-radar admin`을 다시 시작할 때까지만 유효하다(열쇠가 새로 바뀌므로). 그때는 새 열쇠 주소를 다시 연다. 오래된 쿠키로 열면 열쇠 주소 안내가 나오고 쿠키가 지워진다. 열쇠가 없거나 틀린 요청은 403이다. `127.0.0.1`이 아닌 호스트 이름으로 온 요청과 다른 곳에서 온 폼 전송도 받지 않는다.
- 읽는 화면의 `운영자 화면` 단추는 `http://127.0.0.1:8001/`를 새 탭으로 연다. `localhost`로 연 읽는 화면에서는 단추가 보이지 않는다(`localhost`에서 `127.0.0.1`로 가는 이동은 다른 사이트 이동이라 쿠키가 가지 않는다). 열쇠가 없으면 403 안내가 나오므로 `ax-radar admin`을 연 터미널에 출력된 열쇠 주소를 한 번 붙여 넣는다.
- 화면은 항목마다 다음 판정과 올리려면 할 일을 보인다. 시범 항목에는 붙여 넣을 프롬프트(작은 시범 과제 설계, 전후 비교, 사용법 정리)가 있다.
- 시범 항목에는 "시범 → 채택 체크리스트"가 있다. 다섯 항목을 고르면 서버가 같은 규칙으로 다시 계산해 카드에 적는다. 규칙은 "1과 4, 그리고 2나 3 가운데 하나 이상이면 효과 있음"이다(5는 권장이고 결과에 영향이 없다). 써 본 결과를 적는 메모는 선택이다.
- 연구 항목의 "자동 확인(규칙)"은 에이전트 없이 `rules/promote.yaml`의 규칙으로 `모름`인 답을 정한다. 공개 GitHub 저장소(릴리스 주소도 된다)를 `git clone`해 라이선스(파일의 제목으로 가린다), 마지막 커밋, 저장소 형태를 읽고, `SKILL.md` 폴더는 SkillSpector로, lockfile은 OSV-Scanner로 검사하고, 내장 점검(Application Inspector가 있으면 그 태그도)으로 밖으로 나가는 신호를 찾아 근거 파일에 쓴다. 작업 화면의 단계를 펼치면 실행한 명령, 종료 코드, 걸린 시간, 출력 끝 40줄이 보인다. 카드 전부를 한 번에 돌리려면 아래 "전수 검사"를 본다. `--agent`는 선택이고 기본값이 없다. 줬을 때만 "에이전트로 확인" 단추가 따로 보이고, 그 단추가 에이전트 명령을 저장소 폴더에서 한 번 실행해 `skills/radar-promote/SKILL.md`를 따르게 한다. 에이전트 확인의 작업 화면은 왼쪽에 단계 레일(준비, 에이전트 실행, 바뀐 파일 점검, 다시 판정, 결과)과 "n/N" 진행 막대를 두고, 2초마다 새로 고쳐 지금 진행 중인 단계를 펼쳐 보인다. 실패하면 무엇을 하면 되는지 안내가 나온다.
- 끝난 작업 화면의 맨 위(단계 레일 앞)에는 "결과 읽기"가 있다. 규칙으로 확인한 작업과, 카드의 답이 남은 에이전트 확인 작업에 보인다.
  - 한 줄 결론: 판정과 "질문 5개 중 N개 확인, M개 남음". 예: "연구 유지. 질문 5개 중 3개 확인, 2개 남음".
  - 질문 다섯 줄(쓸 수 있나, 업무에 맞나, 자료 반출, 출처와 이용 조건, 결격 사유): 상태 기호(✔ 예, ? 모름, ✖ 아니오)와 이번에 정한 이유나 남은 이유를 쉬운 말로 쓴다.
  - 남은 질문마다 번호 붙은 할 일: 카드 주소가 GitHub 저장소면 저장소, Security 탭, 보안 공지 목록, LICENSE 파일로 가는 링크를 단다. GitHub가 아니면 링크 없이 글로 안내한다. 쓸 수 있나(`usable`)는 실제로 돌려 본 기록(`trial.verified`)이 있어야 하므로 카드의 바로 써 보기나 `--agent`를 가리키고, 업무에 맞나(`fit`)는 사람의 판단이라 카드의 "이런 분께"와 `CONTEXT.md`를 가리킨다.
  - "근거 자세히"(접힘): 읽는 화면의 "안전한가"와 같은 네 줄(저장소 상태, 보안 검사, 의존성, 외부 전송)과 문장이다.
  - 단계 레일, 단계별 명령과 출력, 규칙 표는 그 아래에 그대로 있다.
- 연구 항목의 운영자 근거 폼은 칸마다 "어디서 보나"(카드 주소로 만든 링크), "무엇을 보나", "무엇을 적나"(선택지마다 뜻)를 보인다. 자동 확인이 읽은 값(보관 여부, 보안 공지, 외부 전송)이 있으면 출처와 날짜를 함께 보이므로 운영자는 확인만 하면 된다. GitHub에서 보관 여부와 보안 공지를 읽지 못했으면(`repo.meta_error`) 그 이유와 손으로 확인하는 순서가 폼 위에 나온다. "다른 곳에서 한 보안 검사" 묶음은 스킬 검사를 이 PC 밖에서 했을 때만 쓴다. "보안 검토(사람)"에는 읽을 것(스킬 검사 지적 `scan.top`, 의존성 상위 목록, 외부 전송 신호와 기능 태그)과 예/아니오의 기준이 적혀 있다.
- 작업 전후로 `issues/`, `radar.yaml`, `RADAR.md`의 내용과 git 상태를 비교한다. 카드 밖에서 git status가 보여 주는 파일이 바뀌었거나 에이전트가 커밋을 만들었거나 카드가 검증을 통과하지 못하거나 `proof`나 이미 정해진 답이 바뀌면 작업이 실패하고, `issues/`, `radar.yaml`, `RADAR.md`는 처음대로 되돌린다. 그 밖의 파일은 되돌리지 않고 작업 화면에 목록으로 보이니 운영자가 git으로 되돌린다.
- 시간 제한을 넘기면 어느 운영체제에서나 에이전트와 그 자식 프로세스를 모두 끝낸다(스스로 새 세션으로 떨어져 나간 프로세스는 끝내지 못한다). 에이전트가 스스로 끝난 뒤에는 Linux와 macOS에서만 남은 프로세스를 정리한다. Windows에서는 에이전트가 끝난 뒤 남은 자식 프로세스가 계속 돌 수 있다.
- 이 점검이 보지 못하는 것: `.git/` 안(훅, `.git/config`, 같은 커밋에 만든 새 브랜치와 태그), git이 무시하는 파일(`.venv/`, `site/`, `admin-runs/`, `.claude/settings.local.json`), 내용이 같은 채로 index만 바뀐 것, 저장소 밖(전역 설정, 다른 폴더). git이 없거나 저장소가 아니면 `issues/`, `radar.yaml`, `RADAR.md`만 본다.
- 성공한 확인은 그 주차 전체를 다시 판정하므로 그 주차의 다른 카드도 다시 판정될 수 있다.
- 에이전트에게 주는 "사내 데이터를 밖으로 보내지 않는다. 공개 자료를 읽으러 웹에 접속하는 것은 된다"는 말은 지시이지 차단이 아니다. 에이전트에 쓸 수 있는 통제는 조직이 승인한 에이전트를 `--agent`로 고르는 것뿐이다(`docs/egress.md`).

#### 자동 확인 규칙과 근거 파일

규칙은 `rules/promote.yaml`에 있고 사람이 고친다. 질문마다 위에서부터 보고 첫 번째로 맞는 규칙이 답을 정한다. 지금 `모름`인 답만 바뀌고 `proof`는 규칙으로 정하지 않는다. 필드는 `id`, `question`, `answer`, `when`(항목마다 `field`, `op`, `value`이고 모두 맞아야 한다), `reason`, `missing`(근거가 모자랄 때 보일 안내)이다. 연산은 `exists`, `eq`, `ne`, `gt`, `lt`, `within_days`, `older_than_days`, `in`, `matches`다. 필드가 없으면 그 조건은 맞지 않는다(`exists`만 예외). 예를 들어 보안 지적이 있으면 `clean`을 `아니오`로 하는 규칙은 다음과 같다.

```yaml
- id: clean-operator-scan-high
  question: clean
  answer: 아니오
  when:
    - {field: operator.scan_code_high, op: gt, value: 0}
  reason: 운영자가 적은 보안 검사 결과에 실행 코드 HIGH 지적이 있다
```

규칙 파일에 오류가 있으면 운영자 화면이 자동 확인 단추를 끄고 오류를 보인다. 규칙이 보는 값은 근거 파일 `issues/<주차>/evidence/<slug>.yaml`에 있다.

- `repo`: 받은 저장소에서 읽은 `license`, `last_commit`, `collected`(모은 날), `repo.kind`(`marketplace`는 `.claude-plugin/marketplace.json`, `plugin`은 `.claude-plugin/plugin.json`, `skills`는 `SKILL.md` 폴더가 하나 이상, 그 밖은 `none`), `repo.skills`(`SKILL.md` 수). `repo.kind`가 `none`이 아니면 화면에 "스킬로 바로 사용" 배지가 붙는다.
- `scan`: SkillSpector 결과. `applies`(보안 검사가 필요한가), `complete`(끝까지 했는가), `coverage`(검사 범위 %), `code_critical`, `code_high`, `recommendation`, `top`(실행 코드나 지시문의 CRITICAL, HIGH 지적 최대 8줄 "심각도 분류 스킬/파일:줄 — 패턴", 심각도와 확신이 높은 것부터). 같은 지적(스킬 이름, 파일, 시작 줄, 분류, 패턴이 같거나 `finding_id`가 같은 것)은 한 번만 센다. 한 스킬이 `skills/x`와 `plugins/p/skills/x`에 함께 있어도 한 번이다.
- `deps`: OSV-Scanner 결과. `deps.applies`(lockfile이 있으면 `예`, 없으면 `아니오`), `deps.lockfiles`, `deps.vulns`(취약점 묶음 수), `deps.high`(점수 7.0 이상), `deps.critical`(9.0 이상), `deps.runtime_critical`(dev 그룹이 아니고 경로의 폴더 이름이 `test(s)`, `bench`, `benchmarks`, `example(s)`, `doc(s)`, `documentation`, `fixtures`, `site`, `website`, `www`, `demo(s)`, `playground`, `sample(s)`, `__tests__`, `e2e`가 아닌 lockfile의 9.0 이상), `deps.unscored`(같은 실행 의존성에서 점수 `max_severity`가 없거나 숫자가 아닌 취약점 묶음 수), `deps.top`(상위 5개 "패키지@버전 (점수)").
- `net`: 내장 점검(`ax_radar/netcheck.py`)과 Application Inspector 결과. `net.checked`, `net.files`(본 파일 수), `net.telemetry`(사용 통계와 오류 보고 SDK), `net.model_hosts`(외부 모델 API 주소), `net.model_sdks`(외부 모델 SDK의 import와 의존성), `net.hosts`(그 밖의 외부 주소, 상위 20개), `net.opt_out`(끄는 방법의 흔적), `net.signals`(telemetry, model_hosts, model_sdks, hosts 수의 합), `net.truncated`(파일 수나 시간 한도에서 멈췄거나 크기 한도(1 MiB)를 넘는 코드·설정 파일을 건너뛰었으면 `예`), `net.doc_mentions`(문서에만 나온 이름. 신호로 세지 않는다. 테스트는 읽지 않는다. 스킬과 플러그인은 마크다운이 곧 프로그램이므로 `SKILL.md`, `commands/`, `agents/`, `hooks/`, `prompts/` 아래 마크다운, `SKILL.md`가 있는 폴더의 마크다운은 코드로 센다), `net.tags`(Application Inspector의 `OS.Network.Connection.*`, `AI.*`, `CloudServices.*` 태그. 도구가 없으면 빈 목록).
- `repo`의 자동 메타(`AX_RADAR_ALLOW_NETWORK=1`일 때 GitHub API에서 읽음): `repo.archived`(예/아니오), `repo.advisories`(없음/있음, 어느 패키지 줄에도 고친 버전(`patched_versions`)이 없는 공개 보안 공지가 있으면 `있음`. 지금 줄에 고친 버전이 있고 옛 줄에만 없는 공지는 고쳐진 것으로 본다), `repo.advisories_open`(수), `repo.meta_source`, `repo.meta_date`. 읽지 못하면 이 값들 없이 `repo.meta_error`(이유)만 남는다. 규칙은 계산 필드 `check.archived`, `check.advisories`를 본다. 운영자가 적은 값이 있으면 그 값이고 없으면 `repo`의 자동 값이다.
- `operator`: 운영자가 화면에서 적은 `archived`, `advisories`, `data_out`, `source_link`, `scan_reviewed`(보안 검토(사람): 예/아니오), `scan_review_note`, 그리고 다른 곳에서 한 보안 검사를 적는 `scan_tool`, `scan_date`, `scan_recommendation`, `scan_code_critical`, `scan_code_high`. 이 값으로 `clean-operator-scan-critical`, `clean-operator-scan-high`, `clean-ok-operator-scan` 규칙이 돈다.

규칙 파일은 v1.3이다. v1.3에서 `clean-ok-reviewed-partial`이 더해졌다. 보안 검사를 끝까지 하지 못했어도(`scan.complete: 아니오`) 사람이 검사기가 다 보지 못한 파일(`scan.partial_files`, 최대 10개)과 지적을 읽고 근거 폼의 '보안 검토(사람)'에 `예`를 적으면 최근 1년 안의 커밋, `check.archived: 아니오`, `check.advisories: 없음`을 함께 보고 `clean`을 `예`로 한다(의존성은 따지지 않는다). 검사 범위(`scan.coverage`)는 SkillSpector 결과의 맨 위 값이 아니라 스킬별 값을 구성 요소 수로 가중 평균해 읽는다. 아래는 v1.2의 설명이다. v1.2에서 `clean` 규칙이 `check.archived`, `check.advisories`를 보고(운영자 값이 이긴다), `repo.kind`가 `none`인 저장소는 운영자의 `scan_reviewed: 예`로 `clean-ok-reviewed-none` 규칙이 맞는다. 사람이 읽지 않은 자동 `clean-ok-*` 규칙(`clean-ok-scanned`, `clean-ok-operator-scan`, `clean-ok-not-skill`과 `-auto`판)은 모두 `check.advisories: 없음`에 더해 안전한 의존성을 요구한다. 본문에 `-auto`가 붙은 규칙은 `deps.applies: 예`, `deps.runtime_critical: 0`, `deps.unscored: 0`이고, 붙지 않은 규칙은 `deps.applies: 아니오`(lockfile 없음)다. 그래서 실행 의존성에 CRITICAL이 있는 저장소는 스캔이 깨끗해도 `clean`이 `모름`으로 남는다. 사람이 검토한 규칙(`clean-ok-reviewed*`)은 의존성을 따지지 않는다. GitHub 읽기는 로그인 없이 시간당 60번이라, 한도에 걸리면 그 실행에서는 더 읽지 않고 `repo.meta_error`에 이유를 적는다. 보안 공지는 첫 100건만 읽는다. `ax-radar check-all`은 연구 카드가 아니어도 스킬 검사를 끝까지 한 카드의 `scan:` 줄을 고친다(답과 판정은 그대로). SkillSpector 지적은 정적 검사라 오탐이 있어(환경변수에서 API 키를 읽는 호출, 하위 프로세스에 `os.environ`을 넘기는 코드, 설치 문서의 설정 파일 경로 등) 자동으로 `아니오`를 주지 않는다. 안내에 "보안 검사 지적 N건을 사람이 읽고 근거 폼의 '보안 검토(사람)'에 적는다(scan.top)"와 `scan.top`이 보인다. 지적이 있으면 `clean-ok-scanned` 규칙이 맞지 않아 `clean`은 `모름`으로 남는다. 사람이 `scan.top`을 읽고 근거 폼의 '보안 검토(사람)'에 `예`(문제없다고 봤다) 또는 `아니오`(실제 문제다)를 적고(`scan_review_note`에 메모 300자까지), `예`이면 `clean-ok-reviewed`(저장소 형태가 `none`이면 `clean-ok-reviewed-none`)가, `아니오`이면 `clean-reviewed-bad`가 답을 정한다. `clean-ok-reviewed`는 `scan.complete: 예`, 최근 1년 안의 커밋, `check.archived: 아니오`, `check.advisories: 없음`을 함께 보고 의존성은 따지지 않는다(사람이 읽었다). 사람이 읽지 않은 `clean`의 ok 규칙은 lockfile이 없는 판(`deps.applies: 아니오`)과 `-auto`판(`deps.applies: 예`, `deps.runtime_critical: 0`, `deps.unscored: 0`) 두 벌이고, 두 벌 모두 `check.advisories: 없음`도 함께 본다(점수 없는 취약점은 CRITICAL일 수 있어 자동 `예`를 막는다). 의존성 취약점만으로는 자동으로 `아니오`를 주지 않는다(lockfile이 설치할 버전과 다를 수 있다). `deps.runtime_critical`이 0보다 크면 `clean`은 `모름`으로 남고 안내에 `deps.top`이 보인다. `clean-ok-operator-scan`은 `operator.scan_tool`이 있고 `operator.scan_date`가 1년 안일 때만 맞는다. `data-local-auto`는 `net.checked: 예`, `net.truncated: 아니오`, `net.signals: 0`, `net.tags: []`이면 `data`를 `예`로 한다. 신호가 있어도 자동 `아니오`는 없고 안내에 찾은 신호를 보인다. 자동 `data` `예`는 정적 신호로 한 추정이고, 운영자가 적은 `data_out`이 최종이다. 운영자 규칙(`data-out`, `data-local`)이 자동 규칙보다 앞에 온다. `source`의 허용 목록에는 0BSD와 Unlicense도 있다.

보안 검사가 필요한 항목(`scan.applies: 예`)은 받은 저장소에 `SKILL.md` 폴더가 있거나, 루트에 `skills/`나 `.claude-plugin/plugin.json`이 있거나, 카드의 제목, 요약(`one_liner`), 태그에 MCP, 스킬(skill), 플러그인(plugin)이 있거나, 카드의 `install`이 `필요`인 것이다. SkillSpector는 `SKILL.md` 폴더만 `--no-llm`으로 검사하고 저장소 전체는 검사하지 않는다. 루트에 `SKILL.md`가 있으면 루트를 스킬 하나로, 아니면 `SKILL.md` 폴더들의 부모 폴더마다 `--recursive`로 돌리고(한 부모에 32개가 넘으면 `--max-skills`) 결과를 합친다(권고는 가장 나쁜 것, 지적 수는 합, 범위는 파일 수로 가중한 평균). 시간 제한은 1800초다. `SKILL.md` 폴더 없이 카드만 해당하면 단계는 "건너뜀"이고 `clean`은 `모름`으로 남으니, 다른 곳에서 한 검사 결과를 근거 폼(`operator.scan_*`)에 적으면 `clean-ok-operator-scan`이 볼 수 있다. SkillSpector가 상태를 `complete`로 알리거나 검사 범위가 80% 이상이면 끝까지 한 검사(`scan.complete: 예`)로 세고, 그렇지 않은 부분 검사의 지적은 세지 않는다. 끝까지 한 자동 검사 뒤에는 카드 머리말의 `scan:`을 `권고 (점수점)` 꼴(예: `SAFE (12점)`)로 고친다. 그 줄이 한 줄 값이 아니면 고치지 않고 결과 화면에 적는다. SkillSpector, OSV-Scanner, Application Inspector와 git은 저장소 밖에 설치한다. 저장소 안(예: `.venv`)에 있는 것은 쓰지 않고 단계 메모에 그렇게 적는다. 설치는 아래 "검사 도구 설치"를 본다.

규칙이 답을 바꾸면 그 질문의 "판정과 근거" 줄을 맞은 규칙의 `reason`, 규칙 이름, 근거 파일, 날짜로 다시 쓴다. 카드 머리말의 `reason`은 자동으로 고치지 않는다. `judge`가 그 값을 `radar.yaml`과 `RADAR.md`에 옮기므로, 결과 화면의 안내대로 `reason`을 사람이 고쳐야 한다.

#### 검사 도구 설치

도구는 모두 선택이다. 없으면 그 단계가 "건너뜀"이 되고 그 답은 근거가 모자라 `모름`으로 남는다. 셋 다 LLM과 GPU를 쓰지 않는다. 저장소 밖에 설치해 PATH에 둔다.

| 도구 | 설치 | 보는 것 | 밖으로 가는 것 |
| --- | --- | --- | --- |
| SkillSpector | `uv tool install skillspector`(또는 `pipx install skillspector`) | `SKILL.md` 폴더 | 의존성 이름(OSV.dev 조회) |
| OSV-Scanner | Windows는 `winget install Google.OSVScanner`, 그 밖은 GitHub 릴리스의 실행 파일 | lockfile 의존성의 알려진 취약점 | 패키지 이름과 버전(api.osv.dev 조회) |
| Application Inspector | GitHub 릴리스 zip을 내려받아 해시를 확인하고 사용자 폴더에 푼 뒤 그 폴더를 PATH에 더한다. .NET 10 런타임이 필요하다. 실행 파일 이름은 `ApplicationInspector.CLI`나 `appinspector` | 기능 태그(네트워크, AI, 클라우드) | 없음(로컬 분석) |

외부 전송 확인은 Application Inspector 없이 내장 점검만으로도 돈다. 사내에 .NET이 없으면 Application Inspector는 설치하지 않아도 된다.

#### 전수 검사

```
ax-radar check-all
ax-radar check-all --jobs 4 --only skill-tool --only 2026-W49/other-tool
```

- 대상은 주소가 GitHub 저장소인 카드다. 판정이 AI가 정한 연구인 카드는 운영자 화면의 자동 확인(규칙)과 같은 흐름 전체(근거 수집, 규칙, 카드 쓰기, 그 주차 다시 판정)를 돈다. 그 밖의 GitHub 카드(시범, 보류, 사람 판정 등)는 근거 파일만 쓴다. 답, 판정, 카드는 바꾸지 않는다.
- 근거 수집(받기, SkillSpector, OSV-Scanner, 내장 점검, Application Inspector)은 `--jobs N`개씩 병렬로 한다. 기본은 CPU 수 - 1이고 최대 8이다. 직접 줄 때는 1에서 16까지다. 근거 파일 쓰기, 규칙, 카드 쓰기, 다시 판정은 한 장씩 차례로 한다. `--only`는 `<slug>`나 `<주차>/<slug>`로 고른 카드만 검사하고 여러 번 줄 수 있다.
- 카드마다 `<주차>/<slug>: <결과>` 한 줄, 끝에 합계 한 줄을 출력한다. 요약은 `admin-runs/check-all-<시각>/summary.json`에, 카드마다 단계 기록(`result.json`)과 로그는 같은 폴더의 `<주차>-<slug>/`에 남는다. 실패한 카드가 있으면 1로 끝난다.
- 운영자 화면과 같은 보호를 쓴다. 한 장을 적용하다 오류가 나거나 `issues/`, `radar.yaml`, `RADAR.md`, `data/runs.jsonl`(판정이 쓰는 기록) 밖의 파일이 바뀌면 그 카드만 실패하고 그 카드가 바꾼 것만 되돌린다. 병렬 수집 중에 바깥 파일이 바뀌면 어느 카드의 도구가 바꿨는지 가릴 수 없으므로 그때 수집한 카드를 모두 실패로 적는다. 바깥 파일은 되돌리지 않고 목록으로 보이니 운영자가 git으로 되돌린다.
- 운영자 화면의 작업이 도는 동안 check-all을 돌리지 않는다. 둘 다 같은 파일을 쓰고 되돌리므로 한쪽이 다른 쪽의 변경을 되돌릴 수 있다. 그래서 둘은 잠금 파일 `admin-runs/.lock`을 같이 쓴다. 잠금이 있으면 check-all은 안내를 내고 1로 끝나고, 운영자 화면은 새 작업과 기록을 409로 거절한다. 6시간이 지난 잠금은 죽은 작업의 것으로 보고 넘겨받는다.
- 모델을 쓰지 않아 토큰이 들지 않는다. 밖으로 가는 것은 자동 확인과 같다.

밖으로 접속하는 곳은 넷이다. `collect`의 `fetch_url`(공개 피드), 자동 확인의 `git clone`(공개 GitHub 저장소), SkillSpector `--no-llm`(공개 의존성 이름 조회), OSV-Scanner(받은 공개 저장소 lockfile의 패키지 이름과 버전을 api.osv.dev에 조회). Application Inspector와 내장 점검은 밖으로 보내지 않는다. 사내 데이터는 어느 것으로도 나가지 않는다. 사내 코드와 문서는 어느 검사 도구에도 넣지 않는다. 이 도구들은 `ax-radar egress-check`가 보는 것(환경 변수, git 원격)이 아니라서 egress-check는 바뀌지 않았다.

### 명령

| 명령 | 하는 일 | 주요 옵션 |
| --- | --- | --- |
| `ax-radar collect` | 소스에서 새 항목을 모은다 | |
| `ax-radar inbox` | 분류하지 않은 항목을 JSON으로 낸다 | `--limit`(기본 50), `--out` |
| `ax-radar triage-apply` | 분류 JSON을 검증하고 저장한다 | 인자: 분류 JSON 파일 |
| `ax-radar issue` | 주간 브리핑 README를 만든다 | `--week`(YYYY-Www), `--top`(기본 10) |
| `ax-radar judge` | 그 주의 카드를 읽어 `radar.yaml`에 판정을 반영한다 | `--week`(YYYY-Www) |
| `ax-radar digest` | 그 주의 소개 카드를 메신저나 메일에 붙여 넣을 글로 화면에 낸다(파일을 쓰지 않는다) | `--week`(YYYY-Www), `--url`(화면 주소) |
| `ax-radar render` | `radar.yaml`로 `RADAR.md`를 만든다 | |
| `ax-radar site` | 읽는 화면을 `site/index.html` 한 파일로 쓴다 | |
| `ax-radar serve` | 읽는 화면을 HTTP로 내준다 | `--host`(기본 `127.0.0.1`), `--port`(기본 8000) |
| `ax-radar admin` | 운영자 화면을 `127.0.0.1`에만 연다. 판정을 올리는 할 일, "자동 확인", 시범 → 채택 체크리스트가 있다 | `--port`(기본 8001), `--agent`(선택, 기본 없음) |
| `ax-radar check-all` | GitHub 카드 전부의 근거를 병렬로 모은다. AI가 판정한 연구 카드는 규칙으로 답을 정하고 다시 판정하며, 나머지는 근거 파일만 쓴다 | `--jobs`(기본 CPU 수 - 1, 최대 8, 직접 주면 16까지), `--only`(여러 번) |
| `ax-radar egress-check` | 이 복제본에서 밖으로 나가는 경로가 막혀 있는지 본다 | 모든 명령 공통의 `--root`는 하위 명령 앞에 쓴다(`ax-radar --root DIR egress-check`) |

모든 명령은 `--root`로 저장소 루트를 받는다. 기본은 현재 폴더다. `--root`는 하위 명령 앞에 쓴다(`ax-radar --root DIR collect`). `--out FILE`과 `triage-apply`의 파일 경로는 `--root`가 아니라 현재 폴더 기준이다.

명령의 도움말(`ax-radar --help`, `ax-radar <명령> --help`)은 한국어다.

### 자동 수집

`.github/workflows/collect.yml`이 매일 21:17 UTC(06:17 KST)에 돌고 `data/`를 커밋한다. Actions 탭에서 수동으로 실행할 수도 있다. 실패한 소스는 `data/runs.jsonl`의 `failed`에 남는다. 처음 며칠은 이 기록을 보고 죽은 소스를 정리한다. 워크플로가 매일 `data/`를 커밋하므로 로컬에서 `ax-radar collect`나 `ax-radar triage-apply`를 돌리기 전에 `git pull`을 먼저 한다. 워크플로가 매일 수집하므로 로컬 `collect`는 선택이다.

### 설정

- `sources.yaml`: 수집 소스. `type`은 `feed`, `github_releases`, `github_search` 셋이다. `filter: false`는 키워드 거름을 끈다. `keywords`는 거름에 쓰는 단어이고, `max_age_days`보다 오래된 항목은 버린다.
- `radar.yaml`: 판정 목록. `ax-radar judge`가 쓰는 파일이다. 필드는 `name`, `url`, `what`, `tags`, `checked`, `criteria`(여섯 질문의 답), `verdict`(`criteria`에서 계산한 값), `reason`, `judged_by`, 선택 `week`(소개한 카드의 주차)와 `install`이다. 사람이 판정을 바꾸면 그 항목에 `judged_by: 사람`으로 적고 `judge`는 그 항목을 덮어쓰지 않는다. `judge`는 파일을 처음부터 다시 쓰므로 손으로 적은 줄 주석은 남지 않는다. `verdict`는 채택, 시범, 연구, 참고, 보류 중 하나이고 `tags`는 기구, 공정, 설비, 로봇, SW, 스태프, 마케팅, 공통 중에서 고른다.
- `CONTEXT.md`: 조직 맥락. 분류와 카드 작성 때 에이전트가 읽는다.
- 값 목록을 바꾸려면 `ax_radar/vocab.py`를 고친다.

### 스킬을 에이전트에 연결하기

스킬은 `skills/`에 있고 `AGENTS.md`가 가리킨다. 쓰는 도구가 스킬 폴더를 자동으로 찾게 하려면 그 도구의 스킬 위치에 두 폴더를 복사한다. 위치는 도구마다 다르므로 각 도구의 문서를 확인한다.

## 두 구역과 외부 전송

- **공개 구역**: 공개 저장소(GitHub)와 GitHub Actions, 또는 개인 PC. 공개 정보만 다루고 외부 접속이 허용된다.
- **사내 구역**: 조직 안의 복제본과 사내 git. 공개 구역에서 `git pull`로 받기만 한다. 사내 데이터(파일, 키, 토큰, 내부 정보)를 밖으로 보내지 않는다. 공개 자료를 읽으러 웹에 접속하는 것은 된다.

데이터는 공개 구역에서 사내 구역으로만 흐른다. 반대 방향은 없다. 막는 것은 나가는 방향뿐이다. 화면 서버에 들어오는 접속은 막지 않는다.

구역별로 하는 일은 아직 정해지지 않았다(잠정). 사내로 옮기기 전에는 공개 구역에서 수집, 분류, 카드, 판정을 모두 한다. 옮긴 뒤에는 공개 구역은 수집만 하고, 분류와 카드와 판정은 사내 구역에서만 한다.

네트워크는 기본으로 막혀 있다. 환경 변수 `AX_RADAR_ALLOW_NETWORK=1`이 있을 때만 `ax-radar collect`가 밖으로 접속한다. 이 변수는 공개 피드와 GitHub API(공개 저장소의 보관 여부와 보안 공지. 보내는 것은 소유자와 이름뿐, 토큰 없음, 로그인 없는 한도 시간당 60회)만 읽게 하므로 사내 구역에서도 켤 수 있다. 토큰 변수(`GITHUB_TOKEN`, `GH_TOKEN`)는 사내 구역에 두지 않는다. 밖으로 접속하는 곳은 위 "자동 확인 규칙과 근거 파일"에 적은 넷뿐이다.

복제본이 밀봉됐는지는 `ax-radar egress-check`로 확인한다. 이 명령은 시작 폴더와 그 부모 폴더에서 저장소를 찾는다. 저장소가 전혀 없으면 `git 저장소가 아님`이 나오는데 그때는 푸시 점검이 적용되지 않은 것이다. 복제본을 확인하는 사람은 `원격 저장소 푸시` 줄이 `공개 호스트로 가는 푸시 주소 없음`처럼 그 복제본의 결과를 말하는지 본다. `.git/config`가 다른 파일을 끌어오면(`[include]`) 그 파일을 읽지 못하므로 `설정 포함 규칙` 줄이 열림으로 나온다. 사내 구역에서는 0으로 끝나야 하고, 공개 구역에서는 1로 끝나는 것이 정상이다. 경로 목록과 사내 설치 절차는 `docs/egress.md`에 있다.

## 주의와 하지 않는 것

### 주의

- 공개 소스만 모은다. 원문은 300자 이내 발췌와 링크만 남긴다.
- 별 수는 부풀릴 수 있다. 새 저장소는 검사와 판정을 거친 뒤에만 쓴다.
- 판정은 기준의 질문 답에서 계산한다. 채택은 사내에서 써 본 기록이 있을 때만 나온다.
- `radar.yaml`의 12건은 초기 목록이다.
- 코드는 MIT 라이선스다(`LICENSE`). 모은 항목의 제목과 요약의 권리는 각 출처에 있다.

### 하지 않는 것

DB, 로그인, 통계가 있는 대시보드(읽기 전용 화면 한 쪽만 내준다), LLM API 직접 호출, 메신저 발송, 개인 단위 계측, 자동 설치.

### 소스 확인 상태

2026-12-11 첫 실제 수집에서 소스 26개(피드 16개, GitHub 릴리스 6개, GitHub 검색 4개)가 모두 응답했다. 그 뒤의 상태는 `data/runs.jsonl`의 `failed`로 확인한다.

Windows에서 `CERTIFICATE_VERIFY_FAILED`로 실패하는 소스가 있으면 그 주소를 브라우저로 한 번 열고 다시 돌린다. Windows는 루트 인증서를 처음 쓸 때 내려받는데 Python은 그 과정을 시작하지 못한다.

## 개발에 참여하기

코드, 테스트, 스킬, 설정을 바꾸려면 `docs/process/DEVELOPMENT.md`의 절차를 따른다. `tools/process_gate.py`가 CI와 푸시 전 훅에서 이 절차의 산출물을 검사한다. 복제본마다 한 번 할 일은 둘이다.

```
python3 tools/clone_setup.py   # Windows: python tools/clone_setup.py
claude plugin install superpowers@claude-plugins-official --scope project
```

첫 줄은 푸시 전 훅을 켜고(`git config core.hooksPath .githooks`와 같다) 사내 구역의 푸시를 막는다. 둘째 줄은 Superpowers 플러그인을 설치하며 github.com에 닿아야 한다. 닿지 않으면 `DEVELOPMENT.md`를 손으로 따른다.

### 만든 방법

aidlc.sh 추천기에서 고른 Superpowers 워크플로(설계, 계획, 서브에이전트 구현, 리뷰)로 만들었다. 설계는 `docs/superpowers/specs/2026-12-11-ax-radar-design.md`, 계획은 `docs/superpowers/plans/2026-12-11-ax-radar-mvp.md`에 있다.

## 파일 구조

```
ax_radar/            vocab.py  rubric.py  store.py  collect.py  render.py  triage.py  issue.py  textfmt.py  site.py  serve.py  admin.py  netcheck.py  rules.py  trial.py  egress.py  cli.py  __main__.py
tests/               fixtures/ 포함
skills/              radar-triage/SKILL.md  radar-card/SKILL.md  radar-card/card-template.md  radar-promote/SKILL.md
CONTEXT.md           조직 맥락 (분류와 카드 작성 때 에이전트가 읽는다)
sources.yaml         수집 소스와 키워드
radar.yaml           판정 목록 (사람이 관리)
RADAR.md             판정 목록 (render가 생성)
data/                items.jsonl  triage.jsonl  runs.jsonl
issues/<주차>/        README.md  cards/<slug>.md  evidence/<slug>.yaml
rules/promote.yaml   자동 확인 규칙(v1.3)
.github/workflows/   ci.yml  collect.yml
docs/process/       DEVELOPMENT.md  (개발 절차)
docs/egress.md       외부 전송 점검표와 사내 설치 절차
docs/tool-log/       README.md  (오픈소스 AI 도구 사용 기록. 도구를 쓰기 전에 docs/tool-log/README.md의 목록을 읽는다)
tools/               process_gate.py  clone_setup.py  session_start.sh  (절차 검사, 복제 후 설정, 세션 시작 훅이 부르는 스크립트)
.claude/settings.json  세션 시작 훅(tools/session_start.sh를 부른다)
LICENSE              MIT 라이선스
AGENTS.md  CLAUDE.md  README.md  pyproject.toml
```

## 라이선스

코드는 MIT 라이선스다(`LICENSE`). 모은 항목의 제목과 요약의 권리는 각 출처에 있다.
