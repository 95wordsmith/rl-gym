"""Helpers shared by all contracts: UTC handling, canonical JSON and content hashing."""

from __future__ import annotations

import hashlib
import json
import math
from datetime import UTC, datetime, timedelta, timezone

import pytest
from pydantic import BaseModel
from rlgym_core import (
    INTERNAL_TABLE_PREFIX,
    SCHEMA_VERSION,
    canonical_json,
    content_hash,
    ensure_utc,
    parse_iso,
    sha256_hex,
    to_iso,
    utcnow,
)

PLUS_TWO = timezone(timedelta(hours=2))


def test_constants() -> None:
    assert SCHEMA_VERSION == "1.0"
    assert INTERNAL_TABLE_PREFIX == "_rlgym_"


# --------------------------------------------------------------------------- time
def test_utcnow_is_timezone_aware_utc() -> None:
    now = utcnow()
    assert now.tzinfo is not None
    assert now.utcoffset() == timedelta(0)


def test_ensure_utc_interprets_naive_values_as_utc() -> None:
    naive = datetime(2026, 1, 15, 9, 0, 0)
    assert ensure_utc(naive) == datetime(2026, 1, 15, 9, 0, 0, tzinfo=UTC)


def test_ensure_utc_converts_other_offsets() -> None:
    value = datetime(2026, 1, 15, 9, 0, 0, tzinfo=PLUS_TWO)
    converted = ensure_utc(value)
    assert converted == value  # same instant …
    assert converted.utcoffset() == timedelta(0)  # … expressed in UTC
    assert converted.hour == 7


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (datetime(2026, 1, 15, 9, 0, 0, tzinfo=UTC), "2026-01-15T09:00:00Z"),
        (datetime(2026, 1, 15, 9, 0, 0), "2026-01-15T09:00:00Z"),
        (datetime(2026, 1, 15, 9, 0, 0, 999_999, tzinfo=UTC), "2026-01-15T09:00:00Z"),
        (datetime(2026, 1, 15, 1, 30, 0, tzinfo=PLUS_TWO), "2026-01-14T23:30:00Z"),
        (datetime(1999, 12, 31, 23, 59, 59, tzinfo=UTC), "1999-12-31T23:59:59Z"),
    ],
)
def test_to_iso_is_second_precision_utc_with_z(value: datetime, expected: str) -> None:
    assert to_iso(value) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("2026-01-15T09:00:00Z", datetime(2026, 1, 15, 9, 0, 0, tzinfo=UTC)),
        ("2026-01-15T09:00:00+00:00", datetime(2026, 1, 15, 9, 0, 0, tzinfo=UTC)),
        ("2026-01-15T09:00:00", datetime(2026, 1, 15, 9, 0, 0, tzinfo=UTC)),
        ("  2026-01-15T09:00:00+02:00  ", datetime(2026, 1, 15, 7, 0, 0, tzinfo=UTC)),
        ("2026-01-15", datetime(2026, 1, 15, 0, 0, 0, tzinfo=UTC)),
        ("2026-01-15T09:00:00.123456Z", datetime(2026, 1, 15, 9, 0, 0, 123456, tzinfo=UTC)),
    ],
)
def test_parse_iso(text: str, expected: datetime) -> None:
    parsed = parse_iso(text)
    assert parsed == expected
    assert parsed.utcoffset() == timedelta(0)


@pytest.mark.parametrize("text", ["", "nope", "2026-13-01T00:00:00Z", "09:00"])
def test_parse_iso_rejects_garbage(text: str) -> None:
    with pytest.raises(ValueError):
        parse_iso(text)


@pytest.mark.parametrize("text", ["2026-01-15T09:00:00Z", "1970-01-01T00:00:00Z", "2031-12-31T23:59:59Z"])
def test_iso_round_trip(text: str) -> None:
    assert to_iso(parse_iso(text)) == text


# --------------------------------------------------------------------------- canonical JSON
def test_canonical_json_sorts_keys_and_has_no_whitespace() -> None:
    assert canonical_json({"b": 1, "a": [1, 2, {"d": None, "c": True}]}) == '{"a":[1,2,{"c":true,"d":null}],"b":1}'


def test_canonical_json_is_independent_of_insertion_order() -> None:
    one = {"x": 1, "y": {"b": 2, "a": 1}, "z": [3, 2, 1]}
    two = {"z": [3, 2, 1], "y": {"a": 1, "b": 2}, "x": 1}
    assert canonical_json(one) == canonical_json(two)
    assert content_hash(one) == content_hash(two)


