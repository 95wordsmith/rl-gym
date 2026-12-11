"""Deterministic identifiers: counters live in the run database (spec §3.3)."""

from __future__ import annotations

import re

import pytest
from rlgym_sdk import SEQUENCE_TABLE, IdGenerator


def sequences(db) -> dict[str, int]:
    return {row["name"]: row["value"] for row in db.query(f"SELECT name, value FROM {SEQUENCE_TABLE}")}


# --------------------------------------------------------------------------- where a sequence starts
def test_integer_sequence_continues_after_the_highest_existing_id(db):
    ids = IdGenerator(db, 0)
    assert [ids.next_int("counters"), ids.next_int("counters"), ids.next_int("counters")] == [8, 9, 10]


def test_string_sequence_continues_after_the_highest_existing_suffix(db):
    ids = IdGenerator(db, 0)
    assert [ids.next("items", prefix="I-", width=3) for _ in range(3)] == ["I-005", "I-006", "I-007"]


def test_sequence_without_a_table_starts_at_start(db):
    ids = IdGenerator(db, 0)
    assert ids.next_int("ghost") == 1
    assert ids.next_int("ghost") == 2
    assert ids.next_int("other", start=100) == 100
    assert ids.next_int("other", start=100) == 101


def test_empty_table_starts_at_start(db):
    db.execute("DELETE FROM counters")
    ids = IdGenerator(db, 0)
    assert ids.next_int("counters") == 1
    assert ids.next_int("counters2", table="counters", start=40) == 40


@pytest.mark.parametrize(("start", "expected"), [(1, 8), (3, 8), (8, 8), (9, 9), (50, 50)])
def test_start_is_a_lower_bound_never_a_reset(db, start, expected):
    assert IdGenerator(db, 0).next_int("seq", table="counters", start=start) == expected


def test_table_defaults_to_the_sequence_name_and_can_be_overridden(db):
    ids = IdGenerator(db, 0)
    assert ids.next_int("counters") == 8  # table "counters"
    assert ids.next_int("anything", table="counters") == 8  # own counter, same source table
    assert ids.next_int("things") == 13


def test_column_can_be_overridden(db):
    ids = IdGenerator(db, 0)
    assert ids.next_int("by_qty", table="items", column="qty") == 5
    assert ids.next_int("by_owner", table="items", column="owner_id") == 3  # u1, u1, u2, NULL


def test_values_with_another_prefix_are_ignored(db):
    ids = IdGenerator(db, 0)
    assert ids.next("orders", table="items", prefix="X-") == "X-1"
    db.insert("items", {"id": "X-41", "title": "foreign"})
    assert ids.next("orders2", table="items", prefix="X-") == "X-42"
    assert ids.next("orders3", table="items", prefix="I-", width=3) == "I-005"


def test_without_a_prefix_any_trailing_number_counts(db):
    assert IdGenerator(db, 0).next_int("seq", table="items") == 5


def test_values_without_a_trailing_number_and_nulls_are_ignored(db):
    ids = IdGenerator(db, 0)
    assert ids.next_int("by_title", table="items", column="title") == 1
    db.execute("UPDATE items SET tag = NULL")
    assert ids.next_int("by_tag", table="items", column="tag") == 1


def test_gaps_are_not_reused(db):
    db.insert("counters", {"id": 100, "label": "far"})
    db.delete("counters", {"id": 7})
    assert IdGenerator(db, 0).next_int("counters") == 101


def test_invalid_identifiers_are_rejected_not_interpolated(db):
    ids = IdGenerator(db, 0)
    with pytest.raises(ValueError, match="invalid SQL identifier"):
        ids.next_int("seq", table="items", column="id; DROP TABLE items")
    assert db.has_table("items")


# --------------------------------------------------------------------------- formatting
@pytest.mark.parametrize(
    ("kwargs", "expected"),
    [
        ({}, "1"),
        ({"prefix": "T-"}, "T-1"),
        ({"prefix": "T-", "width": 4}, "T-0001"),
        ({"width": 6}, "000001"),
        ({"prefix": "cust_", "width": 4, "start": 501}, "cust_0501"),
        ({"prefix": "N-", "width": 3, "start": 12345}, "N-12345"),
        ({"prefix": "", "width": 0, "start": 7}, "7"),
    ],
)
def test_next_formats_prefix_and_zero_padding(db, kwargs, expected):
    assert IdGenerator(db, 0).next("fresh_sequence", **kwargs) == expected


def test_width_pads_but_never_truncates(db):
    ids = IdGenerator(db, 0)
    assert [ids.next("s", prefix="A", width=2, start=98) for _ in range(4)] == ["A98", "A99", "A100", "A101"]


# --------------------------------------------------------------------------- independence and persistence
def test_sequences_are_independent_per_name(db):
    ids = IdGenerator(db, 0)
    a = [ids.next_int("a"), ids.next_int("a")]
    b = [ids.next_int("b")]
    a.append(ids.next_int("a"))
    b.append(ids.next_int("b"))
    assert (a, b) == ([1, 2, 3], [1, 2])
    assert sequences(db) == {"a": 3, "b": 2}


def test_counters_are_rows_in_the_sequence_table(db):
    ids = IdGenerator(db, 0)
    ids.next("items", prefix="I-", width=3)
    ids.next_int("counters")
    ids.next_int("counters")
    assert sequences(db) == {"items": 5, "counters": 9}


