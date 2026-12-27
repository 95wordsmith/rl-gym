"""ReAct text protocol - tool use for models without native tool calling.

:class:`ReActAdapter` wraps any chat adapter. The wrapped model never receives tool definitions in
its provider's native format. Instead the tool catalogue is appended to the system message, the model
answers in plain text, and this module translates between that text and the platform's tool calls.
The adapter reports ``effective_tool_mode == "react"``.

The protocol
============

The system message is extended with a "# Tool protocol" section (:func:`protocol_instructions`) and an
"## Available tools" catalogue listing every tool's name, description and argument JSON Schema.

To call a tool the model replies with::

    Thought: <free text, optional>
    Action: <tool_name>
    Action Input: <one JSON object with the arguments>

To finish, it replies with::

    Thought: <free text, optional>
    Final Answer: <the final message>

The platform executes the tool and sends the result as the next user message::

    Observation: <the tool result as JSON>

When a task requires an explicit ``submit_final_answer`` tool call, that tool is listed like any
other and the instructions tell the model to finish with it.

Parsing rules (strict)
======================

* Labels are recognised at the start of a line, ignoring case, leading whitespace and Markdown
  emphasis (``**Action:**`` is accepted).
* Exactly one ``Action`` with exactly one ``Action Input`` per reply. The action line holds only the
  tool name, which must be one of the offered tools.
* ``Action Input`` must be exactly one JSON object and nothing may follow it. ``{}`` is required for
  a tool without arguments. **Decision:** one Markdown code fence around the object (three backticks,
  optionally tagged ``json``) is accepted, because small models add it habitually and it is
  unambiguous; the content must still be exactly one JSON object.
* A reply is cut at the first line that starts with ``Observation:``. Models must not write
  observations themselves; the cut has the same effect as the ``Observation:`` stop sequence that
  is sent to providers supporting stop sequences.
* Everything after ``Final Answer:`` is the answer. A reply with an ``Action`` before the final answer,
  or a complete ``Action`` / ``Action Input`` pair after it, is rejected.
* A placeholder on the action line (``Action: None``, which small models write when they are done)
  is not a tool call and is rejected too, also next to a final answer; the error says how to finish.
* Anything else - prose only, an empty reply, invalid JSON, an unknown tool, several actions, an
  action together with a final answer - yields **no tool call** and sets
  ``ModelResponse.protocol_error`` to a precise message. The agent loop returns it to the model as
  a structured ``PARSE_ERROR`` and counts it.

History
=======

Earlier turns are rewritten into the same text form for the wrapped model: assistant tool calls
become ``Thought`` / ``Action`` / ``Action Input`` text (the model's own text is reused verbatim when
available), and tool results become ``Observation: <json>`` user messages. ``Message.content`` of a
tool-calling turn is the model's reply as written; for a final answer it is the answer text only.
``Thought`` text is ordinary model output and is never copied into ``Message.reasoning_summary``.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any, Literal

from rlgym_core import Capabilities, ConnectionStatus, Message, ModelResponse, SamplingParams, ToolCall
from rlgym_core.tools import SUBMIT_FINAL_ANSWER_TOOL, ToolSpec

from .base import ModelAdapter
from .common import assistant_turn, clip, json_type_name, make_call_id

STATE_KEY = "react"
#: Sent to providers that support stop sequences; the parser applies the same cut itself.
STOP_SEQUENCE = "\nObservation:"
_TRUNCATED_FINISH_REASONS = frozenset({"length", "max_tokens", "MAX_TOKENS"})
#: Placeholders models write on the Action line when they do not want to call a tool (only the error text differs).
_NO_ACTION_WORDS = frozenset({"none", "null", "nil", "n/a", "na", "no action", "nothing", "-", "finish", "final answer"})


def _label(pattern: str) -> re.Pattern[str]:
    return re.compile(
        rf"^[ \t]*(?:[#>]+[ \t]*)?(?P<em>[*_]{{1,3}})?{pattern}[ \t]*(?:(?P=em))?[ \t]*:(?:(?P=em))?[ \t]*",
        re.IGNORECASE | re.MULTILINE,
    )


_ACTION = _label(r"Action(?![ \t]*Input)")
_ACTION_INPUT = _label(r"Action[ \t]*Input")
_FINAL = _label(r"Final[ \t]*Answer")
_THOUGHT = _label("Thought")
_OBSERVATION = _label("Observation")
_FENCE = re.compile(r"^```[A-Za-z]*[ \t]*\r?\n(?P<body>.*?)\r?\n?```$", re.DOTALL)


@dataclass(frozen=True)
class ParsedReply:
    """Result of :func:`parse_reply`."""

    kind: Literal["action", "final", "error"]
    #: The reply as kept in the transcript: cut at the first ``Observation:`` line, right-stripped.
    text: str
    thought: str | None = None
    tool_name: str | None = None
    arguments: dict[str, Any] | None = None
    final_answer: str | None = None
    error: str | None = None


def _thought(text: str) -> str | None:
    text = text.strip()
    match = _THOUGHT.match(text)
    return (text[match.end() :].strip() if match else text) or None


def _how_to_finish(tool_names: list[str]) -> str:
    if SUBMIT_FINAL_ANSWER_TOOL in tool_names:
        return f"To use a tool, name one from the list; to finish, send 'Action: {SUBMIT_FINAL_ANSWER_TOOL}' with its Action Input."
    return "To use a tool, name one from the list; if you are finished, reply with only 'Final Answer: <text>' and no Action line."


def parse_reply(reply: str | None, tool_names: list[str]) -> ParsedReply:
    """Parse one model reply according to the module's protocol. Never raises."""
    raw = reply or ""
    observation = _OBSERVATION.search(raw)
    text = (raw[: observation.start()] if observation else raw).rstrip()

    def fail(message: str) -> ParsedReply:
        return ParsedReply(kind="error", text=text, error=message)

    if not text.strip():
        if observation:
            return fail("The reply starts with an Observation. Never write observations yourself: send an Action or a Final Answer.")
        return fail("The reply was empty. Send 'Action:' and 'Action Input:' to use a tool, or 'Final Answer:' to finish.")

    actions = list(_ACTION.finditer(text))
    inputs = list(_ACTION_INPUT.finditer(text))
    final = _FINAL.search(text)
    if final:
        before = any(match.start() < final.start() for match in actions + inputs)
        pair_after = any(m.start() > final.start() for m in actions) and any(m.start() > final.start() for m in inputs)
        if before or pair_after:
            return fail(
                "The reply contains both an Action and a Final Answer. Send exactly one of them: an Action with its "
                "Action Input to use a tool, or only 'Final Answer: <text>' with no Action line to finish."
            )
        answer = text[final.end() :].strip()
        if not answer:
            return fail("The Final Answer is empty. Write the final message after 'Final Answer:'.")
        return ParsedReply(kind="final", text=text, thought=_thought(text[: final.start()]), final_answer=answer)

    if not actions and not inputs:
        return fail(
            "The reply does not follow the tool protocol. Send 'Action: <tool_name>' followed by "
            "'Action Input: <JSON object>' to use a tool, or 'Final Answer: <text>' to finish."
        )
    if not actions:
        return fail("The reply has an 'Action Input:' line but no 'Action:' line naming the tool.")
    if len(actions) > 1:
        return fail(f"The reply contains {len(actions)} Action lines. Send exactly one Action per reply and wait for its Observation.")
    if len(inputs) > 1:
        return fail(f"The reply contains {len(inputs)} Action Input lines. Send exactly one Action with one Action Input.")
    action, arguments_label = actions[0], inputs[0] if inputs else None
    if arguments_label is not None and arguments_label.start() < action.start():
        return fail("'Action Input:' must come after the 'Action:' line.")

    name_lines = text[action.end() : arguments_label.start() if arguments_label else len(text)].strip().splitlines()
    name = name_lines[0].strip().strip("`'\"*") if name_lines else ""
    if not name:
        return fail("The Action line does not name a tool.")
    if name not in tool_names:
        if name.lower().rstrip(".") in _NO_ACTION_WORDS:
            # Small models write "Action: None" when they are done; say how to finish instead of asking for arguments.
            return fail(f"'Action: {name}' is not a tool call. {_how_to_finish(tool_names)}")
        return fail(f"Unknown tool {name!r}. Available tools: {', '.join(tool_names) or '(none)'}.")
    if arguments_label is None:
        return fail("The Action has no 'Action Input:' line. Add 'Action Input: <JSON object>' (use {} for no arguments).")
    if any(line.strip() for line in name_lines[1:]):
        return fail("Unexpected text between the Action line and 'Action Input:'. The Action line must hold only the tool name.")

    payload = text[arguments_label.end() :].strip()
    fenced = _FENCE.match(payload)
    if fenced:
        payload = fenced.group("body").strip()
    if not payload:
        return fail("Action Input is empty. Provide one JSON object (use {} for no arguments).")
    try:
        value, end = json.JSONDecoder().raw_decode(payload)
    except json.JSONDecodeError as exc:
        return fail(f"Action Input is not valid JSON: {exc.msg} (line {exc.lineno}, column {exc.colno}). Provide exactly one JSON object.")
    if not isinstance(value, dict):
        return fail(f"Action Input must be a JSON object, got {json_type_name(value)}.")
    rest = payload[end:].strip()
    if rest:
        return fail(f"Unexpected text after the Action Input JSON object: {clip(rest, 80)!r}. End the reply right after the JSON object.")
    return ParsedReply(kind="action", text=text, thought=_thought(text[: action.start()]), tool_name=name, arguments=value)


