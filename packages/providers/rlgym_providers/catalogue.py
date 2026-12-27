"""One native function for many tools - for providers that limit how many tool definitions a request may carry.

OpenAI accepts at most 128 tool definitions in one request, and some gyms offer more. :class:`CatalogueAdapter`
wraps a native adapter for such a run. The provider is given **one** function, ``call_tool``, whose arguments
are the name of a tool and that tool's arguments; the tools themselves are listed in the system message with
their descriptions and argument schemas (the same catalogue as the ReAct protocol's). The model therefore
keeps the provider's own, structured way of asking for a tool - which models follow far more reliably than a
text format - and every tool stays available.

The platform never sees the wrapping. A ``call_tool`` request comes out of :meth:`CatalogueAdapter.generate` as
an ordinary tool call of the named tool, with the provider's call id, and is validated, executed and recorded
like any other. On the way back, earlier tool calls in the history are wrapped again, so the provider sees the
calls it made.

Requests the wrapper cannot read become tool calls with ``parse_error`` set, which the agent loop returns to
the model as an error it can correct: a missing tool name, or arguments that are not a JSON object.
"""

from __future__ import annotations

import json
from typing import Any

from rlgym_core import Capabilities, ConnectionStatus, Message, ModelResponse, SamplingParams, ToolCall
from rlgym_core.tools import ToolSpec

from .base import ModelAdapter
from .react import render_tool

STATE_KEY = "catalogue"
CALL_TOOL = "call_tool"


def dispatch_name(tools: list[ToolSpec]) -> str:
    """The name of the one function: ``call_tool``, or a variant no offered tool already has."""
    taken = {tool.name for tool in tools}
    name = CALL_TOOL
    while name in taken:
        name = f"{name}_"
    return name


def dispatch_tool(tools: list[ToolSpec]) -> ToolSpec:
    return ToolSpec(
        name=dispatch_name(tools),
        description=(
            'Call one of the tools listed under "Available tools" in the instructions. This is how every tool is used: '
            "the tool is executed and its result is returned to you."
        ),
        input_schema={
            "type": "object",
            "properties": {
                "name": {"type": "string", "enum": [tool.name for tool in tools], "description": "The name of the tool, spelled exactly."},
                "arguments": {"type": "object", "description": "The tool's arguments as one JSON object that follows its schema. {} when it takes none."},
            },
            "required": ["name", "arguments"],
        },
    )


def instructions(function: str) -> str:
    return (
        "# Using tools\n\n"
        f"You have one function, `{function}`. Every tool listed under \"Available tools\" is used through it: pass the tool's "
        "name as `name` and the tool's own arguments as `arguments`, one JSON object that follows the tool's schema "
        "(`{}` when it takes none). The tools are real: each call is executed and its result is returned to you. "
        f"Call `{function}` whenever the work needs a tool, as often as it takes, and never say that tools are unavailable."
    )


def build_system_message(system: str | None, tools: list[ToolSpec]) -> str:
    catalogue = "\n\n".join(render_tool(tool) for tool in tools) or "(no tools are available)"
    sections = [system.rstrip()] if system and system.strip() else []
    sections += [instructions(dispatch_name(tools)), f"## Available tools\n\n{catalogue}"]
    return "\n\n".join(sections)


def _direct(message: Message) -> set[str]:
    state = message.provider_state.get(STATE_KEY) if isinstance(message.provider_state, dict) else None
    return set(state.get("direct") or []) if isinstance(state, dict) else set()


def wrap_history(messages: list[Message], tools: list[ToolSpec]) -> list[Message]:
    """The history as the provider saw it: the catalogue in the system message, tool calls as calls of the one function."""
    function = dispatch_name(tools)
    wrapped: list[Message] = []
    has_system = False
    for message in messages:
        if message.role == "system" and not has_system:
            has_system = True
            wrapped.append(message.model_copy(update={"content": build_system_message(message.content, tools)}))
        elif message.role == "assistant" and message.tool_calls:
            direct = _direct(message)
            calls = [
                call if call.id in direct else call.model_copy(update={"name": function, "arguments": {"name": call.name, "arguments": call.arguments}})
                for call in message.tool_calls
            ]
            wrapped.append(message.model_copy(update={"tool_calls": calls}))
        else:
            wrapped.append(message)
    if not has_system:
        wrapped.insert(0, Message(role="system", content=build_system_message(None, tools)))
    return wrapped


def unwrap_call(call: ToolCall, function: str) -> ToolCall:
    """The tool call the model meant by one call of the function."""
    if call.parse_error:
        return call
    body = call.arguments if isinstance(call.arguments, dict) else {}
    name = body.get("name")
    if not isinstance(name, str) or not name.strip():
        return call.model_copy(update={"arguments": {}, "parse_error": f'`{function}` needs "name": the name of one tool from "Available tools".'})
    arguments: Any = body.get("arguments")
    if isinstance(arguments, str):
        try:
            arguments = json.loads(arguments) if arguments.strip() else {}
        except ValueError:
            arguments = None
    elif arguments is None and "arguments" not in body:
        # Some models put the tool's arguments next to the name instead of inside "arguments".
        arguments = {key: value for key, value in body.items() if key != "name"}
    if not isinstance(arguments, dict):
        return call.model_copy(
            update={"name": name.strip(), "arguments": {}, "parse_error": f'"arguments" of `{function}` must be one JSON object with the arguments of {name.strip()}.'}
        )
    return call.model_copy(update={"name": name.strip(), "arguments": arguments})


class CatalogueAdapter:
    """Wraps a native adapter: the tools are listed in the instructions and called through one native function."""

    effective_tool_mode = "native"

    def __init__(self, inner: ModelAdapter, *, note: str | None = None) -> None:
        self.inner = inner
        self.config = inner.config
        #: Why the tools are not passed one by one (shown with the run).
        self.tool_mode_note = note

    def __repr__(self) -> str:
        return f"CatalogueAdapter({self.inner!r})"

    def capabilities(self) -> Capabilities:
        return self.inner.capabilities()

    async def test_connection(self) -> ConnectionStatus:
        return await self.inner.test_connection()

    async def aclose(self) -> None:
        await self.inner.aclose()

    async def generate(self, messages: list[Message], tools: list[ToolSpec], params: SamplingParams) -> ModelResponse:
        if not tools:
            return await self.inner.generate(messages, tools, params)
        function = dispatch_name(tools)
        response = await self.inner.generate(wrap_history(messages, tools), [dispatch_tool(tools)], params)
        message = response.message
        if not message.tool_calls:
            return response
        # A call of a tool by its own name (not through the function) is passed on as it is, and remembered so
        # that the history shows the provider the call it made.
        direct = [call.id for call in message.tool_calls if call.name != function]
        calls = [call if call.name != function else unwrap_call(call, function) for call in message.tool_calls]
        state = message.provider_state
        if direct:
            state = {**(state if isinstance(state, dict) else {}), STATE_KEY: {"direct": direct}}
        return response.model_copy(update={"message": message.model_copy(update={"tool_calls": calls, "provider_state": state})})
