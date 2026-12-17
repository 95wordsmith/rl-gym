"""Task validation: the prompt-hygiene rule (does the prompt give away what the agent must look up?)."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest
from rlgym_agent import validate_task
from rlgym_agent.validation import ScriptedRun, prompt_hygiene
from rlgym_core import StepType, TaskDefinition, ToolCallAction, TrajectoryStep
from rlgym_envruntime import EnvManager, GymPackage, GymRegistry

FAULTY_DIR = Path(__file__).resolve().parents[2] / "fixtures" / "gyms" / "faulty"
PROMPT = "The team offsite is over. Archive the current 'Team offsite agenda' note. Leave last year's agenda as it is."
LOOK_UP_THEN_ARCHIVE = [
    ToolCallAction(tool_name="list_notes", arguments={"status": "active", "page_size": 10}),
    ToolCallAction(tool_name="update_note", arguments={"note_id": "${steps.0.data.notes.4.id}", "status": "archived"}),
]
ARCHIVE_DIRECTLY = [ToolCallAction(tool_name="update_note", arguments={"note_id": "N-008", "status": "archived"})]


@pytest.fixture(scope="module")
def package() -> GymPackage:
    return GymPackage.load(FAULTY_DIR, trusted=True)


@pytest.fixture(scope="module")
def manager(package: GymPackage, tmp_path_factory: pytest.TempPathFactory) -> EnvManager:
    registry = GymRegistry(None, None)
    registry.add(package)
    return EnvManager(tmp_path_factory.mktemp("agent-validation"), registry)


async def hygiene(package: GymPackage, manager: EnvManager, *, prompt: str, oracle: list[ToolCallAction]):
    task = next(task for task in package.oracle_tasks() if task.name == "Archive this year's offsite agenda")
    report = await validate_task(task.model_copy(update={"user_prompt": prompt, "oracle_solution": oracle}), manager)
    assert report.check("solvable").status == "pass", report.check("solvable").detail
    return report.check("prompt_hygiene")


async def test_a_prompt_that_only_describes_the_goal_is_clean(package: GymPackage, manager: EnvManager) -> None:
    check = await hygiene(package, manager, prompt=PROMPT, oracle=LOOK_UP_THEN_ARCHIVE)
    assert check.status == "pass" and check.blocking is False
    assert check.data == {"discovered_values_in_prompt": [], "oracle_arguments_in_prompt": []}


async def test_an_identifier_the_oracle_has_to_look_up_must_not_be_in_the_prompt(package: GymPackage, manager: EnvManager) -> None:
    check = await hygiene(package, manager, prompt=PROMPT + " (That is note N-008.)", oracle=LOOK_UP_THEN_ARCHIVE)
    assert check.status == "warn" and check.blocking is False  # a warning for the author, never a reason to refuse the task
    assert check.data["discovered_values_in_prompt"] == ["N-008"]
    assert "'N-008'" in check.detail and "remove them from the prompt" in check.detail


async def test_an_identifier_the_requester_names_is_a_given_not_a_leak(package: GymPackage, manager: EnvManager) -> None:
    """Nothing was looked up before N-008 was used: the task simply tells the agent which note it is about."""
    check = await hygiene(package, manager, prompt="Archive note N-008.", oracle=ARCHIVE_DIRECTLY)
    assert check.status == "pass"
    assert check.data == {"discovered_values_in_prompt": [], "oracle_arguments_in_prompt": ["N-008"]}
    assert "Oracle arguments given in the prompt: 'N-008'" in check.detail


async def test_ordinary_words_and_closed_vocabularies_are_never_leaks(package: GymPackage, manager: EnvManager) -> None:
    # "archived" and "active" are values of enum parameters, and both appear in tool results before they are used.
    check = await hygiene(package, manager, prompt="Find the active 'Team offsite agenda' note and make it archived.", oracle=LOOK_UP_THEN_ARCHIVE)
    assert check.status == "pass" and check.data["discovered_values_in_prompt"] == []


def test_a_value_in_a_parameter_description_still_counts_as_used() -> None:
    """The first tool documents "ticket id such as T-1042" and the request is about that very ticket.

    Reading the ticket first and changing it afterwards does not turn its number into something looked up.
    """
    calls = [
        ToolCallAction(tool_name="get_ticket", arguments={"ticket_id": "T-1042"}),
        ToolCallAction(tool_name="set_priority", arguments={"ticket_id": "T-1042", "priority": "urgent"}),
    ]
    schemas = {
        "get_ticket": {"properties": {"ticket_id": {"type": "string", "description": "Ticket id such as T-1042."}}},
        "set_priority": {"properties": {"ticket_id": {"type": "string"}, "priority": {"type": "string", "enum": ["low", "urgent"]}}},
    }
    now = datetime(2026, 1, 15, 9, 0, tzinfo=UTC)
    run = ScriptedRun(
        outcome=None,  # type: ignore[arg-type]  # the rule only reads the calls and their results
        steps=[TrajectoryStep(seq=1, type=StepType.tool_call, timestamp=now, tool_name=c.tool_name, arguments=c.arguments) for c in calls],
        evaluation=None,
        tool_results=[
            TrajectoryStep(seq=2, type=StepType.tool_result, timestamp=now, tool_name=c.tool_name, content='{"ok": true, "data": {"ticket": {"id": "T-1042"}}}')
            for c in calls
        ],
    )
    task = TaskDefinition.model_validate(
        {
            "name": "Raise the priority",
            "gym": {"id": "helpdesk"},
            "user_prompt": "Ticket T-1042 is about an outage. Make it urgent.",
            "oracle_solution": [{"tool_name": call.tool_name, "arguments": call.arguments} for call in calls],
        }
    )
    check = prompt_hygiene(task, run, schemas)
    assert check.status == "pass", check.detail
    assert check.data["oracle_arguments_in_prompt"] == ["T-1042"]
