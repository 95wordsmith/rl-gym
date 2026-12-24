"""Who wrote what (D-94): the origin labels of a turn that began as a model's draft.

A turn has two labelled parts: the reply (what the assistant says and calls) and, in thinking mode, the
thinking. Each is ``human``, ``model_draft`` or ``model_draft_edited``. The rules lean one way on purpose:
text that began with a model is never labelled ``human`` again, however much of it a person rewrote.
"""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any

from rlgym_core import SftOrigin, SftToolCall, SftTurn

HUMAN: SftOrigin = "human"
DRAFT: SftOrigin = "model_draft"
EDITED: SftOrigin = "model_draft_edited"

#: How a model marks the thinking it writes for a draft. It is ordinary output, asked for in the instructions.
_THINKING = re.compile(r"<thinking>(.*?)</thinking>", re.DOTALL | re.IGNORECASE)
_OPEN_THINKING = re.compile(r"<thinking>(.*)\Z", re.DOTALL | re.IGNORECASE)


#: Reasoning some local models print into their answer in their own tags. Nobody asked for it: it is dropped.
_OWN_REASONING = re.compile(r"<think>.*?(</think>|\Z)", re.DOTALL | re.IGNORECASE)


def without_reasoning(text: str) -> str:
    return _OWN_REASONING.sub("", text)


def split_thinking(text: str) -> tuple[str, str]:
    """``(thinking, reply)`` of a draft whose thinking stands between ``<thinking>`` tags."""
    parts = [part.strip() for part in _THINKING.findall(text)]
    rest = _THINKING.sub("", text)
    unfinished = _OPEN_THINKING.search(rest)
    if unfinished:  # cut off before the closing tag: what is there is thinking, not a reply
        parts.append(unfinished.group(1).strip())
        rest = rest[: unfinished.start()]
    return "\n\n".join(part for part in parts if part), rest.strip()


def with_thinking(thinking: str | None, reply: str) -> str:
    """An earlier turn the way a drafting model is shown it, in the form it is asked to write itself."""
    if not (thinking or "").strip():
        return reply
    return f"<thinking>\n{(thinking or '').strip()}\n</thinking>\n\n{reply}".rstrip()


def _signature(call: Any) -> str:
    name, arguments = (call["name"], call.get("arguments")) if isinstance(call, dict) else (call.name, call.arguments)
    return json.dumps([name, arguments or {}], sort_keys=True, ensure_ascii=False, default=str)


def _calls(calls: list[Any]) -> list[str]:
    return [_signature(call) for call in calls]


def payload(turn: SftTurn) -> dict[str, Any]:
    """A turn in the shape a draft is kept in: what it says, thinks and calls, without ids and results."""
    data: dict[str, Any] = {"content": turn.content, "tool_calls": [{"name": call.name, "arguments": call.arguments} for call in turn.tool_calls]}
    if turn.thinking is not None:
        data["thinking"] = turn.thinking
    return data


def same_reply(original: dict[str, Any], content: str, calls: list[SftToolCall]) -> bool:
    """Whether the reply is the draft's, word for word and call for call. Blanks around the text do not count."""
    return (original.get("content") or "").strip() == content.strip() and _calls(original.get("tool_calls") or []) == _calls(calls)


def same_thinking(original: dict[str, Any], thinking: str | None) -> bool:
    return (original.get("thinking") or "").strip() == (thinking or "").strip()


def label_accepted(turn: SftTurn, original: dict[str, Any], *, thinking_mode: bool) -> bool:
    """Label a turn that is taken over from a draft. Returns whether the author changed anything."""
    turn.origin = DRAFT if same_reply(original, turn.content, turn.tool_calls) else EDITED
    changed = turn.origin == EDITED
    if thinking_mode and turn.thinking is not None:
        if not (original.get("thinking") or "").strip():
            turn.thinking_origin = HUMAN  # the model wrote none: all of it is the author's
            changed = True
        elif same_thinking(original, turn.thinking):
            turn.thinking_origin = DRAFT
        else:
            turn.thinking_origin = EDITED
            changed = True
    return changed


def label_changed(before: SftTurn, after: SftTurn) -> None:
    """Label a turn after its author changed it. A person's text stays a person's; a model's draft becomes an edited draft."""
    if after.origin == DRAFT and not same_reply(payload(before), after.content, after.tool_calls):
        after.origin = EDITED
    if after.thinking is None:
        after.thinking_origin = None
    elif after.thinking_origin == DRAFT and not same_thinking(payload(before), after.thinking):
        after.thinking_origin = EDITED


def labels(turn: SftTurn) -> dict[str, Any]:
    return {"reply": turn.origin, "thinking": turn.thinking_origin}


def basis(turns: list[SftTurn]) -> str:
    """A hash of the conversation as a model is sent it. A draft answers one conversation and no other."""
    seen = [
        [turn.role, turn.content, turn.thinking, _calls(turn.tool_calls), turn.result.content if turn.result is not None else None]
        for turn in turns
    ]
    return hashlib.sha256(json.dumps(seen, ensure_ascii=False, separators=(",", ":")).encode("utf-8")).hexdigest()
