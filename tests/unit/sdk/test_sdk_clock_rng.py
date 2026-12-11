"""Frozen clock arithmetic and the per-step random generator (spec §3.3, §3.4)."""

from __future__ import annotations

import random
from datetime import UTC, datetime, timedelta, timezone

import pytest
from rlgym_sdk import FrozenClock, step_rng

T0 = datetime(2026, 3, 1, 12, 0, tzinfo=UTC)


# --------------------------------------------------------------------------- clock
@pytest.mark.parametrize(
    ("advance", "step", "expected"),
    [
        (1, 0, T0),
        (1, 1, T0 + timedelta(seconds=1)),
        (1, 59, T0 + timedelta(seconds=59)),
        (60, 0, T0),
        (60, 3, T0 + timedelta(minutes=3)),
        (60, 1440, T0 + timedelta(days=1)),
        (3600, 13, datetime(2026, 3, 2, 1, 0, tzinfo=UTC)),
        (86400, 31, datetime(2026, 4, 1, 12, 0, tzinfo=UTC)),
        (0, 0, T0),
        (0, 500, T0),
        (7, 3, T0 + timedelta(seconds=21)),
    ],
)
def test_now_is_initial_time_plus_step_times_advance(advance, step, expected):
    clock = FrozenClock(T0, advance, step)
    assert clock.now() == expected
    assert clock.at(step) == expected


def test_defaults_are_one_second_per_step_starting_at_step_zero():
    clock = FrozenClock(T0)
    assert (clock.advance_seconds, clock.step_index) == (1, 0)
    assert clock.now() == T0


def test_time_is_constant_within_a_step():
    clock = FrozenClock(T0, 60, 4)
    assert clock.now() == clock.now() == clock.now()


def test_time_moves_only_when_the_step_index_moves():
    clock = FrozenClock(T0, 60)
    seen = []
    for step in range(4):
        clock.step_index = step
        seen.append(clock.now())
    assert seen == [T0 + timedelta(minutes=n) for n in range(4)]
    assert all(later - earlier == timedelta(minutes=1) for earlier, later in zip(seen, seen[1:], strict=False))


def test_at_reads_any_step_without_changing_the_clock():
    clock = FrozenClock(T0, 60, 2)
    assert clock.at(0) == T0
    assert clock.at(10) == T0 + timedelta(minutes=10)
    assert clock.at(-1) == T0 - timedelta(minutes=1)
    assert clock.step_index == 2 and clock.now() == T0 + timedelta(minutes=2)


def test_naive_initial_time_is_taken_as_utc():
    clock = FrozenClock(datetime(2026, 3, 1, 12, 0), 60, 1)
    assert clock.initial_time == T0
    assert clock.now() == T0 + timedelta(minutes=1)
    assert clock.now().utcoffset() == timedelta(0)


@pytest.mark.parametrize("hours", [-8, -5, 2, 5.5, 14])
def test_aware_initial_time_is_normalised_to_utc(hours):
    local = datetime(2026, 3, 1, 12, 0, tzinfo=timezone(timedelta(hours=hours)))
    clock = FrozenClock(local, 1, 0)
    assert clock.now() == local  # same instant …
    assert clock.now().utcoffset() == timedelta(0)  # … expressed in UTC
    assert clock.now().replace(tzinfo=None) == datetime(2026, 3, 1, 12, 0) - timedelta(hours=hours)


def test_clock_never_reads_the_wall_clock(monkeypatch):
    import time

    monkeypatch.setattr(time, "time", lambda: 0.0)
    assert FrozenClock(T0, 60, 2).now() == T0 + timedelta(minutes=2)


def test_step_arithmetic_crosses_dst_free_utc_boundaries_exactly():
    clock = FrozenClock(datetime(2026, 12, 31, 23, 59, 59, tzinfo=UTC), 1, 1)
    assert clock.now() == datetime(2027, 1, 1, 0, 0, 0, tzinfo=UTC)
    leap = FrozenClock(datetime(2028, 2, 28, 12, 0, tzinfo=UTC), 86400, 1)
    assert leap.now() == datetime(2028, 2, 29, 12, 0, tzinfo=UTC)


# --------------------------------------------------------------------------- per-step rng
@pytest.mark.parametrize(("seed", "step"), [(0, 0), (0, 1), (1, 0), (7, 3), (2**31, 999), (-1, 0)])
def test_step_rng_is_a_pure_function_of_seed_and_step(seed, step):
    first = step_rng(seed, step)
    second = step_rng(seed, step)
    assert [first.random() for _ in range(5)] == [second.random() for _ in range(5)]
    assert first.randint(1, 10**9) == second.randint(1, 10**9)
    assert first.sample(range(100), 10) == second.sample(range(100), 10)


def test_step_rng_differs_between_steps_and_between_seeds():
    draws = {(seed, step): step_rng(seed, step).random() for seed in range(6) for step in range(6)}
    assert len(set(draws.values())) == len(draws)


def test_seed_and_step_are_not_interchangeable():
    # "seed 1, step 23" must not collide with "seed 12, step 3" (the derivation separates the two).
    assert step_rng(1, 23).random() != step_rng(12, 3).random()
    assert step_rng(1, 2).random() != step_rng(2, 1).random()


def test_step_rng_is_independent_of_the_global_random_state():
    random.seed(1)
    with_seed_1 = step_rng(5, 5).random()
    random.seed(2)
    assert step_rng(5, 5).random() == with_seed_1


def test_step_rng_does_not_disturb_the_global_random_state():
    random.seed(123)
    state = random.getstate()
    step_rng(5, 5).random()
    assert random.getstate() == state


def test_step_rng_returns_a_private_generator_each_time():
    first, second = step_rng(3, 3), step_rng(3, 3)
    assert first is not second and isinstance(first, random.Random)
    first.random()
    # Consuming one generator does not advance the other.
    assert second.random() == step_rng(3, 3).random()


@pytest.mark.parametrize(
    ("seed", "step", "expected"),
    [(0, 0, 0.6150167680275598), (0, 1, 0.48419793950522994), (1, 0, 0.8743230462098858)],
)
def test_step_rng_stream_is_pinned(seed, step, expected):
    """Changing the derivation would silently change every recorded seed-dependent outcome."""
    assert step_rng(seed, step).random() == expected
    assert step_rng(7, 3).randint(1, 10**6) == 429192


# --------------------------------------------------------------------------- through the tool context
def test_context_exposes_frozen_time_and_step(make_ctx):
    ctx = make_ctx(step_index=5)
    assert ctx.now() == T0 + timedelta(minutes=5)
    assert ctx.now_iso() == "2026-03-01T12:05:00Z"
    assert ctx.step_index == 5
    assert ctx.now() == ctx.now()


def test_context_rng_is_the_step_rng_of_its_seed_and_step(make_ctx):
    ctx = make_ctx(step_index=4, seed=9)
    assert ctx.rng.random() == step_rng(9, 4).random()
    assert ctx.seed == 9


def test_two_contexts_for_the_same_step_draw_the_same_numbers(make_ctx):
    assert make_ctx(step_index=2, seed=3).rng.random() == make_ctx(step_index=2, seed=3).rng.random()
    assert make_ctx(step_index=2, seed=3).rng.random() != make_ctx(step_index=3, seed=3).rng.random()
    assert make_ctx(step_index=2, seed=3).rng.random() != make_ctx(step_index=2, seed=4).rng.random()
