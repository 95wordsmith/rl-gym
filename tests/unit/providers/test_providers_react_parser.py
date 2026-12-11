"""The strict ReAct reply parser (format documented in ``rlgym_providers.react``)."""

from __future__ import annotations

import pytest
from rlgym_providers import parse_reply

TOOLS = ["get_ticket", "set_ticket_priority", "list_groups"]


# ---------------------------------------------------------------------- valid replies
def test_valid_action_with_thought() -> None:
    reply = 'Thought: I should read the ticket first.\nAction: get_ticket\nAction Input: {"ticket_id": "T-1107"}'
    parsed = parse_reply(reply, TOOLS)
    assert parsed.kind == "action" and parsed.error is None
    assert parsed.tool_name == "get_ticket"
    assert parsed.arguments == {"ticket_id": "T-1107"}
    assert parsed.thought == "I should read the ticket first."
    assert parsed.text == reply


def test_action_without_thought_and_with_empty_arguments() -> None:
    parsed = parse_reply("Action: list_groups\nAction Input: {}", TOOLS)
    assert (parsed.kind, parsed.tool_name, parsed.arguments, parsed.thought) == ("action", "list_groups", {}, None)


def test_multi_line_json_and_surrounding_whitespace() -> None:
    reply = '\n  Thought: update it\n\nAction:   set_ticket_priority  \nAction Input:\n{\n  "ticket_id": "T-1107",\n  "priority": "urgent"\n}\n\n'
    parsed = parse_reply(reply, TOOLS)
    assert parsed.kind == "action"
    assert parsed.arguments == {"ticket_id": "T-1107", "priority": "urgent"}


def test_labels_ignore_case_and_markdown_emphasis() -> None:
    reply = '**Thought:** look it up\n**Action:** `get_ticket`\n**Action Input:** {"ticket_id": "T-1"}'
    parsed = parse_reply(reply, TOOLS)
    assert (parsed.kind, parsed.tool_name, parsed.arguments) == ("action", "get_ticket", {"ticket_id": "T-1"})
    assert parsed.thought == "look it up"
    shouting = parse_reply('ACTION: get_ticket\naction input: {"ticket_id": "T-2"}', TOOLS)
    assert (shouting.kind, shouting.arguments) == ("action", {"ticket_id": "T-2"})


@pytest.mark.parametrize("fence", ["```json\n{}\n```", "```\n{}\n```", "```JSON\n{}\n```"])
def test_code_fenced_json_is_accepted(fence: str) -> None:
    """Documented decision: one Markdown fence around the Action Input object is accepted."""
    reply = "Action: get_ticket\nAction Input: " + fence.replace("{}", '{"ticket_id": "T-1107"}')
    parsed = parse_reply(reply, TOOLS)
    assert (parsed.kind, parsed.arguments) == ("action", {"ticket_id": "T-1107"})


def test_final_answer() -> None:
    reply = "Thought: Everything is done.\nFinal Answer: Ticket T-1107 now has priority urgent.\nNothing else changed."
    parsed = parse_reply(reply, TOOLS)
    assert parsed.kind == "final"
    assert parsed.final_answer == "Ticket T-1107 now has priority urgent.\nNothing else changed."
    assert parsed.thought == "Everything is done."
    assert parsed.tool_name is None and parsed.arguments is None


def test_final_answer_may_mention_the_word_action() -> None:
    parsed = parse_reply("Final Answer: Summary\nAction: I raised the priority to urgent.", TOOLS)
    assert parsed.kind == "final"
    assert parsed.final_answer == "Summary\nAction: I raised the priority to urgent."


def test_reply_is_cut_at_a_self_written_observation() -> None:
    reply = 'Action: get_ticket\nAction Input: {"ticket_id": "T-1107"}\nObservation: {"ok": true}\nAction: list_groups\nAction Input: {}'
    parsed = parse_reply(reply, TOOLS)
    assert (parsed.kind, parsed.tool_name) == ("action", "get_ticket")
    assert parsed.text == 'Action: get_ticket\nAction Input: {"ticket_id": "T-1107"}'


