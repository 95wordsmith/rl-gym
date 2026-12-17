"""A stand-in for a language model: an OpenAI-compatible endpoint on a local port that says what a test tells it to.

It exists so that everything around a model — the HTTP adapter, the agent loop, storage, streaming, the pages — can
be tested without calling, or paying for, a real one. Only tests and the throwaway servers for browser tests use it.
"""

from __future__ import annotations

import json
import re
import threading
import time
from collections import deque
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

Reply = dict[str, Any]
#: Decides the reply from the request body. Used when no scripted reply is left.
Brain = Callable[[dict[str, Any]], Reply]


def say(text: str, **extra: Any) -> Reply:
    return {"content": text, **extra}


def call(tool: str, arguments: dict[str, Any] | None = None, *, text: str | None = None) -> Reply:
    return calls((tool, arguments or {}), text=text)


def calls(*wanted: tuple[str, dict[str, Any]], text: str | None = None) -> Reply:
    return {"content": text, "tool_calls": list(wanted)}


def fail(status: int, message: str) -> Reply:
    return {"status": status, "error": message}


class StubModel:
    """Use as a context manager. ``script()`` queues replies; ``requests`` holds what the platform sent."""

    def __init__(self, brain: Brain | None = None, *, port: int = 0) -> None:
        self.brain = brain
        self.requests: list[dict[str, Any]] = []
        self._replies: deque[Reply] = deque()
        self._calls = 0
        #: Cleared by ``hold()``: requests then wait, like a slow model, until ``release()``.
        self._open = threading.Event()
        self._open.set()
        self.waiting = threading.Event()
        stub = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:  # noqa: N802 - name given by the base class
                body = json.loads(self.rfile.read(int(self.headers.get("content-length") or 0)) or b"{}")
                status, payload = stub._answer(body)
                data = json.dumps(payload).encode()
                try:
                    self.send_response(status)
                    self.send_header("content-type", "application/json")
                    self.send_header("content-length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                except OSError:
                    pass  # the platform hung up: the answer was stopped

            def log_message(self, *args: Any) -> None:
                pass

        self._server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
        self._server.daemon_threads = True
        self.url = f"http://127.0.0.1:{self._server.server_address[1]}/v1"
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

    def __enter__(self) -> StubModel:
        self._thread.start()
        return self

    def __exit__(self, *exc: object) -> None:
        self._open.set()
        self._server.shutdown()
        self._server.server_close()

    # ------------------------------------------------------------------ what it says
    def script(self, *replies: Reply) -> StubModel:
        self._replies.extend(replies)
        return self

    def hold(self) -> None:
        self.waiting.clear()
        self._open.clear()

    def release(self) -> None:
        self._open.set()

    def _answer(self, body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        self.requests.append(body)
        if not self._open.is_set():
            self.waiting.set()
            self._open.wait(timeout=60)
        if self._replies:
            reply = self._replies.popleft()
        elif self.brain is not None:
            reply = self.brain(body)
        else:
            return 500, {"error": {"message": "the test scripted no further reply"}}
        if "error" in reply:
            return reply["status"], {"error": {"message": reply["error"]}}
        message: dict[str, Any] = {"role": "assistant", "content": reply.get("content")}
        tool_calls = []
        for name, arguments in reply.get("tool_calls") or []:
            self._calls += 1
            tool_calls.append({"id": f"call_{self._calls}", "type": "function", "function": {"name": name, "arguments": json.dumps(arguments)}})
        if tool_calls:
            message["tool_calls"] = tool_calls
        size = len(json.dumps(body))
        return 200, {
            "id": f"stub-{len(self.requests)}",
            "object": "chat.completion",
            "model": str(body.get("model")),
            "choices": [{"index": 0, "message": message, "finish_reason": reply.get("finish_reason") or ("tool_calls" if tool_calls else "stop")}],
            "usage": {"prompt_tokens": size // 4, "completion_tokens": max(1, len(json.dumps(message)) // 4)},
        }


def review_reply(body: dict[str, Any]) -> Reply:
    """A task review with fixed scores. The remark "be strict" lowers them, "slowly" takes a few seconds."""
    form = body["tools"][0]["function"]["parameters"]["properties"]
    material = str(body["messages"][1]["content"])
    strict = "be strict" in material
    if "slowly" in material:
        time.sleep(6)
    scores = {name: {"score": 5 - position % 2, "reason": f"A fixed answer about {name}."} for position, name in enumerate(form["scores"]["properties"])}
    if strict:
        scores |= {"clarity": {"score": 2, "reason": "The request leaves open which ticket is meant."}, "fairness": {"score": 3, "reason": "Another wording of the note would fail."}}
    finding = {"severity": "high", "area": "request", "problem": "The request does not name the ticket.", "suggestion": "Add the ticket number, for example T-1107."}
    detail = {"severity": "low", "area": "verifiers", "problem": "The failure message is hard to understand.", "suggestion": "Say which field is wrong."}
    review: dict[str, Any] = {
        "summary": "This is the stand-in model for tests. It gives the same review every time.",
        "scores": scores,
        "findings": [finding, detail] if strict else [detail],
        "estimated_difficulty": "easy",
    }
    if "run" in form:
        review["run"] = (
            {"verdict": "too_strict", "cause": "verifiers", "explanation": "The agent did what was asked, but a verifier refused it."}
            if strict
            else {"verdict": "right", "cause": "none", "explanation": "The agent did what was asked."}
        )
    return call("submit_review", review)


def helpdesk_brain(body: dict[str, Any]) -> Reply:
    """A few fixed rules for the Helpdesk gym, enough to click through a conversation or a review in a browser.

    "raise T-1042" changes the priority, "look at T-1042" reads the ticket, "look at T-1042 slowly" takes a few
    seconds, "keep looking at T-1042" never ends by itself. Anything else is repeated back.
    """
    if any(tool["function"]["name"] == "submit_review" for tool in body.get("tools") or []):
        return review_reply(body)
    messages = body["messages"]
    asked = next((str(m.get("content") or "") for m in reversed(messages) if m["role"] == "user"), "")
    ticket = re.search(r"T-\d+", asked)
    if "slowly" in asked:
        time.sleep(3)
    if ticket and "keep looking" in asked:
        return call("get_ticket", {"ticket_id": ticket[0]})
    if messages[-1]["role"] == "tool":
        result = json.loads(messages[-1]["content"])
        if not result.get("ok"):
            return say(f"That did not work: {result['error']['message']}")
        data = result["data"].get("ticket", result["data"])
        return say(f"Done. **{ticket[0] if ticket else 'It'}** now has:\n\n- priority `{data.get('priority')}`\n- status `{data.get('status')}`")
    if ticket and "raise" in asked.lower():
        return call("set_ticket_priority", {"ticket_id": ticket[0], "priority": "high"}, text=f"I will raise {ticket[0]}.")
    if ticket:
        return call("get_ticket", {"ticket_id": ticket[0]})
    return say(f"You said: {asked}")


def stub_model_body(stub: StubModel, name: str = "Stand-in model (tests)") -> dict[str, Any]:
    """The body for ``POST /api/models`` that registers the stand-in."""
    return {
        "display_name": name,
        "provider": "openai_compatible",
        "model_identifier": "stand-in",
        "endpoint": stub.url,
        "tool_mode": "native",
        "context_window": 32_000,
        "price_input_per_million": 1.0,
        "price_output_per_million": 2.0,
    }
