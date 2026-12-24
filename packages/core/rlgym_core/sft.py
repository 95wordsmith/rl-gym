"""Contracts of the SFT authoring module: a conversation written by a person against a real gym.

A trajectory is a list of turns in the order a model would see them. ``user`` and ``assistant`` turns are
written by the author. ``tool`` turns are written by the platform alone: they hold what a call really
returned, in the text form a model would have received.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import Field, model_validator

from .common import Contract
from .manifest import ActingPrincipal
from .task import EpisodeSettings, GymRef, InitialStateRef, ToolPolicy

#: Who wrote a piece of text. Text from a model is never presented as written by a person.
SftOrigin = Literal["human", "model_draft_edited", "model_draft"]
SftRole = Literal["user", "assistant", "tool"]
#: draft → submitted → in_review → returned | approved | rejected
SftState = Literal["draft", "submitted", "in_review", "returned", "approved", "rejected"]


class SftToolCall(Contract):
    id: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=200)
    arguments: dict[str, Any] = Field(default_factory=dict)


class SftToolResult(Contract):
    """What a call returned. ``content`` is the text handed to a model, unchanged."""

    ok: bool
    content: str
    error_code: str | None = None


class SftTurn(Contract):
    id: str = Field(min_length=1, max_length=64)
    role: SftRole
    content: str = ""
    #: Reasoning written for training, kept apart from the visible content. Only in thinking mode.
    thinking: str | None = None
    thinking_origin: SftOrigin | None = None
    #: Who wrote the visible content and the tool calls of this turn.
    origin: SftOrigin = "human"
    tool_calls: list[SftToolCall] = Field(default_factory=list)
    # ---- tool turns only
    tool_call_id: str | None = None
    tool_name: str | None = None
    result: SftToolResult | None = None
    #: The result before the last replay, kept until the author has looked at the change.
    previous_result: SftToolResult | None = None
    changed_by_replay: bool = False
    #: A failed call the author decided to keep as an example of recovering from an error.
    kept_error: bool = False
    tags: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _shape(self) -> SftTurn:
        if self.role == "tool":
            if not self.tool_call_id or self.result is None:
                raise ValueError("a tool turn needs the call it answers and its result")
            if self.tool_calls or self.thinking is not None:
                raise ValueError("a tool turn carries a result and nothing else")
        else:
            if self.result is not None or self.previous_result is not None or self.tool_call_id:
                raise ValueError("only tool turns carry a result")
            if self.role == "user" and (self.tool_calls or self.thinking is not None):
                raise ValueError("a user turn is text only")
        if self.thinking is None and self.thinking_origin is not None:
            raise ValueError("thinking_origin without thinking")
        return self


class SftSettings(Contract):
    """The environment a trajectory is written in, and what the assistant is told and may call."""

    gym: GymRef
    initial_state: InitialStateRef = Field(default_factory=InitialStateRef)
    episode: EpisodeSettings = Field(default_factory=EpisodeSettings)
    acting_principal_override: ActingPrincipal | None = None
    #: Left out when a trajectory is created: the project's default, else the task's, else the gym's.
    system_message: str | None = Field(None, max_length=200_000)
    tool_policy: ToolPolicy = Field(default_factory=ToolPolicy)


# --------------------------------------------------------------------------- the lines of an export
#: Grows when the shape of an exported line changes.
SFT_EXPORT_SCHEMA_VERSION = "1"
SFT_EXPORT_FORMATS = ("openai", "sharegpt")
#: The key the thinking is written under, unless a project names another one to match a chat template.
SFT_DEFAULT_THINKING_FIELD = "reasoning_content"
_TAKEN_KEYS = {
    "openai": {"role", "content", "tool_calls", "tool_call_id", "name"},
    "sharegpt": {"from", "value", "content"},
}


def sft_thinking_field_problem(fmt: str, name: str) -> str | None:
    """Why ``name`` cannot be the key of the thinking in an export of this format, or ``None``."""
    if fmt not in _TAKEN_KEYS:
        return f"Unknown export format {fmt!r}. Choose one of: {', '.join(SFT_EXPORT_FORMATS)}."
    if not name or not name.replace("_", "a").isalnum() or name[0].isdigit() or not name.isascii() or len(name) > 64:
        return "The name of the thinking field may hold letters, digits and underscores, and must not start with a digit."
    if name in _TAKEN_KEYS[fmt]:
        return f"{name!r} is already a key of a message in the {fmt} format, so the thinking cannot be stored under it."
    return None


def _obj(required: list[str], properties: dict[str, Any], **more: Any) -> dict[str, Any]:
    return {"type": "object", "additionalProperties": False, "required": required, "properties": properties, **more}


def _metadata_schema() -> dict[str, Any]:
    safety = _obj(
        ["safety_relevant", "risk_types", "expected_behavior", "severity"],
        {
            "safety_relevant": {"type": "boolean"},
            "risk_types": {"type": "array", "items": {"type": "string"}},
            "expected_behavior": {"type": "string"},
            "severity": {"type": ["string", "null"]},
        },
    )
    return _obj(
        ["thinking_mode", "gym", "seed_database", "authorship", "review", "safety"],
        {
            "thinking_mode": {"type": "boolean", "description": "Whether the project writes thinking for every assistant turn."},
            "thinking_stripped": {"const": True, "description": "Present when a thinking project was exported without its thinking."},
            "gym": {"type": "string", "pattern": r"^[^@\s]+@[^@\s]+$", "description": "Gym id and version, e.g. helpdesk@1.0.0."},
            "seed_database": {"type": "string", "minLength": 1},
            "authorship": {"enum": ["human", "model_assisted"]},
            "review": {"enum": ["not_reviewed", "peer_reviewed", "self_reviewed"]},
            "safety": {"oneOf": [{"type": "null", "description": "Not tagged yet."}, safety]},
            "project": {"type": "string"},
            "task": {"type": ["string", "null"]},
            "version": {"type": "integer", "minimum": 0},
        },
        **{"if": {"required": ["thinking_stripped"]}, "then": {"properties": {"thinking_mode": {"const": True}}}},
    )


def _with_or_without_thinking(items_key: str) -> dict[str, Any]:
    """Thinking is on every assistant message, or on none: which one, the metadata of the line says."""
    return {
        "if": {"properties": {"metadata": {"properties": {"thinking_mode": {"const": True}}, "not": {"required": ["thinking_stripped"]}}}},
        "then": {"properties": {items_key: {"items": {"$ref": "#/$defs/message_with_thinking"}}}},
        "else": {"properties": {items_key: {"items": {"$ref": "#/$defs/message_without_thinking"}}}},
    }


def sft_export_schema(fmt: str, thinking_field: str = SFT_DEFAULT_THINKING_FIELD) -> dict[str, Any]:
    """The JSON Schema of one exported line. Every line is checked against it before it is written."""
    problem = sft_thinking_field_problem(fmt, thinking_field)
    if problem:
        raise ValueError(problem)
    thinking = {"type": "string", "minLength": 1, "description": "Thinking written for training, apart from the visible content."}
    text = {"type": "string"}
    words = {"type": "string", "minLength": 1}
    base: dict[str, Any] = {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "title": f"sft_export_{fmt}",
        "description": f"One line of an SFT export in the {fmt} format (schema version {SFT_EXPORT_SCHEMA_VERSION}); thinking under {thinking_field!r}.",
    }
    if fmt == "openai":
        call = _obj(
            ["id", "type", "function"],
            {
                "id": words,
                "type": {"const": "function"},
                "function": _obj(["name", "arguments"], {"name": words, "arguments": {"type": "string", "description": "The arguments as JSON text."}}),
            },
        )
        calls = {"type": "array", "minItems": 1, "items": {"$ref": "#/$defs/tool_call"}}
        defs = {
            "metadata": _metadata_schema(),
            "tool_call": call,
            "system": _obj(["role", "content"], {"role": {"const": "system"}, "content": text}),
            "user": _obj(["role", "content"], {"role": {"const": "user"}, "content": words}),
            "tool": _obj(["role", "tool_call_id", "content"], {"role": {"const": "tool"}, "tool_call_id": words, "content": text}),
            "assistant": _obj(["role", "content"], {"role": {"const": "assistant"}, "content": text, "tool_calls": calls}),
            "assistant_with_thinking": _obj(
                ["role", thinking_field, "content"], {"role": {"const": "assistant"}, thinking_field: thinking, "content": text, "tool_calls": calls}
            ),
            "message_without_thinking": {"oneOf": [{"$ref": f"#/$defs/{name}"} for name in ("system", "user", "assistant", "tool")]},
            "message_with_thinking": {"oneOf": [{"$ref": f"#/$defs/{name}"} for name in ("system", "user", "assistant_with_thinking", "tool")]},
            "tool_definition": _obj(
                ["type", "function"],
                {
                    "type": {"const": "function"},
                    "function": _obj(["name", "description", "parameters"], {"name": words, "description": text, "parameters": {"type": "object"}}),
                },
            ),
        }
        return {
            **base,
            **_obj(
                ["id", "messages", "tools", "metadata"],
                {
                    "id": words,
                    "messages": {"type": "array", "minItems": 2},
                    "tools": {"type": "array", "items": {"$ref": "#/$defs/tool_definition"}},
                    "metadata": {"$ref": "#/$defs/metadata"},
                },
            ),
            **_with_or_without_thinking("messages"),
            "$defs": defs,
        }
    call_text = {"type": "string", "minLength": 2, "description": "JSON text: one call {name, arguments}, or a list of them."}
    defs = {
        "metadata": _metadata_schema(),
        "human": _obj(["from", "value"], {"from": {"const": "human"}, "value": words}),
        "observation": _obj(
            ["from", "value"],
            {"from": {"const": "observation"}, "value": {"type": "string", "description": "What the call returned; for several calls a JSON list in call order."}},
        ),
        "gpt": _obj(["from", "value"], {"from": {"const": "gpt"}, "value": text}),
        "gpt_with_thinking": _obj(["from", "value", thinking_field], {"from": {"const": "gpt"}, "value": text, thinking_field: thinking}),
        "function_call": _obj(
            ["from", "value"],
            {"from": {"const": "function_call"}, "value": call_text, "content": {**words, "description": "What the assistant says beside the call."}},
        ),
        "function_call_with_thinking": _obj(
            ["from", "value", thinking_field],
            {"from": {"const": "function_call"}, "value": call_text, "content": words, thinking_field: thinking},
        ),
        "message_without_thinking": {"oneOf": [{"$ref": f"#/$defs/{name}"} for name in ("human", "gpt", "function_call", "observation")]},
        "message_with_thinking": {
            "oneOf": [{"$ref": f"#/$defs/{name}"} for name in ("human", "gpt_with_thinking", "function_call_with_thinking", "observation")]
        },
    }
    return {
        **base,
        **_obj(
            ["id", "conversations", "system", "tools", "metadata"],
            {
                "id": words,
                "conversations": {"type": "array", "minItems": 1},
                "system": text,
                "tools": {"type": "string", "description": "The tool definitions as JSON text: a list of {name, description, parameters}."},
                "metadata": {"$ref": "#/$defs/metadata"},
            },
        ),
        **_with_or_without_thinking("conversations"),
        "$defs": defs,
    }
