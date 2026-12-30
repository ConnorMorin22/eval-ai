"""Builds the package zip. Uses no clock and no random values, so a version always exports the same."""

import io
import json
import zipfile
from pathlib import Path

import yaml

import evalkit
from api.config import settings
from api.content import basis_hash
from evalkit.models import Framework, Label

TEMPLATE = Path(__file__).parent / "package_template"
FOLDER = "eval-package"
FIXED_TIME = (2026, 1, 1, 0, 0, 0)


class _Dumper(yaml.SafeDumper):
    pass


_Dumper.add_representer(
    str,
    lambda d, s: d.represent_scalar("tag:yaml.org,2002:str", s, style="|" if "\n" in s else None),
)


def _yaml(data) -> str:
    return yaml.dump(data, Dumper=_Dumper, sort_keys=False, allow_unicode=True, width=100)


def _json(data) -> str:
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


def _jsonl(items) -> str:
    return "".join(json.dumps(i.model_dump(mode="json"), ensure_ascii=False) + "\n" for i in items)


def _bullets(items: list[str], empty: str) -> str:
    return "\n".join(f"- {item}" for item in items) or empty


def _calibration_text(calibration: dict | None) -> str:
    if not calibration:
        return (
            "**Not run yet.** Nobody has checked these graders against the expert's verdicts. "
            "Run `python -m evalkit calibrate` before relying on any result."
        )
    lines = [
        f"- `{split}` samples: graders agreed with the expert on {c['agree']} of {c['total']}"
        for split, c in calibration["counts"].items()
    ]
    missed = ", ".join(calibration["false_passes"]) or "none"
    lines.append(f"- Samples the expert failed but the graders passed: {missed}")
    return "\n".join(lines)


def _readme(f: Framework, number: int, calibration: dict | None) -> str:
    trials = sum(
        f.scoring.critical_trials
        if any(c.severity == "critical" and c.id in case.criterion_ids for c in f.criteria)
        else f.scoring.default_trials
        for case in f.cases
    )
    dev = sum(c.split == "dev" for c in f.cases)
    confirmed = sum(c.status == "confirmed" for c in f.cases)
    warning = ""
    if f.agent.basis_hash != basis_hash(f):
        warning = (
            "\n> **The agent prompt is out of date.** The criteria, risks, task or output schema "
            "changed after it was written.\n"
        )
    return f"""# Eval package, version {number}

{f.task.summary}

This package holds a starter agent, {len(f.cases)} test cases and the graders that check them.
{warning}
## Run it

You need Python 3.12 or later and access to the Claude API.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export ANTHROPIC_API_KEY=...   # or sign in with: ant auth login
python -m evalkit run
```

A full run makes {trials} agent calls plus judge calls, billed to your API account.

| Command | Does |
|---|---|
| `python -m evalkit run` | Tests the starter agent on every case and writes `results.json` |
| `python -m evalkit run --split dev` | Runs only the cases meant for tuning |
| `python -m evalkit run --case {f.cases[0].id}` | Runs one case |
| `python -m evalkit run --target adapter` | Tests your own agent, once you complete `adapter.py` |
| `python -m evalkit calibrate` | Regrades the expert's labelled samples. Use it after changing a grader |

## Read the result

| Result | Exit code | Meaning |
|---|---|---|
| PASS | 0 | No critical check failed, and at least {f.scoring.major_threshold} of major checks passed |
| FAIL | 1 | A critical check failed on a confirmed case, or too many major checks failed |
| REVIEW | 2 | A critical check failed, but only on unconfirmed cases. The reference answer may be wrong, so a person needs to look |
| Error | 3 | The run could not finish |

Cases that cover a critical criterion run {f.scoring.critical_trials} times, and one failure counts. Minor checks are reported but never change the result.

## Improve the agent

1. Run `python -m evalkit run --split dev` and read the failures.
2. Edit `agent/prompt.md`.
3. Repeat. Run `--split test` only to measure, not to tune.

Do not copy cases or labels into the prompt. The score would rise without the agent getting better.

## Do the graders match the expert?

{_calibration_text(calibration)}

## Known limits

- The package reflects one expert's judgment.
- Only {confirmed} of {len(f.cases)} cases have an answer the expert confirmed. The rest are marked `unconfirmed`.
- {dev} cases are for tuning and {len(f.cases) - dev} are for measuring. All are synthetic and can miss what real inputs contain. Add real cases to `cases.jsonl` before relying on the results.
- Twelve labelled samples can expose a bad grader. They cannot prove a good one.

## Known gaps

{_bullets([g.description for g in f.gaps], "None recorded.")}

## Open issues

{_bullets([i.description for i in f.open_issues], "None recorded.")}
"""


