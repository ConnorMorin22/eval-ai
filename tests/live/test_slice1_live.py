"""Live tests 1.3 and 1.8. They use a clean Python environment and the real Claude API."""

import json
import os
import subprocess

import pytest

from api.config import ROOT
from tests import stubs

pytestmark = pytest.mark.live


def environment() -> dict:
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "VIRTUAL_ENV")}
    file = ROOT / ".env"
    for line in file.read_text().splitlines() if file.exists() else []:
        name, _, value = line.partition("=")
        if name.strip() == "ANTHROPIC_API_KEY" and value.strip():
            env["ANTHROPIC_API_KEY"] = value.strip().strip("\"'")
    return env


@pytest.fixture(scope="module")
def python(tmp_path_factory):
    venv = tmp_path_factory.mktemp("clean") / "venv"
    subprocess.run(["uv", "venv", "-q", "--python", "3.12", venv], check=True)
    requirements = ROOT / "api" / "package_template" / "requirements.txt"
    subprocess.run(
        ["uv", "pip", "install", "-q", "--python", venv / "bin" / "python", "-r", requirements],
        check=True,
    )
    return venv / "bin" / "python"


def kit(python, package, *args):
    done = subprocess.run(
        [python, "-m", "evalkit", *args], cwd=package, env=environment(), capture_output=True, text=True
    )
    print(done.stdout, done.stderr)
    return done


@pytest.mark.parametrize("attempt", [1, 2, 3])
def test_1_3_good_passes_and_bad_fails(python, package, attempt):
    stubs.install(package, stubs.outputs("good"))
    assert kit(python, package, "run", "--target", "adapter").returncode == 0
    stubs.install(package, stubs.outputs("bad"))
    bad = kit(python, package, "run", "--target", "adapter")
    assert bad.returncode == 1
    assert "C1: A claim the policy covers is approved" in bad.stdout.split("CRITICAL failures")[1]


def test_1_8_starter_agent_completes_all_cases(python, package):
    done = kit(python, package, "run")
    assert done.returncode in (0, 1, 2) and "RESULT:" in done.stdout
    cases = json.loads((package / "results.json").read_text())["cases"]
    assert len(cases) == 24
    assert not [t["error"] for c in cases for t in c["trials"] if t["error"]]
