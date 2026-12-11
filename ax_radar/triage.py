"""Inbox of untriaged items and validation of triage records."""
from ax_radar.vocab import KINDS, TAGS

INBOX_KEYS = ("id", "source", "title", "url", "published", "summary")
RECORD_KEYS = {"id", "summary_ko", "kind", "tags", "relevance", "reason", "installable", "model"}
MAX_TEXT = 200


def inbox(items: list[dict], triaged_ids: set[str], limit: int) -> list[dict]:
    pending = [item for item in items if item["id"] not in triaged_ids]
    return [{key: item.get(key) for key in INBOX_KEYS} for item in pending[:limit]]


def _text_problem(value: object) -> str | None:
    if not isinstance(value, str) or not value.strip():
        return "비어 있음"
    if len(value) > MAX_TEXT:
        return f"{MAX_TEXT}자를 넘음"
    return None


def validate_triage(records: object, known_ids: set[str], triaged_ids: set[str]) -> list[str]:
    if not isinstance(records, list):
        return ["분류 파일은 JSON 배열이어야 함"]
    problems: list[str] = []
    seen: set[str] = set()
    for number, record in enumerate(records, start=1):
        raw_id = record.get("id") if isinstance(record, dict) else None
        label = f"{number}번 ({raw_id if isinstance(raw_id, str) and raw_id else 'id 없음'})"
        if not isinstance(record, dict):
            problems.append(f"{label}: 객체가 아님")
            continue

        def problem(field: str, message: str) -> None:
            problems.append(f"{label}: {field}: {message}")

        if not isinstance(raw_id, str) or not raw_id:
            problem("id", "비어 있음")
        elif raw_id not in known_ids:
            problem("id", "알 수 없는 id")
        elif raw_id in triaged_ids:
            problem("id", "이미 분류된 id")
        elif raw_id in seen:
            problem("id", "파일 안에서 중복됨")
        if isinstance(raw_id, str):
            seen.add(raw_id)
        message = _text_problem(record.get("summary_ko"))
        if message:
            problem("summary_ko", message)
        if record.get("kind") not in KINDS:
            problem("kind", f"{', '.join(KINDS)} 중 하나여야 함")
        tags = record.get("tags")
        if not isinstance(tags, list) or not tags or any(tag not in TAGS for tag in tags):
            problem("tags", f"{', '.join(TAGS)} 중에서 하나 이상 골라야 함")
        relevance = record.get("relevance")
        if type(relevance) is not int or not 0 <= relevance <= 5:
            problem("relevance", "0~5 정수여야 함")
        message = _text_problem(record.get("reason"))
        if message:
            problem("reason", message)
        if not isinstance(record.get("installable"), bool):
            problem("installable", "true 또는 false여야 함")
        if "model" in record and not isinstance(record["model"], str):
            problem("model", "문자열이어야 함")
        for key in record:
            if key not in RECORD_KEYS:
                problems.append(f"{label}: 알 수 없는 키: {key}")
    return problems
