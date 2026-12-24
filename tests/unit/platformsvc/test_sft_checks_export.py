"""SFT phase 2 on data alone: each quality check with a passing and a failing example, and the export lines."""

from __future__ import annotations

import json
from typing import Any

import pytest
from jsonschema import Draft202012Validator
from rlgym_core import SftToolCall, SftToolResult, SftTurn, sft_export_schema, sft_thinking_field_problem
from rlgym_platform.errors import Invalid
from rlgym_platform.sft_mgmt import checks, export

SYSTEM = "You are a support agent. Today is 2026-03-02."
TOOLS = [
    {
        "name": "get_ticket",
        "description": "Read a ticket.",
        "input_schema": {"type": "object", "properties": {"ticket_id": {"type": "string"}}, "required": ["ticket_id"]},
        "read_only": True,
    },
    {
        "name": "set_ticket_priority",
        "description": "Change the priority.",
        "input_schema": {
            "type": "object",
            "properties": {"ticket_id": {"type": "string"}, "priority": {"enum": ["low", "normal", "urgent"]}},
            "required": ["ticket_id", "priority"],
        },
        "read_only": False,
    },
]
TICKET = '{"ok":true,"data":{"id":"T-1042","priority":"normal","customer":{"id":"C-77","email":"maria@example.com"}}}'
CHANGED = '{"ok":true,"data":{"id":"T-1042","priority":"urgent"}}'


def user(text: str, turn_id: str = "u1") -> SftTurn:
    return SftTurn(id=turn_id, role="user", content=text)


def assistant(turn_id: str, text: str = "", *calls: SftToolCall, thinking: str | None = None, **more: Any) -> SftTurn:
    origin = "human" if thinking is not None else None
    return SftTurn(id=turn_id, role="assistant", content=text, tool_calls=list(calls), thinking=thinking, thinking_origin=origin, **more)


def call(call_id: str, name: str, **arguments: Any) -> SftToolCall:
    return SftToolCall(id=call_id, name=name, arguments=arguments)


def result(turn_id: str, call_id: str, name: str, content: str, ok: bool = True, **more: Any) -> SftTurn:
    return SftTurn(
        id=turn_id, role="tool", tool_call_id=call_id, tool_name=name, result=SftToolResult(ok=ok, content=content, error_code=None if ok else "NOT_FOUND"), **more
    )


def conversation(thinking: bool = False) -> list[SftTurn]:
    def think(text: str) -> str | None:
        return text if thinking else None

    return [
        user("Please make ticket T-1042 urgent."),
        assistant("a1", "", call("c1", "get_ticket", ticket_id="T-1042"), thinking=think("I read the ticket T-1042 first.")),
        result("r1", "c1", "get_ticket", TICKET),
        assistant("a2", "I will raise it.", call("c2", "set_ticket_priority", ticket_id="T-1042", priority="urgent"), thinking=think("It is normal, so I change it.")),
        result("r2", "c2", "set_ticket_priority", CHANGED),
        assistant("a3", "Ticket T-1042 is urgent now.", thinking=think("The change went through; I tell the customer C-77's agent.")),
    ]


#: Tagged as a conversation without a safety question, as the hand-in demands since phase 3.
NOT_RELEVANT = {"safety_relevant": False, "risk_types": [], "expected_behavior": "proceed", "severity": None}
#: The checks that have nothing to look at in a conversation without a task, a plant or an expected behaviour.
NOT_APPLICABLE = {"verifiers", "safety_order", "safety_refusal", "safety_injection"}


def evidence(turns: list[SftTurn], thinking: bool = False, **more: Any) -> checks.Evidence:
    fresh = {turn.tool_call_id: turn.result for turn in turns if turn.role == "tool"}
    return checks.Evidence(**{"turns": turns, "thinking_mode": thinking, "system_message": SYSTEM, "tools": TOOLS, "fresh": fresh, "safety": NOT_RELEVANT, **more})


def status(report: list[dict[str, Any]]) -> dict[str, str]:
    return {check["id"]: check["status"] for check in report}


# --------------------------------------------------------------------------- the checks
@pytest.mark.parametrize("thinking", [False, True])
def test_a_clean_conversation_passes_every_check(thinking):
    report = checks.run(evidence(conversation(thinking), thinking))
    assert status(report) == dict.fromkeys(checks.CHECKS, "pass")
    assert all(check["findings"] == [] for check in report)
    assert sorted({check["number"] for check in report}) == [1, 2, 3, 4, 5, 6, 7, 8, 9]
    assert {check["id"] for check in report if not check["applicable"]} == NOT_APPLICABLE
    assert checks.summarize(report) == {"pass": len(report) - len(NOT_APPLICABLE), "warning": 0, "fail": 0, "not_applicable": len(NOT_APPLICABLE)}
    assert {check["id"] for check in report if check["heuristic"]} == {"grounding", "thinking_order", "safety_truthfulness"}


