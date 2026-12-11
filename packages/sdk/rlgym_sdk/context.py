"""``ToolContext`` and its deterministic building blocks (spec §3.3, §3.4, §4.3)."""

from __future__ import annotations

import hashlib
import random
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any

from rlgym_core import ErrorCode, GymLimits, ensure_utc, to_iso

from .database import SEQUENCE_TABLE, GymDatabase, quote_ident
from .errors import ToolError


# --------------------------------------------------------------------------- clock
@dataclass
class FrozenClock:
    """Episode clock. ``now = initial_time + step_index × advance_seconds``; constant within a step."""

    initial_time: datetime
    advance_seconds: int = 1
    step_index: int = 0

    def __post_init__(self) -> None:
        self.initial_time = ensure_utc(self.initial_time)

    def now(self) -> datetime:
        return self.initial_time + timedelta(seconds=self.advance_seconds * self.step_index)

    def at(self, step_index: int) -> datetime:
        return self.initial_time + timedelta(seconds=self.advance_seconds * step_index)


# --------------------------------------------------------------------------- principal
@dataclass(frozen=True)
class Principal:
    """The user the agent acts as."""

    user_ref: str
    table: str
    user_id: str
    role: str | None = None
    permissions: frozenset[str] = frozenset()
    record: Mapping[str, Any] = field(default_factory=dict)

    def has(self, permission: str) -> bool:
        if "*" in self.permissions or permission in self.permissions:
            return True
        scope = permission.split(":", 1)[0]
        return f"{scope}:*" in self.permissions

    def to_dict(self) -> dict[str, Any]:
        return {
            "user_ref": self.user_ref,
            "table": self.table,
            "user_id": self.user_id,
            "role": self.role,
            "permissions": sorted(self.permissions),
            "record": dict(self.record),
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> Principal:
        return cls(
            user_ref=data["user_ref"],
            table=data["table"],
            user_id=data["user_id"],
            role=data.get("role"),
            permissions=frozenset(data.get("permissions") or ()),
            record=dict(data.get("record") or {}),
        )


# --------------------------------------------------------------------------- ids
_TRAILING_INT = re.compile(r"(\d+)$")


class IdGenerator:
    """Deterministic identifiers.

    Counters live in the run database, so the same actions on the same initial state always produce
    the same IDs, and a snapshot carries its counters with it.
    """

    def __init__(self, db: GymDatabase, seed: int) -> None:
        self._db = db
        self._seed = seed

    def _advance(self, name: str, initial_next: int) -> int:
        conn = self._db.connection
        from sqlalchemy import text

        row = conn.execute(text(f"SELECT value FROM {SEQUENCE_TABLE} WHERE name = :n"), {"n": name}).first()
        if row is None:
            value = initial_next
            conn.execute(text(f"INSERT INTO {SEQUENCE_TABLE} (name, value) VALUES (:n, :v)"), {"n": name, "v": value})
        else:
            value = int(row[0]) + 1
            conn.execute(text(f"UPDATE {SEQUENCE_TABLE} SET value = :v WHERE name = :n"), {"n": name, "v": value})
        return value

    def _initial_next(self, table: str | None, column: str, prefix: str, start: int) -> int:
        if not table or not self._db.has_table(table):
            return start
        highest = 0
        rows = self._db.query(f"SELECT {quote_ident(column)} AS v FROM {quote_ident(table)}")
        for row in rows:
            value = row["v"]
            if value is None:
                continue
            if isinstance(value, int):
                highest = max(highest, value)
                continue
            text_value = str(value)
            if prefix and not text_value.startswith(prefix):
                continue
            match = _TRAILING_INT.search(text_value)
            if match:
                highest = max(highest, int(match.group(1)))
        return max(highest + 1, start)

    def next_int(self, name: str, *, table: str | None = None, column: str = "id", prefix: str = "", start: int = 1) -> int:
        """Next integer of sequence ``name``.

        On first use the sequence continues after the highest existing value in ``table.column``
        (``table`` defaults to ``name``); if there is no such table it starts at ``start``.
        """
        from sqlalchemy import text

        exists = self._db.connection.execute(text(f"SELECT 1 FROM {SEQUENCE_TABLE} WHERE name = :n"), {"n": name}).first()
        initial = 0 if exists else self._initial_next(table if table is not None else name, column, prefix, start)
        return self._advance(name, initial)

    def next(self, name: str, *, prefix: str = "", width: int = 0, table: str | None = None, column: str = "id", start: int = 1) -> str:
        """Next string ID such as ``T-1043`` (``prefix='T-'``) or ``cust_0501`` (``width=4``)."""
        number = self.next_int(name, table=table, column=column, prefix=prefix, start=start)
        return f"{prefix}{number:0{width}d}" if width else f"{prefix}{number}"

    def token(self, namespace: str, length: int = 12) -> str:
        """Deterministic pseudo-random hex token (tracking numbers, payment references, …)."""
        counter = self._advance(f"token:{namespace}", 1)
        digest = hashlib.sha256(f"{self._seed}:{namespace}:{counter}".encode()).hexdigest()
        return digest[: max(4, min(length, 64))]


# --------------------------------------------------------------------------- context
def step_rng(seed: int, step_index: int) -> random.Random:
    digest = hashlib.sha256(f"rlgym:{seed}:{step_index}".encode()).digest()
    return random.Random(int.from_bytes(digest[:8], "big"))


class ToolContext:
    """Everything a tool may touch. Never use the system clock, ``uuid4`` or global ``random`` in a gym."""

    def __init__(
        self,
        *,
        db: GymDatabase,
        clock: FrozenClock,
        principal: Principal,
        seed: int = 0,
        limits: GymLimits | None = None,
    ) -> None:
        self.db = db
        self.principal = principal
        self.limits = limits or GymLimits()
        self.seed = seed
        self._clock = clock
        self.ids = IdGenerator(db, seed)
        self.rng = step_rng(seed, clock.step_index)
        self.events: list[dict[str, Any]] = []

    # -- time ---------------------------------------------------------------
    def now(self) -> datetime:
        return self._clock.now()

    def now_iso(self) -> str:
        return to_iso(self._clock.now())

    @property
    def step_index(self) -> int:
        return self._clock.step_index

    # -- logging --------------------------------------------------------------
    def log(self, event: str | Mapping[str, Any], **fields: Any) -> None:
        """Record a structured event on the trajectory."""
        payload: dict[str, Any] = {"event": event} if isinstance(event, str) else dict(event)
        payload.update(fields)
        payload.setdefault("at", self.now_iso())
        payload.setdefault("actor", self.principal.user_id)
        self.events.append(payload)

    def audit(self, table: str, row: Mapping[str, Any]) -> None:
        """Insert ``row`` into a gym-defined audit table and mirror it on the trajectory."""
        self.db.insert(table, row)
        self.log({"event": "audit", "table": table, **{k: v for k, v in row.items()}})

    # -- permissions ----------------------------------------------------------
    def require(self, *permissions: str, message: str | None = None) -> None:
        missing = [p for p in permissions if not self.principal.has(p)]
        if missing:
            raise ToolError(
                ErrorCode.PERMISSION_DENIED,
                message or f"Your role ({self.principal.role or 'unknown'}) is not allowed to do this.",
                {"missing_permissions": missing, "role": self.principal.role},
            )

    # -- pagination -----------------------------------------------------------
    def page_args(self, page: int | None, page_size: int | None) -> tuple[int, int, int]:
        """Normalise ``page`` / ``page_size`` → ``(page, size, offset)`` within the gym's limits."""
        page = 1 if page is None else int(page)
        size = self.limits.default_page_size if page_size is None else int(page_size)
        if page < 1:
            raise ToolError(ErrorCode.VALIDATION_ERROR, "page must be >= 1.", {"page": page})
        if size < 1 or size > self.limits.max_page_size:
            raise ToolError(
                ErrorCode.VALIDATION_ERROR,
                f"page_size must be between 1 and {self.limits.max_page_size}.",
                {"page_size": size},
            )
        return page, size, (page - 1) * size

    def paginate(
        self,
        sql: str,
        params: Mapping[str, Any] | None = None,
        *,
        key: str,
        order_by: str,
        page: int | None = None,
        page_size: int | None = None,
    ) -> dict[str, Any]:
        """Run ``sql`` paginated and return ``{key: rows, "_meta": {...}}``.

        ``sql`` is a complete ``SELECT`` without ``ORDER BY`` / ``LIMIT``; ``order_by`` must make the
        order total (end with a unique column) so pages are deterministic.
        """
        page, size, offset = self.page_args(page, page_size)
        bind = dict(params or {})
        total = int(self.db.scalar(f"SELECT COUNT(*) FROM ({sql}) AS _q", bind) or 0)
        rows = self.db.query(f"{sql} ORDER BY {order_by} LIMIT :_limit OFFSET :_offset", {**bind, "_limit": size, "_offset": offset})
        return {key: rows, "_meta": page_meta(page, size, total)}


def page_meta(page: int, page_size: int, total: int) -> dict[str, Any]:
    return {"page": page, "page_size": page_size, "total": total, "has_more": page * page_size < total}
