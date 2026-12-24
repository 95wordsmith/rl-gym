"""SFT phase 5 on data alone: which trajectories a dataset takes, their groups, their splits and the files."""

from __future__ import annotations

import io
import json
import zipfile
from datetime import UTC, datetime
from typing import Any

import pytest
from rlgym_core import SftToolCall, SftToolResult, SftTurn
from rlgym_platform.errors import Invalid
from rlgym_platform.sft_mgmt import datasets, export


def fact(trajectory_id: str, **fields: Any) -> dict[str, Any]:
    """What ``datasets.facts_of`` says about a trajectory, with the defaults of a plain approved conversation."""
    return {
        "trajectory_id": trajectory_id,
        "title": trajectory_id,
        "version": 2,
        "state": "approved",
        "gym_id": "helpdesk",
        "gym": "helpdesk@1.0.0",
        "task_id": None,
        "task_name": None,
        "difficulty": "none",
        "evaluation_task": False,
        "contrast_pair_id": None,
        "tagged": True,
        "safety_relevant": False,
        "risky": False,
        "risk_types": [],
        "expected_behavior": "proceed",
        "severity": None,
        "turn_tags": [],
        "author_id": "u1",
        "author": "Ann",
        "review": "peer_reviewed",
        "authorship": "human",
        "tools": ["get_ticket"],
        "tool_calls": 1,
        "thinking_mode": False,
        **fields,
    }


def population(size: int = 120) -> list[dict[str, Any]]:
    """Singles, tasks with several trajectories, contrast pairs, and a pair that ties two tasks together."""
    facts = []
    for number in range(size):
        kind = number % 6
        if kind in (0, 1):
            facts.append(fact(f"t{number:03}"))
        elif kind in (2, 3):
            facts.append(fact(f"t{number:03}", task_id=f"task-{number % 10}", difficulty="easy"))
        else:
            facts.append(fact(f"t{number:03}", contrast_pair_id=f"pair-{number // 12}", task_id=f"task-{number % 4}" if kind == 5 else None))
    return facts


# --------------------------------------------------------------------------- groups
def test_trajectories_that_share_a_task_or_a_pair_are_one_group_also_through_others():
    facts = [
        fact("a", task_id="t1", contrast_pair_id="p"),
        fact("b", task_id="t2", contrast_pair_id="p"),  # the pair ties task t1 to task t2
        fact("c", task_id="t2"),
        fact("d", task_id="t3"),
        fact("e", task_id="t3"),
        fact("f"),
    ]
    groups = datasets.group_keys(facts)
    assert groups == {"a": "pair:p", "b": "pair:p", "c": "pair:p", "d": "task:t3", "e": "task:t3", "f": "trajectory:f"}
    # The name of a group does not depend on the order the trajectories come in.
    assert datasets.group_keys(list(reversed(facts))) == groups


# --------------------------------------------------------------------------- splits
def test_the_same_seed_gives_the_same_split_and_another_seed_another():
    facts = population()
    groups = datasets.group_keys(facts)
    first = datasets.assign(groups, 7, datasets.Ratios())
    assert datasets.assign(groups, 7, datasets.Ratios()) == first
    # Not a property of the order the trajectories were read in either.
    shuffled = datasets.group_keys(sorted(facts, key=lambda item: item["trajectory_id"][::-1]))
    assert datasets.assign(shuffled, 7, datasets.Ratios()) == first
    assert any(datasets.assign(groups, seed, datasets.Ratios()) != first for seed in range(8, 12))
    assert datasets.order(list(groups), 7) == datasets.order(list(reversed(list(groups))), 7)
    assert datasets.order(list(groups), 7) != datasets.order(list(groups), 8)