# ---------------------------------------------------------------------- rendering
def protocol_instructions(*, submit_tool: bool = False) -> str:
    """The "# Tool protocol" section that is appended to the system message."""
    if submit_tool:
        intro = "You act by replying in plain text. To use a tool, reply in exactly this format:"
        finish = (
            f"To finish, call the `{SUBMIT_FINAL_ANSWER_TOOL}` tool with an Action like any other tool. "
            "A reply without an Action does not end the task."
        )
        exclusive = "- Every reply contains an Action. \"Action: None\" is invalid."
    else:
        intro = (
            "You act by replying in plain text. Every reply has exactly one of two forms.\n\n"
            "Form 1 - to use a tool:"
        )
        finish = (
            "Form 2 - to finish, when the task is complete or cannot be completed:\n\n"
            "Thought: <optional>\n"
            "Final Answer: <your final message>"
        )
        exclusive = (
            "- Never put an Action and a Final Answer in the same reply. When no tool is needed, use form 2 "
            "without an Action line (\"Action: None\" is invalid)."
        )
    return (
        "# Tool protocol\n\n"
        f"You cannot call tools natively in this conversation. {intro}\n\n"
        "Thought: <your reasoning about the next step, optional>\n"
        "Action: <the name of one tool from \"Available tools\">\n"
        "Action Input: <one JSON object with the tool's arguments>\n\n"
        "Then stop. The tool result arrives in the next message as:\n\n"
        "Observation: <tool result as JSON>\n\n"
        f"{finish}\n\n"
        "Rules:\n"
        "- Exactly one Action per reply, and nothing after the Action Input JSON. Never write an Observation yourself.\n"
        "- Action Input is one valid JSON object with double-quoted keys and strings, without comments. Use {} when a tool takes no arguments.\n"
        "- Use only tool names from the list below, spelled exactly.\n"
        f"{exclusive}\n"
        "- A message with the error code PARSE_ERROR means your previous reply broke this format: send it again correctly."
    )


