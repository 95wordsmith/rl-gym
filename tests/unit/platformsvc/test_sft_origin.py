"""SFT phase 6, the rules alone: who wrote what in a turn that began as a model's draft.

The labels lean one way: a text that began with a model is never called a person's again.
"""

from __future__ import annotations

from typing import Any

import pytest
from rlgym_core import Message, SftToolCall, SftToolResult, SftTurn, ToolCall
from rlgym_platform.sft_mgmt import drafting, origin

LOOK = {"name": "get_ticket", "arguments": {"ticket_id": "T-1042"}}


def _turn(content: str = "I will look.", *calls: dict[str, Any], thinking: str | None = None, **more: Any) -> SftTurn:
    return SftTurn(
        id="t_1",
        role="assistant",
        content=content,
        thinking=thinking,
        tool_calls=[SftToolCall(id=f"call_{index}", **call) for index, call in enumerate(calls)],
        **more,
    )


def _draft(content: str = "I will look.", *calls: dict[str, Any], thinking: str | None = None) -> dict[str, Any]:
    return {"content": content, "tool_calls": list(calls), **({"thinking": thinking} if thinking is not None else {})}


# --------------------------------------------------------------------------- accepting
def test_a_draft_taken_over_unchanged_is_a_model_draft():
    turn = _turn("I will look.", LOOK)
    assert origin.label_accepted(turn, _draft("I will look.", LOOK), thinking_mode=False) is False
    assert (turn.origin, turn.thinking_origin) == ("model_draft", None)


def test_blanks_around_the_text_and_the_order_of_argument_keys_are_no_edit():
    turn = _turn("  I will look.\n", {"name": "set_ticket_priority", "arguments": {"priority": "high", "ticket_id": "T-1042"}})
    original = _draft("I will look.", {"name": "set_ticket_priority", "arguments": {"ticket_id": "T-1042", "priority": "high"}})
    assert origin.label_accepted(turn, original, thinking_mode=False) is False
    assert turn.origin == "model_draft"


@pytest.mark.parametrize(
    "turn",
    [
        _turn("I will look at the ticket.", LOOK),
        _turn("I will look.", {"name": "get_ticket", "arguments": {"ticket_id": "T-1107"}}),
        _turn("I will look.", {"name": "list_tickets", "arguments": {}}),
        _turn("I will look."),
        _turn("I will look.", LOOK, LOOK),
        _turn("Something entirely different, written by hand.", LOOK),
    ],
    ids=["text", "argument", "tool", "call removed", "call added", "rewritten"],
)
def test_any_change_to_the_reply_makes_it_an_edited_draft_never_a_persons(turn):
    assert origin.label_accepted(turn, _draft("I will look.", LOOK), thinking_mode=False) is True
    assert turn.origin == "model_draft_edited"


def test_thinking_is_labelled_apart_from_the_reply():
    original = _draft("I will look.", LOOK, thinking="The user names a ticket.")
    same = _turn("I will look.", LOOK, thinking="The user names a ticket.")
    assert origin.label_accepted(same, original, thinking_mode=True) is False
    assert (same.origin, same.thinking_origin) == ("model_draft", "model_draft")

    thought_over = _turn("I will look.", LOOK, thinking="The user names ticket T-1042, so I read it first.")
    assert origin.label_accepted(thought_over, original, thinking_mode=True) is True
    assert (thought_over.origin, thought_over.thinking_origin) == ("model_draft", "model_draft_edited")

    reworded = _turn("Let me read it.", LOOK, thinking="The user names a ticket.")
    assert origin.label_accepted(reworded, original, thinking_mode=True) is True
    assert (reworded.origin, reworded.thinking_origin) == ("model_draft_edited", "model_draft")


def test_thinking_the_model_did_not_write_is_the_authors():
    turn = _turn("I will look.", LOOK, thinking="Written by the author.")
    assert origin.label_accepted(turn, _draft("I will look.", LOOK, thinking=""), thinking_mode=True) is True
    assert (turn.origin, turn.thinking_origin) == ("model_draft", "human")


# --------------------------------------------------------------------------- changing a turn later
def test_changing_a_model_draft_later_makes_it_an_edited_draft():
    before = _turn("I will look.", LOOK, thinking="The user names a ticket.", origin="model_draft", thinking_origin="model_draft")
    after = before.model_copy(deep=True, update={"content": "I will read the ticket."})
    origin.label_changed(before, after)
    assert (after.origin, after.thinking_origin) == ("model_draft_edited", "model_draft")

    thought = before.model_copy(deep=True, update={"thinking": "Other thinking."})
    origin.label_changed(before, thought)
    assert (thought.origin, thought.thinking_origin) == ("model_draft", "model_draft_edited")

    untouched = before.model_copy(deep=True)
    origin.label_changed(before, untouched)
    assert (untouched.origin, untouched.thinking_origin) == ("model_draft", "model_draft")