def test_canonical_json_keeps_list_order() -> None:
    assert canonical_json([3, 1, 2]) == "[3,1,2]"
    assert content_hash([1, 2]) != content_hash([2, 1])


def test_canonical_json_keeps_unicode_verbatim() -> None:
    assert canonical_json({"name": "Zoë ✓ 日本"}) == '{"name":"Zoë ✓ 日本"}'


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (datetime(2026, 1, 2, 3, 4, 5, 999, tzinfo=PLUS_TWO), '"2026-01-02T01:04:05Z"'),
        (b"\x00\xff", '{"$bytes":"00ff"}'),
        (bytearray(b"\x01"), '{"$bytes":"01"}'),
        (memoryview(b"\x02\x03"), '{"$bytes":"0203"}'),
        ({3, 1, 2}, "[1,2,3]"),
        (frozenset({"b", "a"}), '["a","b"]'),
        ((1, "a"), '[1,"a"]'),
        (1.0, "1.0"),
        (None, "null"),
    ],
)
def test_canonical_json_special_values(value: object, expected: str) -> None:
    assert canonical_json(value) == expected


def test_canonical_json_serialises_models_and_unknown_objects() -> None:
    class Point(BaseModel):
        x: int
        at: datetime

    class Opaque:
        def __str__(self) -> str:
            return "opaque!"

    text = canonical_json({"p": Point(x=1, at=datetime(2026, 1, 1, tzinfo=UTC)), "o": Opaque()})
    assert json.loads(text) == {"o": "opaque!", "p": {"at": "2026-01-01T00:00:00Z", "x": 1}}


def test_canonical_json_orders_mixed_type_sets_deterministically() -> None:
    assert canonical_json({"s": {"b", 1, None}}) == canonical_json({"s": {None, "b", 1}}) == '{"s":["b",1,null]}'


def test_canonical_json_result_is_valid_json_for_plain_data() -> None:
    value = {"a": [1, 2.5, "x", None, True], "b": {"c": {"d": []}}}
    assert json.loads(canonical_json(value)) == value


def test_canonical_json_of_nan_is_not_strict_json() -> None:
    # Documented quirk: non-finite floats are emitted the way ``json.dumps`` does by default.
    text = canonical_json({"n": float("nan")})
    assert text == '{"n":NaN}'
    assert math.isnan(json.loads(text)["n"])


def test_canonical_json_rejects_keys_of_mixed_types() -> None:
    with pytest.raises(TypeError):
        canonical_json({1: "a", "b": "c"})


# --------------------------------------------------------------------------- hashing
def test_sha256_hex_of_str_and_bytes_agree() -> None:
    assert sha256_hex("abc") == sha256_hex(b"abc") == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    assert sha256_hex("") == "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    assert sha256_hex("ü") == hashlib.sha256("ü".encode()).hexdigest()


def test_content_hash_is_pinned() -> None:
    """The hash format is persisted (snapshots, definition hashes): it must never change silently."""
    assert content_hash({"a": 1}) == "015abd7f5cc57a2dd94b7590f04ad8084273905ee33ec5cebeae62276a97f862"
    assert content_hash({"b": [1, 2, {"c": None}], "a": "ü"}) == "13a79128a439c6ab12f80f70bf7dfec5f84cf1945755536e18da8fc4b10a413b"


def test_content_hash_is_sha256_of_the_canonical_form() -> None:
    value = {"k": [1, {"z": "é"}], "t": datetime(2026, 1, 1, tzinfo=UTC)}
    assert content_hash(value) == hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


@pytest.mark.parametrize(
    ("left", "right"),
    [
        ({"a": 1}, {"a": 2}),
        ({"a": 1}, {"b": 1}),
        ({"a": 1}, {"a": "1"}),
        ({"a": None}, {}),
        ([], {}),
        ({"a": [1, 2]}, {"a": [1, 2, 3]}),
        ("a", "A"),
    ],
)
def test_content_hash_distinguishes_different_values(left: object, right: object) -> None:
    assert content_hash(left) != content_hash(right)


def test_content_hash_is_stable_across_calls() -> None:
    value = {"nested": {"list": list(range(50)), "text": "x" * 100}}
    assert len({content_hash(value) for _ in range(5)}) == 1
    assert len(content_hash(value)) == 64
