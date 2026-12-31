"""Turns check results into PASS, FAIL or REVIEW (spec section 6.4)."""

from dataclasses import dataclass, field

from evalkit.checks import CheckResult
from evalkit.models import Case
from evalkit.package import Package


@dataclass
class Trial:
    output: dict | None
    error: str | None
    checks: list[CheckResult]


@dataclass
class CaseResult:
    case: Case
    trials: list[Trial]

    def checks(self) -> list[CheckResult]:
        """One result per grader. A single failed trial fails the check."""
        merged: dict[str, CheckResult] = {}
        for trial in self.trials:
            for check in trial.checks:
                if check.grader_id not in merged or check.status == "fail":
                    merged[check.grader_id] = check
        return list(merged.values())


@dataclass
class Score:
    result: str
    reasons: list[str]
    major_passed: int = 0
    major_total: int = 0
    critical_failures: list[tuple[Case, CheckResult]] = field(default_factory=list)
    major_failures: list[tuple[Case, CheckResult]] = field(default_factory=list)
    minor_failures: list[tuple[Case, CheckResult]] = field(default_factory=list)
    skipped: list[tuple[Case, CheckResult]] = field(default_factory=list)


def score(package: Package, results: list[CaseResult]) -> Score:
    s = Score("PASS", [])
    buckets = {
        "critical": s.critical_failures,
        "major": s.major_failures,
        "minor": s.minor_failures,
    }
    for r in results:
        for check in r.checks():
            severity = package.criteria[check.criterion_id].severity
            if check.status == "skip":
                s.skipped.append((r.case, check))
                continue
            if severity == "major":
                s.major_total += 1
                s.major_passed += check.status == "pass"
            if check.status == "fail":
                buckets[severity].append((r.case, check))

    confirmed = [f for f in s.critical_failures if f[0].status == "confirmed"]
    threshold = package.scoring.major_threshold
    if confirmed:
        s.result = "FAIL"
        s.reasons.append(f"{len(confirmed)} critical check(s) failed on confirmed cases")
    if s.major_total and s.major_passed / s.major_total < threshold:
        s.result = "FAIL"
        s.reasons.append(
            f"{s.major_passed} of {s.major_total} major checks passed, below the {threshold} threshold"
        )
    if s.result != "FAIL" and s.critical_failures:
        s.result = "REVIEW"
        s.reasons.append(
            f"{len(s.critical_failures)} critical check(s) failed, only on unconfirmed cases. "
            "The reference answer may be wrong, so a person needs to look"
        )
    return s
