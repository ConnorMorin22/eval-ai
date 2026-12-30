import re

import pytest
import yaml

from api.claims_example import FOLDER, load_example
from api.content import basis_hash, find_problems
from evalkit.checks import run_check, schema_errors
from evalkit.models import Case, Framework, WordCount

SCHEMA = load_example().framework.output_schema


def problems(change) -> str:
    data = load_example().framework.model_dump(mode="json")
    change(data)
    return " ".join(find_problems(Framework.model_validate(data), [], ""))


def test_example_meets_the_rules_and_shape():
    e = load_example()  # raises if a content rule is broken
    splits = {c.id: c.split for c in e.framework.cases}
    assert list(splits.values()).count("dev") == 16 and list(splits.values()).count("test") == 8
    assert sum(x.planted_flaw is None for x in e.labels) == 5
    for label in e.labels:
        assert splits[label.case_id] == ("dev" if label.split == "learn" else "test")
        assert not schema_errors(label.output, SCHEMA)
        assert (label.verdict == "fail") == bool(label.reason)
    order = sorted(e.labels, key=lambda x: x.display_order)
    assert all(a.case_id != b.case_id for a, b in zip(order, order[1:]))
    assert e.framework.agent.basis_hash == basis_hash(e.framework)


def test_every_source_quote_exists():
    def flat(s):
        return re.sub(r"\s+", " ", s)

    turns = yaml.safe_load((FOLDER / "interview.yaml").read_text())["turns"]
    texts = {t["id"]: flat(t["answer"]) for t in turns}
    texts["guideline"] = flat(load_example().policy["guideline.md"])
    for criterion in load_example().framework.criteria:
        for source in criterion.sources:
            assert flat(source.quote) in texts[source.id], (criterion.id, source.quote)


@pytest.mark.parametrize(
    "change, message",
    [
        (lambda d: d["criteria"][0].update(severity="major"), "Critical risk R1"),
        (lambda d: d["criteria"][3].update(sources=[]), "C4 has no source"),
        (lambda d: d["graders"].pop(), "C12 has no grader"),
        (lambda d: d["cases"][0]["criterion_ids"].append("C99"), "unknown criteria"),
        (lambda d: d["agent"].update(prompt=" "), "prompt is empty"),
        (lambda d: d["agent"].update(prompt=d["cases"][3]["input"]), "copies case"),
        (lambda d: d["output_schema"]["properties"]["urgency"].update(description="x"), "urgency"),
    ],
)
def test_broken_content_is_reported(change, message):
    assert message in problems(change)


def test_schema_check_catches_wrong_values():
    good = load_example().labels[0].output
    assert schema_errors({**good, "payable_amount": True}, SCHEMA)
    assert schema_errors({**good, "decision": "maybe"}, SCHEMA)
    assert schema_errors({**good, "extra": 1}, SCHEMA)
    assert schema_errors({k: v for k, v in good.items() if k != "urgency"}, SCHEMA)


def test_word_count_limits():
    grader = WordCount(id="G", criterion_id="C", type="word_count", config={"field": "t", "max": 2})
    case = Case(id="K", input="", criterion_ids=["C"], split="dev")
    assert run_check(grader, case, {"t": "one two"}, {}, None).status == "pass"
    assert run_check(grader, case, {"t": "one two three"}, {}, None).status == "fail"
    assert run_check(grader, case, {}, {}, None).status == "fail"
