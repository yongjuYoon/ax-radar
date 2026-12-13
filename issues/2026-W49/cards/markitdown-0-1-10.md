---
title: MarkItDown 0.1.10
url: https://github.com/microsoft/markitdown
one_liner: 워드, 엑셀, 파워포인트, PDF를 AI가 읽기 좋은 글(마크다운)로 바꿔 주는 마이크로소프트의 파이썬 도구
tags: [공통, 스태프, 마케팅, SW]
install: 필요
time: 10분
criteria:
  usable: 예
  fit: 예
  data: 예
  source: 예
  clean: 모름
  proof: 모름
reason: 내 PC에서 문서를 변환해 에이전트에 넘기는 데 바로 쓸 수 있지만 보안 검사 결과가 아직 없다
scan: 미검사
checked: 2026-12-13
trial:
  needs: [Python 3.10 이상]
  setup:
    - pip install 'markitdown[all]'
  check: markitdown --version
  prompt: |
    공개 자료인 PDF 한 개와 워드 파일 한 개를 `markitdown 파일이름 -o 결과.md`로 마크다운으로 바꿔 줘.
    그 결과를 읽고 각 문서의 요약을 다섯 줄로 쓰고, 표가 있었다면 표가 깨지지 않고 나왔는지도 알려 줘.
    사내 자료는 쓰지 말고 공개 자료로만 해 줘.
  verified: 2026-12-12
  verified_on: Windows 11, Python 3.13
  verified_result: markitdown 0.1.10
---

## 이런 일을 해 준다

- 워드, 엑셀, 파워포인트, PDF, HTML 문서를 제목과 표가 살아 있는 마크다운(간단한 서식 글)으로 바꾼다.
  예: 규정집 PDF를 주면 → 제목 구조가 남은 `.md` 글 파일을 받는다.
- AI에게 원본 파일 대신 변환 결과를 주게 해 글자 수를 줄이고 구조를 남긴다.
  예: 점검 기록 엑셀을 변환해 에이전트에 넘기면 → 요약이나 비교를 시킬 수 있다.
- 변환은 내 PC에서 명령 한 줄로 돈다.
  예: `markitdown 파일 -o 결과.md`를 실행하면 → 결과.md가 만들어진다.

## 이런 분께

- **스태프:** 규정집, 계약서 PDF를 변환해 요약이나 비교를 시킨다.
- **마케팅:** 시장 보고서 PDF를 변환해 요약이나 비교를 시킨다.
- **SW:** 코딩 에이전트에 변환부터 요약까지 한 번에 시킨다.
- **공통:** 문서 검색과 요약 같은 사무 업무에 쓴다. 공정과 설비 엔지니어는 설비 매뉴얼과 점검 기록(엑셀)을 변환해 검색이나 정리에 넘길 수 있다.

## 써 보면 이렇게

입력: 공개 자료 PDF 한 개와 워드 파일 한 개를 `markitdown 파일이름 -o 결과.md`로 변환한다.
결과: 마크다운 파일이 나온다. 이 PC에서 HTML 한 줄을 변환해 제목이 `#`으로 나오는 것까지 확인했고, 표와 스캔 PDF의 품질은 확인하지 못했다.

## 쓰기 전에 알아 둘 것

- `[all]`은 의존 패키지가 많아 설치가 크다. 필요한 형식만 `markitdown[pdf,docx,pptx]`처럼 고를 수 있다.
- 변환 품질(표, 스캔 PDF)은 문서마다 다르며 수치로 재지 않았다.
- 사내 문서를 변환한 결과는 AI에 넘기기 전에 내용을 직접 확인한다.
- 이미지 설명과 Azure 문서 인텔리전스(Azure의 문서 읽기 서비스) 같은 선택 기능은 외부 서비스를 부르므로 쓰지 않는다. 코드에 openai SDK가 있고 문서는 Azure OpenAI 연결 예를 든다.
- 보안 검사(SkillSpector) 결과가 아직 없다.

## 시작하는 법

설치가 필요하다(Python 3.10 이상). 약 10분. 필요한 승인이나 계정은 확인되지 않았다.

1. `pip install 'markitdown[all]'`로 설치한다.
2. `markitdown 파일 -o 결과.md`를 실행한다.
3. 코딩 에이전트가 있으면 변환부터 요약까지 한 번에 시킨다.

## 자주 묻는 질문

- **사내 문서를 변환해도 되나?** 기본 변환은 내 PC에서 돈다. 외부를 부르는 선택 기능만 쓰지 않으면 된다.

## 판정과 근거

- 지금 쓸 수 있는 물건인가: 예. PyPI에서 설치해 쓰는 공개 도구다. 이 PC(Windows 11, Python 3.13)의 가상환경에서 설치해 `markitdown --version`이 0.1.10을 냈고, HTML 한 줄을 변환해 제목이 `#`으로 나오는 것을 확인했다. (GitHub 릴리스 v0.1.10)
- 업무에 쓸 곳이 있는가: 예. 문서 검색과 요약, 사무 업무에 댈 수 있다. (CONTEXT.md)
- 사내 자료를 밖으로 보내지 않고 쓸 수 있는가: 예. 기본 변환은 내 PC에서 돈다. 외부를 부르는 선택 기능은 쓰지 않으면 된다. (공식 README)
- 출처와 이용 조건이 확인되는가: 예. 마이크로소프트 저장소이고 MIT다. (GitHub 저장소)
- 알려진 결격 사유가 없는가: 모름. 최근에 갱신되고 보관 처리되지 않았지만 보안 검사(SkillSpector) 결과가 없고, 의존성 조회(OSV)는 잠금 파일이 없어 해당 없음이다. 알려진 취약점 목록은 확인하지 못했다.
- 사내에서 써 보고 효과를 확인했는가: 모름. 아직 써 보지 않았다.

## 출처

- [MarkItDown v0.1.10 릴리스](https://github.com/microsoft/markitdown/releases/tag/v0.1.10) (2026-12-12, 게시 2026-12-03)
- [MarkItDown 저장소 README](https://github.com/microsoft/markitdown) (2026-12-12)
