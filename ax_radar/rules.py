"""Promote rules: load and check a rules file, evaluate it against evidence and a card. Pure; no network, no processes."""

import re
from datetime import date, datetime
from pathlib import Path

import yaml

from ax_radar.rubric import CRITERIA_IDS

OPS = ("exists", "eq", "ne", "gt", "lt", "within_days", "older_than_days", "in", "matches")
SETTABLE = ("예", "아니오")
_MISSING = object()


class RulesError(ValueError):
    """The rules file is not valid."""


def _check_rule(rule: object, index: int, seen: set) -> None:
    where = f"{index}번째 규칙"
    if not isinstance(rule, dict):
        raise RulesError(f"{where}은 맵이어야 합니다")
    rid = rule.get("id")
    if not isinstance(rid, str) or not rid.strip():
        raise RulesError(f"{where}에 id가 없습니다")
    where = f"규칙 {rid}"
    if rid in seen:
        raise RulesError(f"{where}: id가 중복됩니다")
    seen.add(rid)
    question = rule.get("question")
    if question == "proof":
        raise RulesError(f"{where}: proof는 규칙으로 정할 수 없습니다")
    if question not in CRITERIA_IDS:
        raise RulesError(f"{where}: 모르는 질문입니다: {question}")
    if rule.get("answer") not in SETTABLE:
        raise RulesError(f"{where}: answer는 예 또는 아니오여야 합니다: {rule.get('answer')}")
    if not isinstance(rule.get("reason"), str) or not rule["reason"].strip():
        raise RulesError(f"{where}: reason이 없습니다")
    if "missing" in rule and not isinstance(rule["missing"], str):
        raise RulesError(f"{where}: missing은 글이어야 합니다")
    when = rule.get("when")
    if not isinstance(when, list) or not when:
        raise RulesError(f"{where}: when이 없거나 비어 있습니다")
    for cond in when:
        if not isinstance(cond, dict) or not isinstance(cond.get("field"), str) or not cond["field"]:
            raise RulesError(f"{where}: 조건에 field가 없습니다")
        op = cond.get("op")
        if op not in OPS:
            raise RulesError(f"{where}: 모르는 연산입니다: {op}")
        if op != "exists" and "value" not in cond:
            raise RulesError(f"{where}: {cond['field']} 조건에 value가 없습니다")
        value = cond.get("value")
        if op == "exists" and "value" in cond and not isinstance(value, bool):
            raise RulesError(f"{where}: exists의 value는 true 또는 false여야 합니다")
        if op in ("within_days", "older_than_days") and (isinstance(value, bool) or not isinstance(value, int)):
            raise RulesError(f"{where}: {op}의 value는 정수여야 합니다")
        if op == "in" and not isinstance(value, list):
            raise RulesError(f"{where}: in의 value는 목록이어야 합니다")
        if op == "matches":
            try:
                re.compile(str(value))
            except re.error as err:
                raise RulesError(f"{where}: 정규식이 잘못됐습니다: {err}") from None


def load_rules(path: Path) -> dict:
    """Read and check a rules file; raises RulesError (Korean message) on any problem."""
    try:
        data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    except OSError as err:
        raise RulesError(f"규칙 파일을 읽지 못했습니다: {err}") from None
    except (ValueError, yaml.YAMLError) as err:
        raise RulesError(f"규칙 파일이 UTF-8 YAML이 아닙니다: {err}") from None
    if not isinstance(data, dict):
        raise RulesError("규칙 파일은 맵이어야 합니다")
    version = data.get("version")
    if isinstance(version, bool) or not isinstance(version, (int, float, str)) or not str(version).strip():
        raise RulesError("version은 숫자나 글(예: 1.1)이어야 합니다")
    rules = data.get("rules")
    if not isinstance(rules, list):
        raise RulesError("rules는 목록이어야 합니다")
    seen: set = set()
    for index, rule in enumerate(rules, 1):
        _check_rule(rule, index, seen)
    return {"version": version, "rules": rules}


def _lookup(context: dict, field: str):
    node = context
    for part in field.split("."):
        if not isinstance(node, dict) or part not in node or node[part] is None:
            return _MISSING
        node = node[part]
    return node


def _as_date(value) -> date | None:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value.strip()).date()
        except ValueError:
            return None
    return None


def _number(value):
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def _test(op: str, actual, expected, today: date) -> bool:
    if op == "eq":
        return actual == expected
    if op == "ne":
        return actual != expected
    if op in ("gt", "lt"):
        a, b = _number(actual), _number(expected)
        return a is not None and b is not None and (a > b if op == "gt" else a < b)
    if op in ("within_days", "older_than_days"):
        when = _as_date(actual)
        if when is None:
            return False
        age = (today - when).days
        return -1 <= age <= expected if op == "within_days" else age > expected
    if op == "in":
        return actual in expected
    if op == "matches":
        return re.search(str(expected), str(actual)) is not None
    return False