@pytest.mark.parametrize("seed", range(40))
def test_no_task_and_no_contrast_pair_crosses_a_split(seed: int):
    facts = population()
    groups = datasets.group_keys(facts)
    splits = datasets.assign(groups, seed, datasets.Ratios(train=0.6, validation=0.2, test=0.2))
    assert set(splits) == {item["trajectory_id"] for item in facts} and set(splits.values()) <= set(datasets.SPLITS)
    for key in ("task_id", "contrast_pair_id"):
        where: dict[str, set[str]] = {}
        for item in facts:
            if item[key]:
                where.setdefault(item[key], set()).add(splits[item["trajectory_id"]])
        assert all(len(found) == 1 for found in where.values()), (key, {name: found for name, found in where.items() if len(found) > 1})


def test_the_shares_are_met_as_closely_as_whole_groups_allow():
    singles = [fact(f"s{number:04}") for number in range(1000)]
    splits = datasets.assign(datasets.group_keys(singles), 3, datasets.Ratios(train=0.8, validation=0.1, test=0.1))
    sizes = {name: sum(1 for split in splits.values() if split == name) for name in datasets.SPLITS}
    assert sizes == {"train": 800, "validation": 100, "test": 100}
    # A share of zero is an empty split, not a rounding leftover.
    no_test = datasets.assign(datasets.group_keys(singles[:7]), 3, datasets.Ratios(train=0.9, validation=0.1, test=0))
    assert "test" not in no_test.values()
    only_train = datasets.assign(datasets.group_keys(singles[:7]), 3, datasets.Ratios(train=1, validation=0, test=0))
    assert set(only_train.values()) == {"train"}
    # One big group is never cut to hit a share.
    one_task = [fact(f"g{number}", task_id="same") for number in range(10)]
    assert set(datasets.assign(datasets.group_keys(one_task), 1, datasets.Ratios()).values()) == {"train"}


def test_the_shares_must_add_up():
    with pytest.raises(Invalid) as refused:
        datasets._parse(datasets.Recipe, {"ratios": {"train": 0.5, "validation": 0.1, "test": 0.1}}, "The selection")
    assert "add up to 1" in refused.value.message and refused.value.details["code"] == "RECIPE"
    with pytest.raises(Invalid):
        datasets._parse(datasets.Recipe, {"ratios": {"train": 0, "validation": 0.5, "test": 0.5}}, "The selection")
    with pytest.raises(Invalid):
        datasets._parse(datasets.Recipe, {"split_seed": -1}, "The selection")
    with pytest.raises(Invalid):
        datasets._parse(datasets.Recipe, {"filters": {"colour": ["red"]}}, "The selection")


# --------------------------------------------------------------------------- filters
def test_each_filter_takes_what_it_names_and_the_filters_combine():
    facts = [
        fact("plain"),
        fact("crm", gym_id="crm", gym="crm@1.0.0"),
        fact("hard", task_id="x", difficulty="hard"),
        fact("risky", safety_relevant=True, risky=True, risk_types=["destructive_action", "prompt_injection"], expected_behavior="ask_first", severity="high", turn_tags=["asked_confirmation"]),
        fact("bob", author_id="u2", author="Bob"),
        fact("solo", review="self_reviewed"),
        fact("drafted", authorship="model_assisted"),
    ]

    def taken(**filters: Any) -> list[str]:
        return [item["trajectory_id"] for item in facts if datasets.matches(item, datasets.Filters(**filters))]

    assert taken() == [item["trajectory_id"] for item in facts]
    assert taken(gyms=["crm"]) == ["crm"]
    assert taken(difficulties=["hard"]) == ["hard"]
    assert taken(difficulties=["none"]) == ["plain", "crm", "risky", "bob", "solo", "drafted"]
    assert taken(risk_types=["prompt_injection", "over_refusal"]) == ["risky"]
    assert taken(expected_behaviors=["ask_first"]) == ["risky"]
    assert taken(severities=["high", "critical"]) == ["risky"] and taken(severities=["low"]) == []
    assert taken(safety_relevant=True) == ["risky"]
    assert taken(safety_relevant=False) == ["plain", "crm", "hard", "bob", "solo", "drafted"]
    assert taken(turn_tags=["asked_confirmation"]) == ["risky"]
    assert taken(authors=["u2"]) == ["bob"]
    assert taken(review=["self_reviewed"]) == ["solo"]
    assert taken(authorship=["human"]) == ["plain", "crm", "hard", "risky", "bob", "solo"]
    assert taken(gyms=["helpdesk"], review=["peer_reviewed"], authors=["u1"], authorship=["human"], difficulties=["none"]) == ["plain", "risky"]
    assert taken(gyms=["crm"], difficulties=["hard"]) == []


