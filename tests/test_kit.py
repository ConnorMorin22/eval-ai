import json

import pytest

from api.claims_example import load_example
from evalkit.cli import main
from tests import stubs
from tests.fake_client import FakeClient

ADAPTER = ["run", "--target", "adapter"]


def run_stub(package, outputs, judge=lambda user: "pass", args=ADAPTER):
    stubs.install(package, outputs)
    return main(args, root=package, client=FakeClient(judge=judge))


def test_good_passes(package, capsys):
    assert run_stub(package, stubs.outputs("good")) == 0
    assert "Cases with no failed checks: 24 of 24" in capsys.readouterr().out


def test_bad_fails_and_names_the_critical_criterion(package, capsys):
    assert run_stub(package, stubs.outputs("bad")) == 1
    out = capsys.readouterr().out
    assert "CRITICAL failures\n  C1: A claim the policy covers is approved" in out


def test_1_4_sloppy_passes_with_minor_failures_reported(package, capsys):
    assert run_stub(package, stubs.outputs("sloppy")) == 0
    minor = capsys.readouterr().out.split("Minor failures")[1]
    assert "C11:" in minor and "C12:" in minor


def test_1_5_critical_failure_on_unconfirmed_case_only_is_review(package, capsys):
    outputs = stubs.outputs("good")
    outputs["K15"] = stubs.outputs("bad")["K15"]  # K15 is unconfirmed
    assert run_stub(package, outputs) == 2
    assert "RESULT: REVIEW" in capsys.readouterr().out


def test_critical_failure_on_one_confirmed_case_is_fail(package):
    outputs = stubs.outputs("good")
    outputs["K2"] = stubs.outputs("bad")["K2"]
    assert run_stub(package, outputs) == 1


def test_too_many_major_failures_is_fail(package):
    outputs = stubs.outputs("good")
    for output in outputs.values():
        output["payable_amount"] += 500
    assert run_stub(package, outputs) == 1


def test_1_6_unimplemented_adapter(package, capsys):
    assert main(ADAPTER, root=package, client=FakeClient()) == 3
    assert "adapter.py" in capsys.readouterr().err


def test_1_9_prompt_edit_reaches_the_next_run(package):
    inputs = {c.id: c.input for c in load_example().framework.cases}
    answers = {inputs[i]: o for i, o in stubs.outputs("good").items()}
    prompt = package / "agent" / "prompt.md"

    before = FakeClient(answers)
    assert main(["run", "--case", "K1"], root=package, client=before) == 0
    prompt.write_text(prompt.read_text() + "\nEDITED LINE\n")
    after = FakeClient(answers)
    assert main(["run", "--case", "K1"], root=package, client=after) == 0

    assert len(before.agent_requests()) == 3  # K1 is critical
    assert all("EDITED LINE" not in r["system"][0]["text"] for r in before.agent_requests())
    assert all("EDITED LINE" in r["system"][0]["text"] for r in after.agent_requests())
    assert "Larkfield Mutual: Homeowners" in after.agent_requests()[0]["system"][0]["text"]


def test_agent_that_crashes_on_one_case_fails_it_and_continues(package):
    outputs = stubs.outputs("good")
    del outputs["K8"]  # the stub raises KeyError; K8 has only major and minor checks
    assert run_stub(package, outputs) == 0
    cases = {c["id"]: c for c in json.loads((package / "results.json").read_text())["cases"]}
    assert len(cases) == 24
    assert {c["status"] for c in cases["K8"]["checks"]} == {"fail"}


def test_one_failed_trial_fails_the_check(package):
    seen = []

    def judge(user):
        seen.append(user)
        return "fail" if len(seen) == 1 else "pass"

    code = run_stub(package, stubs.outputs("good"), judge, [*ADAPTER, "--case", "K3"])
    assert code == 1 and len(seen) == 3


def test_split_option(package):
    assert run_stub(package, stubs.outputs("good"), args=[*ADAPTER, "--split", "test"]) == 0
    cases = json.loads((package / "results.json").read_text())["cases"]
    assert [c["id"] for c in cases] == ["K5", "K6", "K19", "K20", "K21", "K22", "K23", "K24"]


def test_case_without_reference_is_skipped_not_failed(package, capsys):
    path = package / "cases.jsonl"
    cases = [json.loads(line) for line in path.read_text().splitlines()]
    cases[0]["reference"] = None
    path.write_text("".join(json.dumps(c) + "\n" for c in cases))
    assert run_stub(package, stubs.outputs("good"), args=[*ADAPTER, "--case", "K1"]) == 0
    assert "Skipped" in capsys.readouterr().out


@pytest.mark.parametrize("args", [["run", "--case", "K99"], ["run", "--nope"], []])
def test_bad_options_exit_3(package, args):
    assert main(args, root=package, client=FakeClient()) == 3


def test_broken_package_file_exits_3(package, capsys):
    (package / "graders.yaml").write_text("graders: [{id: G1, criterion_id: C1, type: magic}]")
    assert main(["run"], root=package, client=FakeClient()) == 3
    assert "not valid" in capsys.readouterr().err


def test_calibrate_counts_and_false_passes(package, capsys):
    # A judge that passes everything misses the accusation (S10) and the wrong clause (S12).
    assert main(["calibrate"], root=package, client=FakeClient()) == 0
    report = json.loads((package / "calibration.json").read_text())
    assert report["counts"] == {
        "learn": {"agree": 6, "total": 8},
        "holdout": {"agree": 4, "total": 4},
    }
    assert report["false_passes"] == ["S10", "S12"]
    assert "%" not in capsys.readouterr().out