def _hint(rule: dict, fields: list) -> str:
    return rule.get("missing") or "부족한 근거: " + ", ".join(fields)


def pick(operator: object, repo: object, name: str, allowed: tuple[str, ...]):
    """The operator's value when it is one of `allowed`, else the automatic one (`repo`), else None."""
    for source in (operator, repo):
        value = source.get(name) if isinstance(source, dict) else None
        if value in allowed:
            return value
    return None


def rule_context(evidence: dict, card: dict) -> dict:
    """What the rules see: the evidence, the card, and `check` (computed fields).

    `check.archived` and `check.advisories` are the operator's value when there is one, else the one read
    automatically (`repo.archived`, `repo.advisories`); absent when neither exists.
    """
    evidence = evidence or {}
    operator, repo = evidence.get("operator"), evidence.get("repo")
    check = {}
    for name, allowed in (("archived", ("예", "아니오")), ("advisories", ("없음", "있음"))):
        value = pick(operator, repo, name, allowed)
        if value is not None:
            check[name] = value
    return {**evidence, "card": card, "check": check}


def evaluate(rules: dict, evidence: dict, card: dict, today: date | None = None) -> dict:
    """Run the rules. Only questions whose card answer is `모름` (never `proof`) are considered."""
    today = today or date.today()
    context = rule_context(evidence, card)
    criteria = card.get("criteria") or {}
    open_questions = {q for q in CRITERIA_IDS if q != "proof" and criteria.get(q, "모름") == "모름"}
    answers: dict = {}
    checked: list = []
    missing: dict = {}
    for rule in rules["rules"]:
        question = rule["question"]
        if question not in open_questions:
            continue
        failed, absent = [], []
        for cond in rule["when"]:
            actual = _lookup(context, cond["field"])
            if cond["op"] == "exists":
                want = bool(cond.get("value", True))
                ok = (actual is not _MISSING) == want
                if not ok and want:
                    absent.append(cond["field"])
            elif actual is _MISSING:
                ok = False
                absent.append(cond["field"])
            else:
                ok = _test(cond["op"], actual, cond["value"], today)
            if not ok:
                failed.append(cond["field"])
        matched = not failed
        checked.append({"id": rule["id"], "question": question, "matched": matched, "failed": failed})
        if matched and question not in answers:
            answers[question] = (rule["answer"], rule["id"], rule["reason"])
        elif absent:
            hints = missing.setdefault(question, [])
            hint = _hint(rule, absent)
            if hint not in hints:
                hints.append(hint)
    for question in answers:
        missing.pop(question, None)
    return {"answers": answers, "checked": checked, "missing": missing}


def read_evidence(path: Path) -> dict:
    """The evidence file as a dict (empty when absent)."""
    path = Path(path)
    if not path.exists():
        return {}
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, yaml.YAMLError) as err:
        raise RulesError(f"근거 파일을 읽지 못했습니다({path.name}): {err}") from None
    return data if isinstance(data, dict) else {}


SKILL_KINDS = ("marketplace", "plugin", "skills")


def skill_repo(evidence: object) -> tuple[str, int | None] | None:
    """(kind, number of SKILL.md folders) when the evidence says the repository can be used as skills, else None.

    Anything that is not the expected shape gives None, so screens never break on a hand-edited file.
    """
    repo = evidence.get("repo") if isinstance(evidence, dict) else None
    kind = repo.get("kind") if isinstance(repo, dict) else None
    if not isinstance(kind, str) or kind not in SKILL_KINDS:
        return None
    count = repo.get("skills")
    return kind, count if isinstance(count, int) and not isinstance(count, bool) and count >= 0 else None


AUTO_SECTIONS = ("repo", "scan", "deps", "net")


class _NoAliasDumper(yaml.SafeDumper):
    """Writes a value shared by two sections (the same date) twice instead of as a YAML anchor."""

    def ignore_aliases(self, data) -> bool:
        return True


def _dump(path: Path, data: dict) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.dump(data, Dumper=_NoAliasDumper, allow_unicode=True, sort_keys=False), encoding="utf-8")


def write_evidence(path: Path, auto: dict) -> None:
    """Replace the `repo`, `scan`, `deps` and `net` mappings that `auto` supplies (no stale keys).

    `operator` is never touched.
    """
    data = read_evidence(path)
    for key in AUTO_SECTIONS:
        if isinstance(auto.get(key), dict):
            data[key] = dict(auto[key])
    _dump(path, data)


def write_operator_evidence(path: Path, values: dict) -> None:
    """Merge values the operator entered into `operator`; the automatic parts are kept."""
    data = read_evidence(path)
    data["operator"] = {**(data.get("operator") or {}), **values}
    _dump(path, data)
