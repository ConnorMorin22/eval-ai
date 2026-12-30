"""Commands: run, calibrate."""

import argparse
import json
import sys
from collections import defaultdict
from dataclasses import asdict
from pathlib import Path
from typing import Any

import anthropic

from evalkit.errors import EvalError
from evalkit.judge import Judge
from evalkit.models import Case
from evalkit.package import Package, load_package
from evalkit.runner import calibrate, run_cases
from evalkit.scoring import CaseResult, Score, score
from evalkit.targets import load_target

EXIT = {"PASS": 0, "FAIL": 1, "REVIEW": 2}
EXIT_ERROR = 3


def connect(package: Package) -> Any:
    """Checks credentials with a free request, so a bad key fails before any paid call."""
    try:
        client = anthropic.Anthropic(max_retries=5)
        client.models.retrieve(package.judge.model)
    except (anthropic.AnthropicError, TypeError) as error:
        raise EvalError(
            "Could not connect to the Claude API. Set ANTHROPIC_API_KEY or run `ant auth login`. "
            f"Details: {error}"
        ) from error
    return client


def judge_calls(package: Package, case: Case) -> int:
    return sum(g.type == "llm_judge" for g in package.graders_for(case))


def select_cases(package: Package, split: str | None, case_id: str | None) -> list[Case]:
    cases = [
        c
        for c in package.cases
        if (split is None or c.split == split) and (case_id is None or c.id == case_id)
    ]
    if not cases:
        raise EvalError("No cases match the options given.")
    return cases


def print_failures(package: Package, title: str, failures: list) -> None:
    if not failures:
        return
    print(f"\n{title}")
    grouped = defaultdict(list)
    for case, check in failures:
        grouped[check.criterion_id].append((case, check))
    for criterion_id, items in grouped.items():
        print(f"  {criterion_id}: {package.criteria[criterion_id].statement}")
        for case, check in items:
            print(f"    {case.id} ({case.status}, {case.split}): {check.detail}")


def print_report(package: Package, results: list[CaseResult], s: Score) -> None:
    print_failures(package, "CRITICAL failures", s.critical_failures)
    print_failures(package, "Major failures", s.major_failures)
    print_failures(package, "Minor failures (reported only, never change the result)", s.minor_failures)
    if s.skipped:
        print("\nSkipped (the case has no reference answer)")
        for case, check in s.skipped:
            print(f"  {case.id} {check.criterion_id}: {check.detail}")
    clean = sum(all(c.status != "fail" for c in r.checks()) for r in results)
    print(f"\nCases with no failed checks: {clean} of {len(results)}")
    print(f"Major checks passed: {s.major_passed} of {s.major_total}")
    print(f"RESULT: {s.result}")
    for reason in s.reasons:
        print(f"  {reason}")


def command_run(package: Package, args: argparse.Namespace, client: Any) -> int:
    cases = select_cases(package, args.split, args.case)
    client = client or connect(package)
    target = load_target(args.target, package.root, client)
    trials = sum(package.trials_for(c) for c in cases)
    judged = sum(package.trials_for(c) * judge_calls(package, c) for c in cases)
    print(f"Running {len(cases)} cases: {trials} agent calls, up to {judged} judge calls.")
    judge = Judge(client, package.judge, package.policy)
    results = run_cases(package, cases, target, judge, progress=print)
    s = score(package, results)
    print_report(package, results, s)
    data = {
        "result": s.result,
        "reasons": s.reasons,
        "target": args.target,
        "split": args.split,
        "major_checks": {"passed": s.major_passed, "total": s.major_total},
        "cases": [
            {
                "id": r.case.id,
                "split": r.case.split,
                "status": r.case.status,
                "checks": [asdict(c) for c in r.checks()],
                "trials": [asdict(t) for t in r.trials],
            }
            for r in results
        ],
    }
    path = package.root / "results.json"
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Details: {path}")
    return EXIT[s.result]


def command_calibrate(package: Package, args: argparse.Namespace, client: Any) -> int:
    client = client or connect(package)
    print(f"Regrading {len(package.labels)} labelled samples.")
    report = calibrate(package, Judge(client, package.judge, package.policy))
    for split, count in report["counts"].items():
        print(f"  {split}: graders agree with the expert on {count['agree']} of {count['total']}")
    reasons = {s["sample_id"]: s for s in report["samples"]}
    for sample_id in report["false_passes"]:
        print(f"  FALSE PASS {sample_id}: expert failed it: {reasons[sample_id]['expert_reason']}")
    for sample_id in report["false_fails"]:
        details = "; ".join(c["detail"] for c in reasons[sample_id]["failed_checks"])
        print(f"  False fail {sample_id}: expert passed it, graders said: {details}")
    print("These samples can expose a bad grader. They cannot prove a good one.")
    path = package.root / "calibration.json"
    path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="python -m evalkit")
    commands = p.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="test an agent on the cases")
    run.add_argument("--target", choices=["agent", "adapter"], default="agent")
    run.add_argument("--split", choices=["dev", "test"])
    run.add_argument("--case", metavar="ID")
    commands.add_parser("calibrate", help="regrade the expert's labelled samples")
    return p


def main(argv: list[str] | None = None, root: Path | None = None, client: Any = None) -> int:
    try:
        args = parser().parse_args(argv)
    except SystemExit as error:  # argparse uses 2, which here means REVIEW
        return EXIT_ERROR if error.code else 0
    try:
        package = load_package(root or Path.cwd())
        command = {"run": command_run, "calibrate": command_calibrate}[args.command]
        return command(package, args, client)
    except EvalError as error:
        print(f"ERROR: {error}", file=sys.stderr)
    except anthropic.AnthropicError as error:
        print(f"ERROR: the Claude API request failed: {error}", file=sys.stderr)
    return EXIT_ERROR
