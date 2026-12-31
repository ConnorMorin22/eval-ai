"""The fixed list of grader types (spec section 6.3)."""

import re
from dataclasses import dataclass
from typing import Any, Callable, Literal

from evalkit.models import Case, Grader, JudgeConfig

Status = Literal["pass", "fail", "skip"]
JudgeCall = Callable[[JudgeConfig, str, dict], tuple[bool, str]]


@dataclass
class CheckResult:
    grader_id: str
    criterion_id: str
    status: Status
    detail: str = ""


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _type_ok(value: Any, spec: dict) -> bool:
    if "enum" in spec:
        return value in spec["enum"]
    match spec.get("type"):
        case "string":
            return isinstance(value, str)
        case "number":
            return _is_number(value)
        case "integer":
            return isinstance(value, int) and not isinstance(value, bool)
        case "boolean":
            return isinstance(value, bool)
        case "array":
            return isinstance(value, list) and all(isinstance(v, str) for v in value)
    return False


def schema_errors(output: Any, schema: dict) -> list[str]:
    """Checks the flat schemas the spec allows. Not a general JSON Schema validator."""
    if not isinstance(output, dict):
        return ["output is not an object"]
    fields = schema["properties"]
    errors = [f"missing field: {f}" for f in schema.get("required", []) if f not in output]
    errors += [f"unexpected field: {f}" for f in output if f not in fields]
    errors += [
        f"wrong type or value: {f}"
        for f, spec in fields.items()
        if f in output and not _type_ok(output[f], spec)
    ]
    return errors


def run_check(
    grader: Grader, case: Case, output: dict, schema: dict, judge: JudgeCall
) -> CheckResult:
    def result(ok: bool, detail: str = "") -> CheckResult:
        return CheckResult(grader.id, grader.criterion_id, "pass" if ok else "fail", detail)

    config = grader.config
    if grader.type == "schema_valid":
        errors = schema_errors(output, schema)
        return result(not errors, "; ".join(errors))
    if grader.type == "llm_judge":
        return result(*judge(config, case.input, output))

    field = config.field
    if grader.type in ("field_equals_reference", "number_within"):
        if case.reference is None or field not in case.reference:
            return CheckResult(grader.id, grader.criterion_id, "skip", f"no reference for {field}")
    if field not in output:
        return result(False, f"{field} is missing")
    value = output[field]

    if grader.type == "field_equals_reference":
        expected = case.reference[field]
        return result(value == expected, f"{field}: expected {expected!r}, got {value!r}")
    if grader.type == "number_within":
        expected = case.reference[field]
        ok = _is_number(value) and abs(value - expected) <= config.tolerance
        return result(ok, f"{field}: expected {expected!r}, got {value!r}")
    if grader.type == "field_in_set":
        items = value if isinstance(value, list) else [value]
        extra = [v for v in items if v not in config.allowed]
        return result(not extra, f"{field}: not allowed: {extra}" if extra else "")

    if not isinstance(value, str):
        return result(False, f"{field} is not text")
    if grader.type == "text_matches":
        found = re.search(config.pattern, value) is not None
        return result(found == config.should_match, f"{field}: pattern {'found' if found else 'not found'}")
    words = len(value.split())
    return result(
        config.min <= words <= config.max, f"{field}: {words} words, allowed {config.min}-{config.max}"
    )