def render_tool(tool: ToolSpec) -> str:
    schema = json.dumps(tool.input_schema, ensure_ascii=False)
    return f"### {tool.name}\n{tool.description.strip()}\nArguments (JSON Schema): {schema}"


def build_system_message(system: str | None, tools: list[ToolSpec]) -> str:
    """The original system message plus the protocol section and the tool catalogue."""
    submit = any(tool.name == SUBMIT_FINAL_ANSWER_TOOL for tool in tools)
    catalogue = "\n\n".join(render_tool(tool) for tool in tools) or "(no tools are available)"
    sections = [system.rstrip()] if system and system.strip() else []
    sections += [protocol_instructions(submit_tool=submit), f"## Available tools\n\n{catalogue}"]
    return "\n\n".join(sections)


def render_action(thought: str | None, name: str, arguments: dict[str, Any]) -> str:
    lines = [f"Thought: {thought}"] if thought else []
    lines += [f"Action: {name}", f"Action Input: {json.dumps(arguments, ensure_ascii=False)}"]
    return "\n".join(lines)


def render_observation(content: str | None) -> str:
    return f"Observation: {content or ''}"


def _assistant_text(message: Message) -> str:
    state = message.provider_state.get(STATE_KEY) if isinstance(message.provider_state, dict) else None
    if isinstance(state, dict) and isinstance(state.get("text"), str):
        return state["text"]
    if not message.tool_calls:
        return message.content or ""
    if len(message.tool_calls) == 1 and message.content:
        call = message.tool_calls[0]
        parsed = parse_reply(message.content, [call.name])
        if parsed.kind == "action" and parsed.arguments == call.arguments:
            return message.content
    # A turn recorded in native form: express it in the protocol's text form.
    return "\n".join(
        render_action(message.content if index == 0 else None, call.name, call.arguments)
        for index, call in enumerate(message.tool_calls)
    )