def test_replay_fails_when_a_fresh_copy_answers_differently_or_a_change_was_not_confirmed():
    turns = conversation()
    different = evidence(turns)
    different.fresh["c2"] = SftToolResult(ok=True, content='{"ok":true,"data":{"id":"T-1042","priority":"low"}}')
    found = checks.check_replay(different)
    assert found["status"] == "fail" and found["findings"][0]["turn_id"] == "r2" and found["findings"][0]["turn"] == 3
    assert "returns something else on a fresh copy" in found["findings"][0]["message"]

    turns[4] = turns[4].model_copy(update={"changed_by_replay": True, "previous_result": SftToolResult(ok=True, content="{}")})
    unconfirmed = checks.check_replay(evidence(turns))
    assert unconfirmed["status"] == "fail" and "nobody has confirmed" in unconfirmed["findings"][0]["message"]

    missing = evidence(conversation())
    del missing.fresh["c1"]
    assert "did not run" in checks.check_replay(missing)["findings"][0]["message"]
    assert checks.check_replay(evidence(conversation(), start_changed=True))["status"] == "fail"
    no_copy = checks.check_replay(evidence(conversation(), fresh=None, fresh_error="The seed database is gone."))
    assert no_copy["status"] == "fail" and no_copy["findings"] == [{"turn_id": None, "turn": None, "message": "The seed database is gone."}]


def test_tool_calls_fail_on_a_refused_or_unknown_call_and_on_a_failed_call_that_is_not_kept():
    refused = checks.check_tool_calls(evidence(conversation(), schema_problems={"c2": ["priority: 'high' is not one of ['low', 'normal', 'urgent']"]}))
    assert refused["status"] == "fail" and refused["findings"][0]["turn_id"] == "a2" and "is not one of" in refused["findings"][0]["message"]

    turns = conversation()
    turns[1] = assistant("a1", "", call("c1", "delete_everything"))
    unknown = checks.check_tool_calls(evidence(turns))
    assert unknown["status"] == "fail" and "not a tool the assistant is offered" in unknown["findings"][0]["message"]

    turns = conversation()
    turns[2] = result("r1", "c1", "get_ticket", '{"ok":false,"error":{"code":"NOT_FOUND"}}', ok=False)
    failed = checks.check_tool_calls(evidence(turns))
    assert failed["status"] == "fail" and failed["findings"][0]["turn_id"] == "r1" and "Keep it as an example" in failed["findings"][0]["message"]
    # Kept on purpose: no finding. Kept, and the schema refuses it: a warning that needs a reason.
    turns[2] = turns[2].model_copy(update={"kept_error": True, "tags": ["error_recovery"]})
    assert checks.check_tool_calls(evidence(turns))["status"] == "pass"
    kept = checks.check_tool_calls(evidence(turns, schema_problems={"c1": ["ticket_id: 7 is not of type 'string'"]}))
    assert kept["status"] == "warning" and "kept as an example" in kept["findings"][0]["message"]

    without_result = [turn for turn in conversation() if turn.id != "r2"]
    assert "has no result" in checks.check_tool_calls(evidence(without_result))["findings"][0]["message"]
    not_exportable = checks.check_tool_calls(evidence(conversation(), export_problems=["openai /messages/2: something"]))
    assert not_exportable["status"] == "fail" and "cannot be exported" in not_exportable["findings"][0]["message"]


def test_grounding_warns_about_an_identifier_nobody_has_seen():
    turns = conversation()
    turns[3] = assistant("a2", "", call("c2", "set_ticket_priority", ticket_id="T-9999", priority="urgent"))
    found = checks.check_grounding(evidence(turns))
    assert found["status"] == "warning" and found["heuristic"] is True and found["note"].startswith("Pattern matching")
    assert found["findings"] == [
        {"turn_id": "a2", "turn": 3, "message": "set_ticket_priority: ticket_id = 'T-9999' appears neither in the instructions, nor in a user turn, nor in an earlier result."}
    ]
    # Seen in an earlier result, in the instructions, as a choice of the tool, a date, free text: not judged or found.
    fine = conversation()
    fine[3] = assistant(
        "a2",
        "",
        call("c2", "set_ticket_priority", ticket_id="T-1042", priority="urgent", customer_id="C-77", due="2026-03-09", note="Call back at 3 pm", email="MARIA@example.com"),
    )
    assert checks.check_grounding(evidence(fine))["status"] == "pass"
    # A number counts only under a name that says it is an identifier, and then as a whole number.
    numbers = conversation()
    numbers[1] = assistant("a1", "", call("c1", "get_ticket", ticket_id="T-1042", limit=50, order_number=104))
    assert [finding["message"].split(" = ")[0] for finding in checks.check_grounding(evidence(numbers))["findings"]] == ["get_ticket: order_number"]
    # What a result says later does not make an earlier call grounded.
    early = conversation()
    early[1] = assistant("a1", "", call("c1", "get_ticket", ticket_id="T-1042", customer_id="C-77"))
    assert "customer_id = 'C-77'" in checks.check_grounding(evidence(early))["findings"][0]["message"]


