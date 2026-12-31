"""Reads an exported package from disk."""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml
from pydantic import TypeAdapter, ValidationError

from evalkit.errors import EvalError
from evalkit.models import Case, Criterion, Grader, JudgeSettings, Label, Risk, Scoring, Task


@dataclass
class Package:
    root: Path
    task: Task
    scoring: Scoring
    judge: JudgeSettings
    output_schema: dict[str, Any]
    risks: list[Risk]
    criteria: dict[str, Criterion]
    graders: list[Grader]
    cases: list[Case]
    labels: list[Label]
    policy: str

    def graders_for(self, case: Case) -> list[Grader]:
        return [g for g in self.graders if g.criterion_id in case.criterion_ids]

    def is_critical(self, case: Case) -> bool:
        return any(self.criteria[c].severity == "critical" for c in case.criterion_ids)

    def trials_for(self, case: Case) -> int:
        return self.scoring.critical_trials if self.is_critical(case) else self.scoring.default_trials


def read_policy(root: Path) -> str:
    files = sorted((root / "agent" / "context").glob("*"))
    return "\n\n".join(f.read_text(encoding="utf-8").strip() for f in files if f.is_file())


def _jsonl(path: Path) -> list[dict]:
    lines = path.read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def load_package(root: Path) -> Package:
    try:
        config = yaml.safe_load((root / "eval.yaml").read_text(encoding="utf-8"))
        rules = yaml.safe_load((root / "criteria.yaml").read_text(encoding="utf-8"))
        graders = yaml.safe_load((root / "graders.yaml").read_text(encoding="utf-8"))
        package = Package(
            root=root,
            task=Task.model_validate(config["task"]),
            scoring=Scoring.model_validate(config["scoring"]),
            judge=JudgeSettings.model_validate(config["judge"]),
            output_schema=json.loads((root / "output_schema.json").read_text(encoding="utf-8")),
            risks=[Risk.model_validate(r) for r in rules["risks"]],
            criteria={c["id"]: Criterion.model_validate(c) for c in rules["criteria"]},
            graders=TypeAdapter(list[Grader]).validate_python(graders["graders"]),
            cases=[Case.model_validate(c) for c in _jsonl(root / "cases.jsonl")],
            labels=[Label.model_validate(x) for x in _jsonl(root / "labels.jsonl")],
            policy=read_policy(root),
        )
    except FileNotFoundError as error:
        raise EvalError(f"Missing package file: {error.filename}") from error
    except (KeyError, TypeError, ValueError, yaml.YAMLError, ValidationError) as error:
        raise EvalError(f"The package files are not valid: {error}") from error

    case_ids = [c.id for c in package.cases]
    if len(case_ids) != len(set(case_ids)):
        raise EvalError("cases.jsonl contains a repeated case id.")
    used = {c for case in package.cases for c in case.criterion_ids}
    used |= {g.criterion_id for g in package.graders}
    if unknown := sorted(used - package.criteria.keys()):
        raise EvalError(f"Unknown criterion ids: {', '.join(unknown)}")
    if unknown := sorted({label.case_id for label in package.labels} - set(case_ids)):
        raise EvalError(f"labels.jsonl refers to unknown cases: {', '.join(unknown)}")
    return package
