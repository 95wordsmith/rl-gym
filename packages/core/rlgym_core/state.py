"""State inspection contracts: schema description and row-level diffs (spec §5)."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import Field

from .common import Record
from .episode import StateDiffSummary, TableChangeCounts


class ColumnInfo(Record):
    name: str
    type: str = ""
    nullable: bool = True
    primary_key: bool = False
    default: str | None = None


class ForeignKeyInfo(Record):
    columns: list[str]
    referred_table: str
    referred_columns: list[str]


class TableInfo(Record):
    name: str
    columns: list[ColumnInfo] = Field(default_factory=list)
    primary_key: list[str] = Field(default_factory=list)
    foreign_keys: list[ForeignKeyInfo] = Field(default_factory=list)
    row_count: int | None = None


class SchemaInfo(Record):
    engine: str = "sqlite"
    tables: list[TableInfo] = Field(default_factory=list)

    def table(self, name: str) -> TableInfo | None:
        return next((t for t in self.tables if t.name == name), None)


class RowChange(Record):
    table: str
    op: Literal["insert", "update", "delete"]
    #: Scalar for single-column primary keys, list otherwise.
    pk: Any
    before: dict[str, Any] | None = None
    after: dict[str, Any] | None = None
    changed_columns: list[str] = Field(default_factory=list)

    @property
    def row(self) -> dict[str, Any]:
        """The row a matcher applies to: new row for insert/update, old row for delete."""
        return (self.after if self.op != "delete" else self.before) or {}


class StateDiff(Record):
    changes: list[RowChange] = Field(default_factory=list)
    summary: StateDiffSummary = Field(default_factory=StateDiffSummary)
    initial_hash: str | None = None
    final_hash: str | None = None
    #: True when the row listing was capped (summary counts stay exact).
    truncated: bool = False

    @classmethod
    def from_changes(cls, changes: list[RowChange], **kwargs: Any) -> StateDiff:
        return cls(changes=changes, summary=summarize_changes(changes), **kwargs)


def summarize_changes(changes: list[RowChange]) -> StateDiffSummary:
    tables: dict[str, TableChangeCounts] = {}
    for change in changes:
        counts = tables.setdefault(change.table, TableChangeCounts())
        if change.op == "insert":
            counts.inserted += 1
        elif change.op == "update":
            counts.updated += 1
        else:
            counts.deleted += 1
    return StateDiffSummary(tables=dict(sorted(tables.items())), total_changes=len(changes))
