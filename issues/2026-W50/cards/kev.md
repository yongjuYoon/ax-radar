---
title: Kev
url: https://github.com/jaredpalmer/kev
one_liner: 문서를 읽고 예/아니오 질문에 확률로 답해 주는 소형 판정 모델을 내 PC에서 돌리게 해 주는 도구
tags: [SW]
install: 필요
time: 1시간
criteria:
  usable: 예
  fit: 예
  data: 예
  source: 예
  clean: 모름
  proof: 모름
reason: 내 PC에서 돌리는 Apache-2.0 소형 모델이다. 보안 권고는 없으나 의존성 조회에서 실행 시 쓰이는 치명 취약점이 나와 사람이 읽고 판단해야 한다. 판정 정확도는 만든 쪽의 수치이므로 사내 자료로 재 봐야 한다.
scan: DO_NOT_INSTALL (74점)
checked: 2026-12-13
trial:
  needs: [Python 3.12 또는 3.13, uv, git, NVIDIA GPU 또는 Apple Silicon 권장]
  setup:
    - git clone https://github.com/jaredpalmer/kev
    - uv sync --directory kev --extra serve
  check: uv run --directory kev --extra serve python -m kev.serve --help
  prompt: |
    Kev-4B 서버를 uv run --directory kev --extra serve python -m kev.serve --run jaredpalmer/kev-4b --port 8009로 띄워 줘(처음에는 모델을 내려받아 오래 걸린다). 그다음 내가 지어낸 설비 알람 문구 열 개를 만들고, 각각에 대해 "지금 사람이 확인해야 하는가"를 예/아니오 확률로 묻는 짧은 스크립트를 README의 /v1/systemone 형식으로 써서 돌려 줘. 끝나면 서버를 꺼 줘.
  verified: 2026-12-12
  verified_on: Windows 11, Python 3.13, uv (설치와 서버 도움말까지 확인. 모델을 내려받아 서버를 띄우지는 않음)
  verified_result: "usage: serve.py [-h] [--run RUN] [--fallback FALLBACK] [--host HOST]"
---

## 이런 일을 해 준다

- 긴 글을 읽고 예/아니오 질문에 보정된 확률로 답한다. 최대 6만 5천 토큰(글자 조각 단위)까지 받는다.
  예: 설비 알람 문구와 "지금 사람이 확인해야 하는가"를 넣으면 → 예일 확률이 나온다.
- 선택지와 점수 질문에도 답한다.
  예: 점검 기록과 선택지를 주면 → 선택지별 확률이 나온다.
- 서버를 내 PC(127.0.0.1)에서 돌린다. 호스팅 서비스 Jev를 부르던 코드를 그대로 돌릴 수 있다고 한다.
  예: 기존 코드의 주소만 → 내 PC로 바꿔 돌린다.

## 이런 분께

- **SW:** 서버를 띄워 코드에 연결한다. 에이전트가 쓰는 도구가 아니라 코드에서 부르는 분류기라 SW 직군의 작업이 먼저 필요하다.
- **설비:** 연결된 뒤 알람 문구나 점검 기록을 "즉시 조치 필요 여부"로 분류한다.
- **스태프:** 연결된 뒤 계약서나 구매 문서에서 특정 조항이 있는지 거른다.

## 써 보면 이렇게

입력: 지어낸 설비 알람 문구와 "지금 사람이 확인해야 하는가"라는 질문.
결과: 예/아니오 확률. 이 동작은 서버 도움말까지만 확인했고 모델을 받아 띄워 보지는 않았다.

## 쓰기 전에 알아 둘 것