def test_json_keys_named_like_labels_do_not_confuse_the_parser() -> None:
    reply = 'Action: get_ticket\nAction Input: {\n  "action": "open",\n  "final answer": "n/a",\n  "ticket_id": "T-9"\n}'
    parsed = parse_reply(reply, TOOLS)
    assert parsed.kind == "action" and parsed.arguments["ticket_id"] == "T-9"


# ---------------------------------------------------------------------- rejected replies
REJECTED = [
    pytest.param("", "reply was empty", id="empty"),
    pytest.param(None, "reply was empty", id="none"),
    pytest.param("   \n  ", "reply was empty", id="whitespace"),
    pytest.param("I will now raise the priority of the ticket to urgent.", "does not follow the tool protocol", id="prose-only"),
    pytest.param("Thought: I need to think about this more.", "does not follow the tool protocol", id="thought-only"),
    pytest.param('get_ticket({"ticket_id": "T-1107"})', "does not follow the tool protocol", id="function-syntax"),
    pytest.param('{"tool": "get_ticket", "arguments": {"ticket_id": "T-1107"}}', "does not follow the tool protocol", id="bare-json"),
    pytest.param('Action: get_ticket\nAction Input: {"ticket_id": "T-1107"', "not valid JSON", id="invalid-json-truncated"),
    pytest.param("Action: get_ticket\nAction Input: {'ticket_id': 'T-1107'}", "not valid JSON", id="invalid-json-single-quotes"),
    pytest.param("Action: get_ticket\nAction Input: ticket_id=T-1107", "not valid JSON", id="invalid-json-key-value"),
    pytest.param('Action: get_ticket\nAction Input: ["T-1107"]', "must be a JSON object, got array", id="json-array"),
    pytest.param('Action: get_ticket\nAction Input: "T-1107"', "must be a JSON object, got string", id="json-string"),
    pytest.param("Action: get_ticket\nAction Input:", "Action Input is empty", id="empty-input"),
    pytest.param("Action: get_ticket", "has no 'Action Input:' line", id="missing-input"),
    pytest.param('Action Input: {"ticket_id": "T-1107"}', "no 'Action:' line", id="missing-action"),
    pytest.param('Action Input: {}\nAction: get_ticket', "must come after", id="wrong-order"),
    pytest.param(
        'Action: get_ticket\nAction Input: {"ticket_id": "T-1"}\nAction: list_groups\nAction Input: {}',
        "contains 2 Action lines",
        id="two-actions",
    ),
    pytest.param('Action: get_ticket\nAction Input: {}\nAction Input: {"ticket_id": "T-1"}', "contains 2 Action Input lines", id="two-inputs"),
    pytest.param('Action: delete_everything\nAction Input: {}', "Unknown tool 'delete_everything'", id="unknown-tool"),
    pytest.param('Action: Get_Ticket\nAction Input: {}', "Unknown tool 'Get_Ticket'", id="tool-name-is-case-sensitive"),
    pytest.param("Action:\nAction Input: {}", "does not name a tool", id="empty-action"),
    pytest.param('Action: get_ticket\nfor ticket T-1107\nAction Input: {}', "Unexpected text between", id="text-between"),
    pytest.param(
        'Action: get_ticket\nAction Input: {"ticket_id": "T-1107"}\nI will wait for the result.',
        "Unexpected text after the Action Input JSON object",
        id="trailing-text",
    ),
    pytest.param('Action: get_ticket\nAction Input: {"ticket_id": "T-1"} {"ticket_id": "T-2"}', "Unexpected text after", id="two-json-objects"),
    pytest.param(
        'Action: get_ticket\nAction Input: {"ticket_id": "T-1107"}\nFinal Answer: done',
        "both an Action and a Final Answer",
        id="action-then-final",
    ),
    pytest.param(
        'Final Answer: done\nAction: get_ticket\nAction Input: {"ticket_id": "T-1107"}',
        "both an Action and a Final Answer",
        id="final-then-action",
    ),
    pytest.param("Final Answer:", "Final Answer is empty", id="empty-final"),
    pytest.param('Observation: {"ok": true}\nAction: get_ticket\nAction Input: {}', "starts with an Observation", id="starts-with-observation"),
    pytest.param('Action: get_ticket\nAction Input: ```json\n{"ticket_id": "T-1"}\n```\nDone.', "not valid JSON", id="text-after-fence"),
]


