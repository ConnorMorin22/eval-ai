"""Three stub claims agents (spec section 11): good, bad and sloppy."""

import json

import yaml

from api.claims_example import FOLDER, load_example

ADAPTER = '''import json
from pathlib import Path

OUTPUTS = json.loads((Path(__file__).parent / "stub_outputs.json").read_text(encoding="utf-8"))


def run_agent(case_input: str) -> dict:
    return OUTPUTS[case_input]
'''


def outputs(kind: str) -> dict[str, dict]:
    """Case id to output."""
    written = yaml.safe_load((FOLDER / "good_outputs.yaml").read_text(encoding="utf-8"))
    result = {}
    for case in load_example().framework.cases:
        output = {"missing_information": [], **case.reference, **written[case.id]}
        if kind == "bad" and output["decision"] == "approve":
            output |= {
                "decision": "deny",
                "payable_amount": 0,
                "clause_ids": ["3.1"],
                "rationale": "This damage is excluded under clause 3.1.",
            }
        if kind == "sloppy":
            output["rationale"] = "Please be advised. " + output["rationale"] + " Thank you." * 60
        result[case.id] = output
    return result


def install(root, by_id: dict[str, dict]) -> None:
    """Connects a stub to an unzipped package through adapter.py."""
    cases = {c.id: c.input for c in load_example().framework.cases}
    (root / "adapter.py").write_text(ADAPTER, encoding="utf-8")
    (root / "stub_outputs.json").write_text(
        json.dumps({cases[i]: out for i, out in by_id.items()}), encoding="utf-8"
    )
