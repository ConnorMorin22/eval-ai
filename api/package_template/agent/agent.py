"""The starter agent: one model call per case. Import run_agent() to use it in a prototype."""

import json
from pathlib import Path

import anthropic
import yaml

HERE = Path(__file__).resolve().parent


def build_request(case_input: str) -> dict:
    settings = yaml.safe_load((HERE / "agent.yaml").read_text(encoding="utf-8"))
    schema = json.loads((HERE.parent / "output_schema.json").read_text(encoding="utf-8"))
    prompt = (HERE / "prompt.md").read_text(encoding="utf-8").strip()
    files = sorted(f for f in (HERE / "context").glob("*") if f.is_file())
    policy = "\n\n".join(f.read_text(encoding="utf-8").strip() for f in files)
    return {
        "model": settings["model"],
        "max_tokens": 16000,
        "system": [
            {
                "type": "text",
                "text": f"{prompt}\n\n<policy>\n{policy}\n</policy>",
                "cache_control": {"type": "ephemeral"},
            }
        ],
        "messages": [{"role": "user", "content": case_input}],
        "output_config": {
            "effort": settings["effort"],
            "format": {"type": "json_schema", "schema": schema},
        },
    }


def run_agent(case_input: str, client: anthropic.Anthropic | None = None) -> dict:
    client = client or anthropic.Anthropic()
    response = client.messages.create(**build_request(case_input))
    if response.stop_reason != "end_turn":
        raise RuntimeError(f"no usable output (stop reason: {response.stop_reason})")
    text = [block.text for block in response.content if block.type == "text"][-1]
    return json.loads(text)