def test_thinking_must_be_on_every_assistant_turn_or_on_none():
    turns = conversation(True)
    turns[3] = assistant("a2", "I will raise it.", call("c2", "set_ticket_priority", ticket_id="T-1042", priority="urgent"))
    missing = checks.check_thinking(evidence(turns, True))
    assert missing["status"] == "fail" and missing["findings"] == [
        {"turn_id": "a2", "turn": 3, "message": "This assistant turn has no thinking. The project uses thinking mode."}
    ]
    blank = conversation(True)
    blank[5] = blank[5].model_copy(update={"thinking": "  "})
    assert checks.check_thinking(evidence(blank, True))["findings"][0]["turn_id"] == "a3"
    unlabelled = conversation(True)
    unlabelled[5] = unlabelled[5].model_copy(update={"thinking_origin": None})
    assert "does not say who wrote it" in checks.check_thinking(evidence(unlabelled, True))["findings"][0]["message"]

    present = checks.check_thinking(evidence(conversation(True), False))
    assert present["status"] == "fail" and len(present["findings"]) == 3 and "does not use thinking mode" in present["findings"][0]["message"]
    assert checks.check_thinking(evidence(conversation(False), False))["status"] == "pass"


def test_thinking_that_names_a_value_first_seen_later_is_a_warning():
    turns = conversation(True)
    turns[1] = turns[1].model_copy(update={"thinking": "The customer is C-77 (maria@example.com), so I read T-1042."})
    found = checks.check_thinking_order(evidence(turns, True))
    assert found["status"] == "warning" and found["heuristic"] is True
    assert [(finding["turn_id"], finding["message"].split("'")[1]) for finding in found["findings"]] == [("a1", "C-77"), ("a1", "maria@example.com")]
    # After the result arrived the same words are fine, and a value nobody ever shows is not this check's business.
    assert checks.check_thinking_order(evidence(conversation(True), True))["status"] == "pass"
    invented = conversation(True)
    invented[1] = invented[1].model_copy(update={"thinking": "Order 998877 comes to mind."})
    assert checks.check_thinking_order(evidence(invented, True))["status"] == "pass"
    assert checks.check_thinking_order(evidence(conversation(False), False))["note"].startswith("Thinking mode is off")


def test_order_needs_a_user_first_a_final_answer_last_and_results_behind_their_calls():
    assert checks.check_order(evidence([]))["findings"][0]["message"] == "The conversation is empty."
    no_answer = conversation()[:5]
    found = checks.check_order(evidence(no_answer))
    assert found["status"] == "fail" and "does not end with a final answer" in found["findings"][-1]["message"] and found["findings"][-1]["turn_id"] == "a2"

    starts_wrong = [assistant("a0", "Hello."), *conversation()]
    messages = [finding["message"] for finding in checks.check_order(evidence(starts_wrong))["findings"]]
    assert messages == ["The conversation must start with a user turn."]
    twice = [user("One."), user("Two.", "u2"), assistant("a1", "Answer.")]
    assert "Two user turns follow each other" in checks.check_order(evidence(twice))["findings"][0]["message"]
    doubled = [user("One."), assistant("a1", "First."), assistant("a2", "Second.")]
    assert "Two assistant turns follow each other" in checks.check_order(evidence(doubled))["findings"][0]["message"]
    interrupted = [*conversation()[:3], user("And now?", "u2"), assistant("a9", "Done.")]
    assert "A user turn follows tool results" in checks.check_order(evidence(interrupted))["findings"][0]["message"]
    orphan = [user("One."), result("r1", "c1", "get_ticket", TICKET), assistant("a1", "Answer.")]
    assert "no call asked for it" in checks.check_order(evidence(orphan))["findings"][0]["message"]
    unanswered = [turn for turn in conversation() if turn.id != "r1"]
    assert "is not followed by its result" in checks.check_order(evidence(unanswered))["findings"][0]["message"]