def _brief(f: Framework) -> str:
    groups = []
    for severity, title in (
        ("critical", "Must never fail"), ("major", "Important"), ("minor", "Style"),
    ):  # fmt: skip
        rules = [
            f"- **{c.statement}.**\n  - Good: {c.pass_example}\n  - Bad: {c.fail_example}"
            for c in f.criteria
            if c.severity == severity
        ]
        if rules:
            groups.append(f"### {title}\n\n" + "\n".join(rules))
    risks = "\n".join(
        f"{r.rank}. **{r.statement}.** {r.harm}{' Never acceptable.' if r.critical else ''}"
        for r in sorted(f.risks, key=lambda r: r.rank)
    )
    fields = [
        f"`{name}`: "
        + (", ".join(map(str, s["enum"])) if "enum" in s else "list of text" if s["type"] == "array" else s["type"])
        for name, s in f.output_schema["properties"].items()
    ]
    return f"""# Agent brief

For anyone building or changing the agent. The full rules are in `agent/context/` and `criteria.yaml`.

## Task

{f.task.summary}

- **Input:** {f.task.input_description}
- **Output:** {f.task.output_description}

## Output fields

{_bullets(fields, "None.")}

## Risks, most harmful first

{risks}

## Rules

{chr(10).join(groups[:1])}

{(chr(10) * 2).join(groups[1:])}

## What the expert did not settle

{_bullets([g.description for g in f.gaps], "Nothing recorded.")}
"""


def build_files(
    framework: Framework,
    number: int,
    labels: list[Label],
    policy: dict[str, str],
    calibration: dict | None,
) -> dict[str, str]:
    f = framework
    data = f.model_dump(mode="json")
    files = {
        "README.md": _readme(f, number, calibration),
        "AGENT_BRIEF.md": _brief(f),
        "CHANGES.md": f"# Changes\n\nVersion {number}. No edits since the expert's approval.\n",
        "agent/prompt.md": f.agent.prompt,
        "agent/agent.yaml": _yaml({"model": f.agent.model, "effort": f.agent.effort}),
        "eval.yaml": _yaml(
            {
                "version": number,
                "task": data["task"],
                "scoring": data["scoring"],
                "judge": {"model": settings.judge_model, "effort": settings.judge_effort},
                "gaps": data["gaps"],
                "open_issues": data["open_issues"],
            }
        ),
        "criteria.yaml": _yaml({"risks": data["risks"], "criteria": data["criteria"]}),
        "graders.yaml": _yaml({"graders": data["graders"]}),
        "output_schema.json": _json(f.output_schema),
        "cases.jsonl": _jsonl(f.cases),
        "labels.jsonl": _jsonl(sorted(labels, key=lambda x: x.display_order)),
        "calibration.json": _json(calibration or {"status": "not_run"}),
    }
    files |= {f"agent/context/{Path(name).stem}.md": text for name, text in policy.items()}
    for name in ("agent/agent.py", "adapter.py", "requirements.txt"):
        files[name] = (TEMPLATE / name).read_text(encoding="utf-8")
    for source in Path(evalkit.__file__).parent.glob("*.py"):
        files[f"evalkit/{source.name}"] = source.read_text(encoding="utf-8")
    return files


def build_zip(files: dict[str, str]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name in sorted(files):
            info = zipfile.ZipInfo(f"{FOLDER}/{name}", FIXED_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            archive.writestr(info, files[name].encode("utf-8"))
    return buffer.getvalue()
