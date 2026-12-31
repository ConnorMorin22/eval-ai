"""Stands in for anthropic.Anthropic. Records requests and returns fixed responses."""

import json
import threading
from types import SimpleNamespace as NS


class FakeClient:
    def __init__(self, agent_outputs: dict[str, dict] | None = None, judge=lambda user: "pass"):
        self.agent_outputs = agent_outputs or {}
        self.judge = judge
        self.requests: list[dict] = []
        self.lock = threading.Lock()
        self.messages = NS(create=self.create)

    def create(self, **request):
        with self.lock:
            self.requests.append(request)
        user = request["messages"][0]["content"]
        if self.is_judge(request):
            body = {"reasoning": "fixed", "verdict": self.judge(user)}
        else:
            body = self.agent_outputs[user]
        return NS(stop_reason="end_turn", content=[NS(type="text", text=json.dumps(body))])

    @staticmethod
    def is_judge(request) -> bool:
        return "verdict" in request["output_config"]["format"]["schema"]["properties"]

    def agent_requests(self) -> list[dict]:
        return [r for r in self.requests if not self.is_judge(r)]