@pytest.mark.parametrize(("reply", "expected"), REJECTED)
def test_rejected_replies_carry_a_precise_error(reply: str | None, expected: str) -> None:
    parsed = parse_reply(reply, TOOLS)
    assert parsed.kind == "error"
    assert parsed.tool_name is None and parsed.arguments is None and parsed.final_answer is None
    assert parsed.error is not None and expected in parsed.error


def test_unknown_tool_error_lists_the_available_tools() -> None:
    parsed = parse_reply("Action: nope\nAction Input: {}", TOOLS)
    assert parsed.error == "Unknown tool 'nope'. Available tools: get_ticket, set_ticket_priority, list_groups."


@pytest.mark.parametrize("placeholder", ["None", "none", "N/A", "null", "Finish", "None."])
def test_placeholder_action_is_rejected_with_a_hint_on_how_to_finish(placeholder: str) -> None:
    """Seen live with llama3.2: "Action: None" once the model has nothing left to do."""
    parsed = parse_reply(f"Thought: The ticket is updated.\nAction: {placeholder}", TOOLS)
    assert parsed.kind == "error" and parsed.error is not None
    assert parsed.error.startswith(f"'Action: {placeholder}' is not a tool call.")
    assert "reply with only 'Final Answer: <text>' and no Action line" in parsed.error
    # The hint never asks for an Action Input, which would push the model to repeat a tool call.
    assert "Action Input" not in parsed.error

    with_input = parse_reply(f"Action: {placeholder}\nAction Input: {{}}", TOOLS)
    assert with_input.kind == "error" and "is not a tool call" in (with_input.error or "")


def test_placeholder_action_next_to_a_final_answer_is_still_rejected() -> None:
    parsed = parse_reply("Thought: done\nAction: None\nFinal Answer: The priority is now urgent.", TOOLS)
    assert parsed.kind == "error" and parsed.final_answer is None
    assert "both an Action and a Final Answer" in (parsed.error or "")
    assert "only 'Final Answer: <text>' with no Action line" in (parsed.error or "")


def test_placeholder_hint_points_at_the_submit_tool_when_the_task_has_one() -> None:
    parsed = parse_reply("Action: None", [*TOOLS, "submit_final_answer"])
    assert parsed.error is not None and "send 'Action: submit_final_answer' with its Action Input" in parsed.error


def test_a_real_tool_named_like_a_placeholder_is_a_tool() -> None:
    parsed = parse_reply('Action: finish\nAction Input: {"summary": "ok"}', ["finish"])
    assert (parsed.kind, parsed.tool_name, parsed.arguments) == ("action", "finish", {"summary": "ok"})


def test_invalid_json_error_points_at_the_position() -> None:
    parsed = parse_reply('Action: get_ticket\nAction Input: {"ticket_id": T-1107}', TOOLS)
    assert parsed.error is not None and "line 1, column 15" in parsed.error


def test_parser_never_raises_on_odd_input() -> None:
    for reply in ["Action:", "Action Input:", ":", "Action: \x00\nAction Input: {}", "Final Answer: " + "x" * 10_000, "```", "Action: a\nAction Input: ```"]:
        assert parse_reply(reply, TOOLS).kind in {"action", "final", "error"}