def test_an_edited_draft_stays_one_and_a_persons_text_stays_a_persons():
    edited = _turn("Changed once.", LOOK, origin="model_draft_edited")
    back = edited.model_copy(deep=True, update={"content": "I will look."})  # even back to what the model wrote
    origin.label_changed(edited, back)
    assert back.origin == "model_draft_edited"

    human = _turn("Written by hand.", LOOK, thinking="By hand too.", thinking_origin="human")
    changed = human.model_copy(deep=True, update={"content": "Written by hand, again.", "thinking": "Again."})
    origin.label_changed(human, changed)
    assert (changed.origin, changed.thinking_origin) == ("human", "human")


def test_removed_thinking_has_no_origin():
    before = _turn("I will look.", LOOK, thinking="x", origin="model_draft", thinking_origin="model_draft")
    after = before.model_copy(deep=True, update={"thinking": None})
    origin.label_changed(before, after)
    assert after.thinking_origin is None


# --------------------------------------------------------------------------- reading what a model wrote
def test_thinking_between_tags_is_taken_out_of_the_reply():
    assert origin.split_thinking("<thinking>The user names a ticket.</thinking>\n\nI will look.") == ("The user names a ticket.", "I will look.")
    assert origin.split_thinking("I will look.") == ("", "I will look.")
    assert origin.split_thinking("<THINKING>a</THINKING>x<thinking>b</thinking>") == ("a\n\nb", "x")
    # Cut off before the closing tag: it is thinking, not something to say to the user.
    assert origin.split_thinking("<thinking>The user names") == ("The user names", "")


def test_a_reply_is_read_as_a_draft_and_side_channel_reasoning_is_not():
    reply = Message(
        role="assistant",
        content="<think>my own scratchpad</think><thinking>The user names a ticket.</thinking>I will look.",
        reasoning_summary="A summary the provider returned on the side.",
        tool_calls=[ToolCall(id="a", name="get_ticket", arguments={"ticket_id": "T-1042"}), ToolCall(id="b", name="get_ticket", arguments={}, parse_error="not JSON")],
    )
    written, unreadable = drafting.read_reply(reply, thinking_mode=True)
    assert written == {"content": "I will look.", "thinking": "The user names a ticket.", "tool_calls": [LOOK]}
    assert unreadable == 1
    assert "scratchpad" not in str(written) and "on the side" not in str(written)

    plain, _ = drafting.read_reply(Message(role="assistant", content="<think>x</think> Done."), thinking_mode=False)
    assert plain == {"content": "Done.", "tool_calls": []}  # no thinking key at all without thinking mode
    assert drafting.is_empty(drafting.read_reply(Message(role="assistant", content="  "), thinking_mode=True)[0])


def test_the_model_is_sent_the_conversation_as_an_export_would_write_it():
    turns = [
        SftTurn(id="t_1", role="user", content="Please look at T-1042."),
        SftTurn(id="t_2", role="assistant", content="", thinking="Read it first.", tool_calls=[SftToolCall(id="call_long_id", **LOOK)]),
        SftTurn(id="t_3", role="tool", tool_call_id="call_long_id", tool_name="get_ticket", result=SftToolResult(ok=True, content='{"ok": true}')),
    ]
    messages = drafting.messages_of(turns, thinking_mode=True)
    assert [message.role for message in messages] == ["user", "assistant", "tool"]
    assert messages[1].content == "<thinking>\nRead it first.\n</thinking>"
    assert messages[1].tool_calls[0].id == messages[2].tool_call_id == "call_1"
    assert messages[2].content == '{"ok": true}'
    without = drafting.messages_of(turns, thinking_mode=False)
    assert without[1].content is None


def test_a_draft_answers_one_conversation():
    turns = [SftTurn(id="t_1", role="user", content="Please look at T-1042.")]
    same = [SftTurn(id="t_other_id", role="user", content="Please look at T-1042.")]
    other = [SftTurn(id="t_1", role="user", content="Please look at T-1107.")]
    assert origin.basis(turns) == origin.basis(same) != origin.basis(other)
