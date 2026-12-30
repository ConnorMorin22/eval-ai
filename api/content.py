"""Rules every approved framework must meet (spec section 6.2)."""

import hashlib
import json
import re

from evalkit.models import Framework

FIELD_TYPES = {"string", "number", "integer", "boolean", "array"}
OVERLAP_WORDS = 12


def basis_hash(framework: Framework) -> str:
    """Fingerprint of everything the agent prompt was written from."""
    data = framework.model_dump(
        mode="json", include={"task", "output_schema", "criteria", "risks"}
    )
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def _runs(text: str) -> set[tuple[str, ...]]:
    words = re.findall(r"[a-z0-9$]+", text.lower())
    return {tuple(words[i : i + OVERLAP_WORDS]) for i in range(len(words) - OVERLAP_WORDS + 1)}


def prompt_overlap(prompt: str, private_texts: list[str], policy: str) -> list[str]:
    """Word runs the prompt shares with cases or samples, other than policy wording."""
    allowed = _runs(prompt) - _runs(policy)
    return sorted({" ".join(run) for text in private_texts for run in allowed & _runs(text)})


def _schema_problems(schema: dict) -> list[str]:
    fields = schema.get("properties", {})
    problems = []
    if schema.get("type") != "object" or schema.get("additionalProperties") is not False:
        problems.append("The output schema must be an object that allows no extra fields.")
    if not 1 <= len(fields) <= 12:
        problems.append("The output schema must have 1 to 12 fields.")
    for name, spec in fields.items():
        if spec.get("type") not in FIELD_TYPES:
            problems.append(f"Output field {name} has an unsupported type.")
        if spec.get("type") == "array" and spec.get("items") != {"type": "string"}:
            problems.append(f"Output field {name} must be a list of text.")
        if spec.keys() - {"type", "enum", "items"}:
            problems.append(f"Output field {name} may only state its type and allowed values.")
    return problems


def find_problems(framework: Framework, sample_outputs: list[dict], policy: str) -> list[str]:
    problems = _schema_problems(framework.output_schema)
    for kind in ("risks", "criteria", "cases", "graders"):
        ids = [item.id for item in getattr(framework, kind)]
        if len(ids) != len(set(ids)):
            problems.append(f"Two {kind} share an id.")

    criteria = {c.id: c for c in framework.criteria}
    risk_ids = {r.id for r in framework.risks}
    fields = framework.output_schema.get("properties", {}).keys()

    for risk in framework.risks:
        if risk.critical and not any(
            c.severity == "critical" and risk.id in c.risk_ids for c in framework.criteria
        ):
            problems.append(f"Critical risk {risk.id} has no critical criterion.")
    for c in framework.criteria:
        if unknown := set(c.risk_ids) - risk_ids:
            problems.append(f"{c.id} refers to unknown risks: {sorted(unknown)}.")
        if not c.sources:
            problems.append(f"{c.id} has no source.")
        if not any(g.criterion_id == c.id for g in framework.graders):
            problems.append(f"{c.id} has no grader.")
        if c.severity == "critical":
            splits = [case.split for case in framework.cases if c.id in case.criterion_ids]
            if splits.count("dev") < 2 or splits.count("test") < 1:
                problems.append(f"Critical criterion {c.id} needs 2 dev cases and 1 test case.")
    for case in framework.cases:
        if unknown := set(case.criterion_ids) - criteria.keys():
            problems.append(f"{case.id} refers to unknown criteria: {sorted(unknown)}.")
        if unknown := (case.reference or {}).keys() - fields:
            problems.append(f"{case.id} has unknown reference fields: {sorted(unknown)}.")
    for g in framework.graders:
        if g.criterion_id not in criteria:
            problems.append(f"{g.id} refers to an unknown criterion.")
        if getattr(g.config, "field", None) not in {None, *fields}:
            problems.append(f"{g.id} checks an unknown field.")

    if not framework.agent.prompt.strip():
        problems.append("The agent prompt is empty.")
    private = [case.input for case in framework.cases]
    private += [str(v) for out in sample_outputs for v in out.values() if isinstance(v, str)]
    for run in prompt_overlap(framework.agent.prompt, private, policy):
        problems.append(f"The agent prompt copies case or sample text: {run!r}.")
    return problems