- GPU(그래픽 카드)가 필요하다. 4B는 L40S급을 권하고 0.8B는 4GB 급 GPU로 돈다고 한다. CPU만으로는 느릴 수 있어 확인 필요.
- 정확도 수치(새 출처 4B 0.817/0.838 등)는 만든 쪽이 잰 것이다. 사내 알람 문구나 한국어 문서에서의 정확도는 확인 필요.
- 6만 5천 토큰까지 받지만 0.8B, 4B, 9B가 정확한 길이는 8,192 토큰까지다.
- 서버는 기본으로 인증이 없다. `--host 0.0.0.0`으로 열면 KEV_API_KEY를 설정한다.
- 문서의 Modal 배포는 외부 서비스이므로 쓰지 않는다.
- 저장소는 스킬 2건을 함께 담고 있다. 스킬 검사(SkillSpector `--no-llm`)는 DO_NOT_INSTALL을 냈다. 발견을 읽은 뒤 에이전트의 스킬 폴더에 둔다.
- 의존성 조회(OSV)에서 치명 11건을 포함한 취약점 123건이 나왔다. 사람이 읽고 판단한다.
- 코드에서 anthropic SDK 사용이 검출됐다. 서버 추론 경로가 아니라 평가나 보조 코드로 보이나 확인 필요. 사용 통계 전송은 검출되지 않았다.
- PyPI의 kev는 다른 패키지이니 pip로 설치하지 않는다.

## 시작하는 법

설치가 필요하다. 약 1시간 걸린다. Python 3.12 또는 3.13, uv, git이 필요하다. 첫 실행에서 모델을 내려받는다.

1. 저장소를 받는다(아래 명령 1).
2. 설치한다(아래 명령 2).
3. 서버를 띄운다(아래 명령 3). 첫 실행은 오래 걸린다.

설치 없이는 Hugging Face의 데모 페이지가 있으나 입력이 외부로 가므로 가상의 글만 넣는다.

```
# 1. 저장소 받기
git clone https://github.com/jaredpalmer/kev
# 2. 설치
uv sync --directory kev --extra serve
# 3. 서버 띄우기
uv run --directory kev --extra serve python -m kev.serve --run jaredpalmer/kev-4b --port 8009
```

## 자주 묻는 질문

- **사내 알람 기록을 넣어도 되나?** 모델을 받은 뒤에는 내 PC의 서버에서 추론하고, 서버는 기본으로 로컬만 받는다. 데모 페이지에는 넣지 않는다.

## 판정과 근거

- 지금 쓸 수 있는 물건인가: 예. Kev 1.0(2026-10-02 KST)이 나왔고 저장소는 2026-12-12까지 갱신됐다. https://github.com/jaredpalmer/kev/releases/tag/kev-1.0
- 업무에 쓸 곳이 있는가: 예. 설비 알람 분류와 문서 조항 확인에 댈 수 있다. (CONTEXT.md)
- 사내 자료를 밖으로 보내지 않고 쓸 수 있는가: 예. 모델을 받은 뒤에는 내 PC의 서버에서 추론한다. 서버는 기본으로 로컬만 받는다. https://github.com/jaredpalmer/kev#run-it-locally
- 출처와 이용 조건이 확인되는가: 예. 저장소는 Apache-2.0이고 기반 모델 Qwen3.5와 Qwen3.8도 Apache-2.0으로 표기돼 있다. 27B는 Qwen의 후속 학습본을 쓰며 학습 자료를 모른다고 적는다. https://github.com/jaredpalmer/kev
- 알려진 결격 사유가 없는가: 모름. 최근 1년 안에 갱신됐고 보관 처리되지 않았으며 보안 권고는 0건이다. 스킬이 따로 있으나 이 카드의 대상은 모델과 서버다. 다만 2026-12-13의 SkillSpector 검사(`--no-llm`, 스킬 2건)는 DO_NOT_INSTALL(74점, 문서 HIGH 1건)을 냈고 의존성 조회(OSV)에서 치명 11건을 포함한 취약점 123건이 나왔다(pillow, next, cross-spawn 등, 저장소 전체의 잠금 파일 4개 기준). 발견은 사람이 읽어야 하며 자동으로 결격 처리하지 않는다. 실행 시 쓰이는 의존성의 치명 취약점이 11건이라 검토 전에는 모름으로 둔다.
- 사내에서 써 보고 효과를 확인했는가: 모름. 아직 써 보지 않았다.

## 출처

- [Kev 저장소와 README](https://github.com/jaredpalmer/kev) (2026-12-12)
- [Kev 1.0 릴리스](https://github.com/jaredpalmer/kev/releases/tag/kev-1.0) (2026-12-12)