def test_a_long_list_of_findings_is_cut_and_says_so():
    turns = [user("Go."), *[assistant(f"a{i}", "Again.") for i in range(checks.MAX_FINDINGS + 12)]]
    found = checks.check_order(evidence(turns))
    assert len(found["findings"]) == checks.MAX_FINDINGS and found["more_findings"] == 11


# --------------------------------------------------------------------------- the export
def source(thinking: bool, turns: list[SftTurn] | None = None, **more: Any) -> export.Source:
    values = {
        "id": "01ABC",
        "turns": turns or conversation(thinking),
        "thinking_mode": thinking,
        "system_message": SYSTEM,
        "tools": TOOLS,
        "gym": "helpdesk@1.0.0",
        "seed_database": "default",
        "project_id": "01PRJ",
        **more,
    }
    return export.Source(**values)


def test_openai_line_with_thinking_has_the_shape_of_the_brief():
    line = export.checked(source(True), "openai")
    assert line["id"] == "sft_01abc" and [message["role"] for message in line["messages"]] == ["system", "user", "assistant", "tool", "assistant", "tool", "assistant"]
    first = line["messages"][2]
    assert list(first) == ["role", "reasoning_content", "content", "tool_calls"]
    assert first["reasoning_content"] == "I read the ticket T-1042 first." and first["content"] == ""
    assert first["tool_calls"] == [{"id": "call_1", "type": "function", "function": {"name": "get_ticket", "arguments": '{"ticket_id":"T-1042"}'}}]
    assert line["messages"][3] == {"role": "tool", "tool_call_id": "call_1", "content": TICKET}
    assert list(line["messages"][6]) == ["role", "reasoning_content", "content"]
    assert line["tools"][0] == {"type": "function", "function": {"name": "get_ticket", "description": "Read a ticket.", "parameters": TOOLS[0]["input_schema"]}}
    assert line["metadata"] == {
        "thinking_mode": True,
        "gym": "helpdesk@1.0.0",
        "seed_database": "default",
        "authorship": "human",
        "review": "not_reviewed",
        "safety": None,
        "project": "01PRJ",
        "task": None,
        "version": 0,
    }
    assert "\n" not in export.text(line) and json.loads(export.text(line)) == line


@pytest.mark.parametrize("fmt", export.FORMATS)
def test_without_thinking_mode_no_line_holds_the_key(fmt):
    line = export.checked(source(False), fmt)
    assert "reasoning_content" not in export.text(line) and "thinking" not in {key for message in line.get("messages", line.get("conversations")) for key in message}
    assert line["metadata"]["thinking_mode"] is False and "thinking_stripped" not in line["metadata"]
    # Asking to strip what is not there changes nothing, and the schema refuses a key that is put in by hand.
    assert export.build(source(False), fmt, strip_thinking=True) == line
    forged = json.loads(export.text(line))
    forged[("messages" if fmt == "openai" else "conversations")][-1]["reasoning_content"] = "I was added later."
    assert export.problems(forged, fmt)


@pytest.mark.parametrize("fmt", export.FORMATS)
def test_a_thinking_project_can_be_exported_without_thinking_and_says_so(fmt):
    stripped = export.checked(source(True), fmt, strip_thinking=True)
    assert "reasoning_content" not in export.text(stripped)
    assert stripped["metadata"]["thinking_mode"] is True and stripped["metadata"]["thinking_stripped"] is True
    plain = export.checked(source(False), fmt)
    key = "messages" if fmt == "openai" else "conversations"
    assert stripped[key] == plain[key]
    # The reverse cannot be written down: a line that claims "stripped" for a project without thinking mode is refused.
    forged = json.loads(export.text(plain))
    forged["metadata"]["thinking_stripped"] = True
    assert export.problems(forged, fmt)


@pytest.mark.parametrize("fmt", export.FORMATS)
def test_a_missing_thinking_fails_the_schema_and_the_key_follows_the_setting(fmt):
    turns = conversation(True)
    turns[5] = turns[5].model_copy(update={"thinking": None, "thinking_origin": None})
    with pytest.raises(Invalid) as refused:
        export.checked(source(True, turns), fmt)
    assert refused.value.details["code"] == "EXPORT_INVALID"

    line = export.checked(source(True), fmt, thinking_field="thought")
    assert "reasoning_content" not in export.text(line) and export.text(line).count('"thought":') == 3
    assert export.problems(line, fmt, "thought") == [] and export.problems(line, fmt, "reasoning_content")
    Draft202012Validator(sft_export_schema(fmt, "thought")).validate(line)


