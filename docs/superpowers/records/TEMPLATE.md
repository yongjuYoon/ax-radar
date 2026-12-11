---
lane: feature
spec: docs/superpowers/specs/YYYY-MM-DD-주제-design.md
plan: docs/superpowers/plans/YYYY-MM-DD-주제.md
review: 누가(어떤 모델이나 사람이) 무엇을 리뷰했고 결과가 어땠는지 한 줄
tests: 돌린 명령과 결과 한 줄 (예: python -m pytest -q, 104 passed)
---

# 개발 기록: 주제

이 파일을 복사해 `YYYY-MM-DD-주제.md`로 저장하고 채운다. 결함 수정이면 `lane: fix`로 바꾸고 `spec`과 `plan` 줄을 지운다.
검사 스크립트(`tools/process_gate.py`)는 머리말만 본다. 본문은 다음 사람이 읽는다.

## 무엇을 왜 바꿨나

요구와 바꾼 범위를 서너 줄로 적는다.

## 결정

절차 중에 사람에게 묻지 않고 정한 것을 모두 적는다. 한 줄에 하나씩: 무엇을 정했나, 왜, 틀렸다면 드는 비용.

## 리뷰

Task별 리뷰와 브랜치 전체 리뷰에서 나온 것, 고친 것, 고치지 않고 남긴 것과 이유.

## 검증

돌린 명령과 결과. 확인하지 못한 것은 확인하지 못했다고 적는다.

## 남은 일

사람이 정해야 하는 것과 다음에 볼 것.
