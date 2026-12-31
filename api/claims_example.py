"""The hand-written claims project. Slice 6 replaces it with generated content."""

import json
from dataclasses import dataclass
from functools import cache

import yaml

from api.config import ROOT
from api.content import basis_hash, find_problems
from evalkit.models import Framework, Label

FOLDER = ROOT / "fixtures" / "claims"


@dataclass(frozen=True)
class ClaimsExample:
    framework: Framework
    labels: list[Label]
    policy: dict[str, str]
    calibration: dict | None


def _yaml(name: str):
    return yaml.safe_load((FOLDER / name).read_text(encoding="utf-8"))


@cache
def load_example() -> ClaimsExample:
    raw = _yaml("framework.yaml")
    raw["cases"] = _yaml("cases.yaml")
    raw["agent"] |= {
        "prompt": (FOLDER / "agent_prompt.md").read_text(encoding="utf-8"),
        "basis_hash": "",
    }
    framework = Framework.model_validate(raw)
    framework.agent.basis_hash = basis_hash(framework)
    labels = [Label.model_validate(x) for x in _yaml("labels.yaml")]
    policy = {"guideline.md": (FOLDER / "guideline.md").read_text(encoding="utf-8")}
    if problems := find_problems(framework, [x.output for x in labels], "\n".join(policy.values())):
        raise ValueError("The claims example breaks the content rules:\n" + "\n".join(problems))
    saved = FOLDER / "calibration.json"
    calibration = json.loads(saved.read_text(encoding="utf-8")) if saved.exists() else None
    return ClaimsExample(framework, labels, policy, calibration)