def rewrite_history(messages: list[Message], tools: list[ToolSpec]) -> list[Message]:
    """Text-only history for the wrapped model (system + protocol, user, assistant, observations)."""
    rewritten: list[Message] = []
    observations: list[str] = []
    has_system = False

    def flush() -> None:
        if observations:
            rewritten.append(Message(role="user", content="\n".join(observations)))
            observations.clear()

    for message in messages:
        if message.role == "tool":
            observations.append(render_observation(message.content))
            continue
        flush()
        if message.role == "system":
            content = message.content if has_system else build_system_message(message.content, tools)
            has_system = True
            rewritten.append(Message(role="system", content=content))
        elif message.role == "user":
            rewritten.append(Message(role="user", content=message.content))
        else:
            rewritten.append(Message(role="assistant", content=_assistant_text(message)))
    flush()
    if not has_system:
        rewritten.insert(0, Message(role="system", content=build_system_message(None, tools)))
    return rewritten


# ---------------------------------------------------------------------- adapter
class ReActAdapter:
    """Wraps a chat adapter and speaks the ReAct text protocol with it."""

    effective_tool_mode = "react"

    def __init__(self, inner: ModelAdapter, *, note: str | None = None) -> None:
        self.inner = inner
        self.config = inner.config
        #: Why this protocol is used although the model can call tools natively (shown with the run).
        self.tool_mode_note = note

    def __repr__(self) -> str:
        return f"ReActAdapter({self.inner!r})"

    def capabilities(self) -> Capabilities:
        inner = self.inner.capabilities()
        return Capabilities(
            native_tool_calling=False,
            parallel_tool_calls=False,
            max_context=inner.max_context,
            reasoning_summaries=inner.reasoning_summaries,
        )

    async def test_connection(self) -> ConnectionStatus:
        status = await self.inner.test_connection()
        status.details = {**status.details, "effective_tool_mode": self.effective_tool_mode}
        return status

    async def aclose(self) -> None:
        await self.inner.aclose()

    def _inner_params(self, params: SamplingParams) -> SamplingParams:
        hook = getattr(self.inner, "stop_sequence_extra", None)
        if hook is None:
            return params
        return params.model_copy(update={"extra": {**params.extra, **hook([STOP_SEQUENCE], params.extra)}})

    async def generate(self, messages: list[Message], tools: list[ToolSpec], params: SamplingParams) -> ModelResponse:
        turn = assistant_turn(messages)
        response = await self.inner.generate(rewrite_history(messages, tools), [], self._inner_params(params))
        parsed = parse_reply(response.message.content, [tool.name for tool in tools])
        reasoning = response.message.reasoning_summary
        state = {STATE_KEY: {"text": parsed.text}}
        protocol_error = None
        if parsed.kind == "action":
            call = ToolCall(id=make_call_id(turn, 0), name=parsed.tool_name or "", arguments=parsed.arguments or {})
            message = Message(role="assistant", content=parsed.text, tool_calls=[call], reasoning_summary=reasoning, provider_state=state)
        elif parsed.kind == "final":
            message = Message(role="assistant", content=parsed.final_answer, reasoning_summary=reasoning, provider_state=state)
        else:
            protocol_error = parsed.error
            if response.finish_reason in _TRUNCATED_FINISH_REASONS:
                protocol_error = f"{protocol_error} The reply was cut off by the output token limit."
            message = Message(role="assistant", content=parsed.text or None, reasoning_summary=reasoning, provider_state=state)
        return response.model_copy(update={"message": message, "protocol_error": protocol_error})