def test_once_started_a_sequence_ignores_later_rows_in_the_table(db):
    """The counter, not the table, is the source of truth after first use (deterministic replay)."""
    ids = IdGenerator(db, 0)
    assert ids.next_int("counters") == 8
    db.insert("counters", {"id": 500, "label": "inserted by hand"})
    assert ids.next_int("counters") == 9


def test_two_generators_on_the_same_database_share_counters(db):
    assert IdGenerator(db, 0).next_int("counters") == 8
    assert IdGenerator(db, 99).next_int("counters") == 9  # the seed plays no part in id sequences


def test_sequence_survives_reopening_the_database(db_path, open_db):
    first = open_db(db_path)
    ids = IdGenerator(first.db, 0)
    assert ids.next("items", prefix="I-", width=3) == "I-005"
    assert ids.next_int("counters") == 8
    first.connection.commit()
    first.close()

    second = open_db(db_path)
    again = IdGenerator(second.db, 0)
    assert again.next("items", prefix="I-", width=3) == "I-006"
    assert again.next_int("counters") == 9
    assert sequences(second.db) == {"items": 6, "counters": 9}


def test_rolled_back_ids_are_issued_again(db):
    """A failed tool call must not burn ids, otherwise replays would diverge."""
    ids = IdGenerator(db, 0)
    with pytest.raises(RuntimeError), db.transaction():
        assert ids.next_int("counters") == 8
        assert ids.next("items", prefix="I-", width=3) == "I-005"
        raise RuntimeError("tool failed")
    assert sequences(db) == {}
    with db.transaction():
        assert ids.next_int("counters") == 8
        assert ids.next("items", prefix="I-", width=3) == "I-005"
    assert sequences(db) == {"counters": 8, "items": 5}


def test_same_calls_on_identical_databases_give_identical_ids(make_db_file, open_db):
    produced = []
    for name in ("one.sqlite", "two.sqlite"):
        ids = IdGenerator(open_db(make_db_file(name)).db, 5)
        produced.append([ids.next("items", prefix="I-", width=3), ids.next_int("counters"), ids.next("t", prefix="T", start=10)])
    assert produced[0] == produced[1] == ["I-005", 8, "T10"]


# --------------------------------------------------------------------------- tokens
def test_token_is_lowercase_hex_of_the_requested_length(db):
    ids = IdGenerator(db, 1)
    assert re.fullmatch(r"[0-9a-f]{12}", ids.token("tracking"))
    assert re.fullmatch(r"[0-9a-f]{8}", ids.token("tracking", 8))
    assert re.fullmatch(r"[0-9a-f]{32}", ids.token("tracking", length=32))


@pytest.mark.parametrize(("requested", "actual"), [(-5, 4), (0, 4), (1, 4), (4, 4), (5, 5), (64, 64), (65, 64), (500, 64)])
def test_token_length_is_clamped_between_4_and_64(db, requested, actual):
    assert len(IdGenerator(db, 1).token("ns", requested)) == actual


def test_successive_tokens_differ_and_namespaces_are_independent(db):
    ids = IdGenerator(db, 1)
    first, second, third = ids.token("a"), ids.token("a"), ids.token("a")
    other = ids.token("b")
    assert len({first, second, third, other}) == 4
    assert sequences(db) == {"token:a": 3, "token:b": 1}


def test_token_is_deterministic_per_seed_namespace_and_position(make_db_file, open_db):
    def tokens(name: str, seed: int) -> list[str]:
        ids = IdGenerator(open_db(make_db_file(name)).db, seed)
        return [ids.token("a"), ids.token("a"), ids.token("b")]

    assert tokens("one.sqlite", 42) == tokens("two.sqlite", 42) == ["e3e91fd3e01b", "291ba5fed6bc", "9fcf46c8acb1"]
    assert tokens("three.sqlite", 43) != tokens("four.sqlite", 42)
    assert set(tokens("five.sqlite", 43)).isdisjoint(tokens("six.sqlite", 42))


def test_shorter_token_is_a_prefix_of_the_longer_one(make_db_file, open_db):
    short = IdGenerator(open_db(make_db_file("one.sqlite")).db, 3).token("ns", 6)
    long = IdGenerator(open_db(make_db_file("two.sqlite")).db, 3).token("ns", 40)
    assert long.startswith(short)


def test_token_sequence_survives_reopening_the_database(db_path, make_db_file, open_db):
    uninterrupted = IdGenerator(open_db(make_db_file("reference.sqlite")).db, 7)
    expected = [uninterrupted.token("trk") for _ in range(3)]

    first = open_db(db_path)
    got = [IdGenerator(first.db, 7).token("trk"), IdGenerator(first.db, 7).token("trk")]
    first.connection.commit()
    first.close()
    got.append(IdGenerator(open_db(db_path).db, 7).token("trk"))
    assert got == expected


def test_token_counters_do_not_collide_with_id_sequences(db):
    ids = IdGenerator(db, 1)
    ids.token("counters")
    assert ids.next_int("counters") == 8
    assert sequences(db) == {"token:counters": 1, "counters": 8}


def test_context_ids_use_the_context_seed(make_ctx, make_db_file, open_db):
    ctx = make_ctx(seed=42)
    reference = IdGenerator(open_db(make_db_file("reference.sqlite")).db, 42)
    assert ctx.ids.token("a") == reference.token("a")
    assert ctx.ids.next("items", prefix="I-", width=3) == "I-005"