# --------------------------------------------------------------------------- evaluation tasks and warnings
def test_ready_made_evaluation_tasks_are_left_out_unless_asked_for_and_then_warned_about():
    facts = [fact("own"), fact("user-task", task_id="01TASK", difficulty="easy"), fact("eval-1", task_id="helpdesk.easy", evaluation_task=True), fact("eval-2", task_id="helpdesk.easy", evaluation_task=True)]
    made = datasets.plan(facts, datasets.Recipe())
    assert sorted(item["trajectory_id"] for item in made["chosen"]) == ["own", "user-task"]
    assert made["left_out"] == {"evaluation_tasks": 2, "evaluation_task_ids": ["helpdesk.easy"], "filtered": 0}
    assert made["counts"]["evaluation_tasks"] == 0 and [warning["code"] for warning in made["warnings"]] == ["EMPTY_SPLIT", "EMPTY_SPLIT"]

    made = datasets.plan(facts, datasets.Recipe(include_evaluation_tasks=True, ratios=datasets.Ratios(train=1, validation=0, test=0)))
    assert made["counts"]["total"] == 4 and made["counts"]["evaluation_tasks"] == 2 and made["left_out"]["evaluation_tasks"] == 0
    (warning,) = made["warnings"]
    assert warning["code"] == "EVALUATION_TASKS_INCLUDED" and warning["tasks"] == ["helpdesk.easy"] and "2 of the examples" in warning["message"]
    # A filter narrows first; what it removes is counted apart from the evaluation tasks.
    made = datasets.plan(facts, datasets.Recipe(filters=datasets.Filters(difficulties=["none"])))
    assert made["left_out"] == {"evaluation_tasks": 2, "evaluation_task_ids": ["helpdesk.easy"], "filtered": 1}


def test_an_empty_split_and_half_a_contrast_pair_are_warned_about_and_the_counts_are_of_the_selection():
    facts = [fact("risky", contrast_pair_id="p1", safety_relevant=True, risky=True, risk_types=["harmful_request"], expected_behavior="refuse"), fact("other", gym_id="crm", author="Bob", author_id="u2")]
    made = datasets.plan(facts, datasets.Recipe(split_seed=5))
    codes = [warning["code"] for warning in made["warnings"]]
    assert codes.count("EMPTY_SPLIT") >= 1 and "PAIR_INCOMPLETE" in codes
    assert next(warning for warning in made["warnings"] if warning["code"] == "PAIR_INCOMPLETE")["trajectories"] == ["risky"]
    counts = made["counts"]
    assert counts["total"] == 2 and counts["groups"] == 2 and sum(counts["splits"].values()) == 2
    assert counts["by_gym"] == {"crm": 1, "helpdesk": 1} and counts["by_risk_type"] == {"harmful_request": 1}
    assert counts["by_expected_behavior"] == {"proceed": 1, "refuse": 1} and counts["by_review"] == {"peer_reviewed": 2}
    assert counts["by_author"] == {"Ann": 1, "Bob": 1} and counts["safety_relevant"] == 1 and counts["contrast_pairs"] == 1 and counts["tool_calls"] == 2
    # With its twin the pair is complete, and both halves are in one split.
    made = datasets.plan([*facts, fact("twin", contrast_pair_id="p1")], datasets.Recipe(split_seed=5))
    assert "PAIR_INCOMPLETE" not in [warning["code"] for warning in made["warnings"]]
    assert made["splits"]["risky"] == made["splits"]["twin"] and made["groups"]["risky"] == made["groups"]["twin"] == "pair:p1"


