"""The things a package can test: the starter agent, or the FDE's own agent."""

import importlib.util
from pathlib import Path
from types import ModuleType
from typing import Any, Callable

from evalkit.errors import EvalError

Target = Callable[[str], dict]


def _load(path: Path, name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    if not path.exists() or spec is None or spec.loader is None:
        raise EvalError(f"{path.name} was not found.")
    module = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(module)
    except Exception as error:
        raise EvalError(f"{path.name} could not be loaded: {error!r}") from error
    return module


def load_target(name: str, root: Path, client: Any) -> Target:
    if name == "agent":
        module = _load(root / "agent" / "agent.py", "starter_agent")
        return lambda case_input: module.run_agent(case_input, client=client)
    module = _load(root / "adapter.py", "adapter")
    if not callable(getattr(module, "run_agent", None)):
        raise EvalError("adapter.py must define run_agent(case_input).")
    return module.run_agent
