"""Runs a target over cases and grades every output."""

from concurrent.futures import ThreadPoolExecutor
from typing import Callable

import anthropic

from evalkit.checks import CheckResult, JudgeCall, run_check
from evalkit.errors import EvalError
from evalkit.models import Case, Label
from evalkit.package import Package
from evalkit.scoring import CaseResult, Trial
from evalkit.targets import Target

WORKERS = 6

# These mean the setup is wrong, not that the agent did badly on a case.
SETUP_ERRORS = (
    anthropic.AuthenticationError,
    anthropic.PermissionDeniedError,
    anthropic.NotFoundError,
)


def grade(package: Package, case: Case, output: dict, judge: JudgeCall) -> list[CheckResult]:
    return [
        run_check(g, case, output, package.output_schema, judge) for g in package.graders_for(case)
    ]


def run_trial(package: Package, case: Case, target: Target, judge: JudgeCall) -> Trial:
    error = output = None
    try:
        output = target(case.input)
        if not isinstance(output, dict):
            error = f"the agent returned {type(output).__name__}, not a dict"
    except NotImplementedError as e:
        raise EvalError(
            "The adapter is not implemented. Open adapter.py and make run_agent() call your agent."
        ) from e
    except SETUP_ERRORS as e:
        raise EvalError(f"The model provider rejected the request: {e}") from e
    except Exception as e:
        error = f"{type(e).__name__}: {e}"
    if error:
        checks = [
            CheckResult(g.id, g.criterion_id, "fail", error) for g in package.graders_for(case)
        ]
        return Trial(None, error, checks)
    return Trial(output, None, grade(package, case, output, judge))


def run_cases(
    package: Package,
    cases: list[Case],
    target: Target,
    judge: JudgeCall,
    progress: Callable[[str], None] = lambda _: None,
) -> list[CaseResult]:
    with ThreadPoolExecutor(WORKERS) as pool:
        futures = {
            case.id: [
                pool.submit(run_trial, package, case, target, judge)
                for _ in range(package.trials_for(case))
            ]
            for case in cases
        }
        results = []
        try:
            for case in cases:
                results.append(CaseResult(case, [f.result() for f in futures[case.id]]))
                failed = sum(c.status == "fail" for c in results[-1].checks())
                progress(f"  {case.id}: {'ok' if not failed else f'{failed} check(s) failed'}")
        except BaseException:
            pool.shutdown(wait=False, cancel_futures=True)
            raise
    return results


def calibrate(package: Package, judge: JudgeCall) -> dict:
    """Grades the expert's labelled samples and compares verdicts."""
    cases = {c.id: c for c in package.cases}

    def one(label: Label) -> dict:
        checks = grade(package, cases[label.case_id], label.output, judge)
        failed = [
            c
            for c in checks
            if c.status == "fail" and package.criteria[c.criterion_id].severity != "minor"
        ]
        return {
            "sample_id": label.id,
            "case_id": label.case_id,
            "split": label.split,
            "expert": label.verdict,
            "system": "fail" if failed else "pass",
            "expert_reason": label.reason,
            "failed_checks": [
                {"grader_id": c.grader_id, "criterion_id": c.criterion_id, "detail": c.detail}
                for c in failed
            ],
        }

    with ThreadPoolExecutor(WORKERS) as pool:
        samples = list(pool.map(one, sorted(package.labels, key=lambda x: x.display_order)))
    counts = {}
    for split in ("learn", "holdout"):
        rows = [s for s in samples if s["split"] == split]
        counts[split] = {
            "agree": sum(s["expert"] == s["system"] for s in rows),
            "total": len(rows),
        }
    return {
        "status": "complete",
        "judge_model": package.judge.model,
        "counts": counts,
        "false_passes": [
            s["sample_id"] for s in samples if (s["expert"], s["system"]) == ("fail", "pass")
        ],
        "false_fails": [
            s["sample_id"] for s in samples if (s["expert"], s["system"]) == ("pass", "fail")
        ],
        "samples": samples,
    }