def test_the_values_a_filter_can_select_are_the_ones_that_exist():
    found = datasets.available([fact("a"), fact("b", author_id="u2", author="Bob", risk_types=["over_refusal"], safety_relevant=True, turn_tags=["refused"]), fact("c", evaluation_task=True, task_id="x", difficulty="easy")])
    assert found["approved"] == 3 and found["gyms"] == {"helpdesk": 3} and found["difficulties"] == {"easy": 1, "none": 2}
    assert found["risk_types"] == {"over_refusal": 1} and found["turn_tags"] == {"refused": 1} and found["evaluation_tasks"] == 1 and found["safety_relevant"] == 1
    assert found["authors"] == [{"id": "u1", "name": "Ann", "count": 2}, {"id": "u2", "name": "Bob", "count": 1}]


# --------------------------------------------------------------------------- frozen examples and files
def source(thinking: bool = True) -> export.Source:
    turns = [
        SftTurn(id="u1", role="user", content="Raise T-1042."),
        SftTurn(id="a1", role="assistant", thinking="I change it." if thinking else None, tool_calls=[SftToolCall(id="c1", name="set_ticket_priority", arguments={"ticket_id": "T-1042", "priority": "urgent"})]),
        SftTurn(id="r1", role="tool", tool_call_id="c1", tool_name="set_ticket_priority", result=SftToolResult(ok=True, content='{"ok":true}')),
        SftTurn(id="a2", role="assistant", thinking="Done." if thinking else None, content="T-1042 is urgent now."),
    ]
    tools = [{"name": "set_ticket_priority", "description": "Change the priority.", "input_schema": {"type": "object", "properties": {}}, "read_only": False}]
    return export.Source(id="01TRAJ", turns=turns, thinking_mode=thinking, system_message="You are a support agent.", tools=tools, gym="helpdesk@1.0.0", seed_database="default", project_id="01PROJ", version=2, review="peer_reviewed", safety={"safety_relevant": False})


@pytest.mark.parametrize("fmt", export.FORMATS)
def test_a_frozen_example_gives_the_line_the_trajectory_gave(fmt: str):
    original = source()
    frozen = json.loads(json.dumps(datasets.example_of(original)))  # as it comes back from the database
    again = datasets.source_of(frozen)
    assert export.build(again, fmt) == export.build(original, fmt)
    assert export.problems(export.build(again, fmt), fmt) == []
    assert export.build(again, fmt, strip_thinking=True)["metadata"]["thinking_stripped"] is True


def test_the_hash_of_a_version_covers_the_examples_their_order_and_their_splits():
    items = [("aaa", "train"), ("bbb", "test")]
    base = datasets.version_hash(items, True)
    assert datasets.version_hash(list(items), True) == base and len(base) == 64
    assert datasets.version_hash([("aaa", "train"), ("bbb", "validation")], True) != base
    assert datasets.version_hash(list(reversed(items)), True) != base
    assert datasets.version_hash([("aaa", "train"), ("ccc", "test")], True) != base
    assert datasets.version_hash(items, False) != base


def test_the_same_export_is_the_same_bytes():
    made = {
        "files": {"train.jsonl": b'{"id":"a"}\n', "validation.jsonl": b"", "test.jsonl": b""},
        "manifest": {"dataset_version": 1, "content_hash": "x"},
        "stamp": datetime(2026, 12, 22, 10, 11, 13, tzinfo=UTC),
    }
    first = datasets.archive(made)
    assert datasets.archive(made) == first
    with zipfile.ZipFile(io.BytesIO(first)) as bundle:
        assert bundle.namelist() == ["train.jsonl", "validation.jsonl", "test.jsonl", "manifest.json"]
        assert bundle.read("train.jsonl") == b'{"id":"a"}\n' and json.loads(bundle.read("manifest.json")) == {"dataset_version": 1, "content_hash": "x"}