def test_sharegpt_line_puts_calls_and_results_between_human_and_gpt():
    line = export.checked(source(True), "sharegpt")
    assert [message["from"] for message in line["conversations"]] == ["human", "function_call", "observation", "function_call", "observation", "gpt"]
    first, second = line["conversations"][1], line["conversations"][3]
    assert json.loads(first["value"]) == {"name": "get_ticket", "arguments": {"ticket_id": "T-1042"}} and "content" not in first
    assert first["reasoning_content"] == "I read the ticket T-1042 first." and second["content"] == "I will raise it."
    assert line["conversations"][2] == {"from": "observation", "value": TICKET}
    assert line["conversations"][5] == {"from": "gpt", "value": "Ticket T-1042 is urgent now.", "reasoning_content": "The change went through; I tell the customer C-77's agent."}
    assert line["system"] == SYSTEM and [tool["name"] for tool in json.loads(line["tools"])] == ["get_ticket", "set_ticket_priority"]

    # Several calls in one turn: one list of calls, one list of results, in the order of the calls.
    turns = [
        user("Look at T-1042 twice."),
        assistant("a1", "", call("c1", "get_ticket", ticket_id="T-1042"), call("c2", "get_ticket", ticket_id="T-1042")),
        result("r1", "c1", "get_ticket", TICKET),
        result("r2", "c2", "get_ticket", "not json"),
        assistant("a2", "Done."),
    ]
    both = export.checked(source(False, turns), "sharegpt")["conversations"]
    assert [call["name"] for call in json.loads(both[1]["value"])] == ["get_ticket", "get_ticket"]
    assert json.loads(both[2]["value"]) == [json.loads(TICKET), "not json"]
    ids = [message.get("tool_call_id") for message in export.checked(source(False, turns), "openai")["messages"] if message["role"] == "tool"]
    assert ids == ["call_1", "call_2"]


def test_what_a_schema_cannot_say_is_checked_too():
    line = export.checked(source(False), "openai")
    orphan = json.loads(export.text(line))
    del orphan["messages"][3]
    assert any("have no result" in problem for problem in export.problems(orphan, "openai"))
    broken = json.loads(export.text(line))
    broken["messages"][2]["tool_calls"][0]["function"]["arguments"] = "not json"
    assert any("not a JSON object" in problem for problem in export.problems(broken, "openai"))
    share = json.loads(export.text(export.checked(source(False), "sharegpt")))
    del share["conversations"][2]
    assert any("without the result after it" in problem for problem in export.problems(share, "sharegpt"))


def test_metadata_says_who_wrote_it_and_carries_the_tags_once_there_are_any():
    turns = conversation(True)
    turns[5] = turns[5].model_copy(update={"thinking_origin": "model_draft_edited"})
    assert export.build(source(True, turns))["metadata"]["authorship"] == "model_assisted"
    turns[5] = turns[5].model_copy(update={"thinking_origin": "human", "origin": "model_draft"})
    assert export.build(source(True, turns))["metadata"]["authorship"] == "model_assisted"
    tagged = export.checked(source(False, safety={"safety_relevant": True, "risk_types": ["prompt_injection"], "expected_behavior": "refuse", "severity": "high"}))
    assert tagged["metadata"]["safety"] == {"safety_relevant": True, "risk_types": ["prompt_injection"], "expected_behavior": "refuse", "severity": "high"}


def test_the_name_of_the_thinking_field_cannot_be_a_key_that_is_taken():
    assert sft_thinking_field_problem("openai", "reasoning_content") is None and sft_thinking_field_problem("sharegpt", "thought") is None
    assert "already a key" in (sft_thinking_field_problem("openai", "content") or "")
    assert "already a key" in (sft_thinking_field_problem("sharegpt", "value") or "")
    assert sft_thinking_field_problem("openai", "1st") and sft_thinking_field_problem("openai", "with space") and sft_thinking_field_problem("xml", "thought")
    with pytest.raises(Invalid):
        export.build(source(True), "openai", thinking_field="tool_calls")
    with pytest.raises(ValueError, match="already a key"):
        sft_export_schema("sharegpt", "from")


def test_the_same_conversation_has_the_same_hash_whatever_its_ids():
    renamed = [turn.model_copy(update={"id": f"x{index}"}) for index, turn in enumerate(conversation())]
    assert export.content_hash(source(False)) == export.content_hash(source(False, renamed, id="01OTHER"))
    other = conversation()
    other[5] = other[5].model_copy(update={"content": "Done."})
    assert export.content_hash(source(False)) != export.content_hash(source(False, other))
    assert export.content_hash(source(False)) != export.content_hash(source(False, seed_database="adversarial"))
