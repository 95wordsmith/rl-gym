"""The context of a gym: who the agent acts as, and what that lets the tools reach.

A gym's tools work "as" one user of the gym's database. Depending on the gym, that user decides which
records can be read at all (the ITSM gym only shows the user's organisation), which value new records
get, and which actions the role allows. This module answers, for one seed database of a gym:

* which fields of the acting user the tools depend on, and which values exist (``describe``);
* which users one can act as (``users``);
* who a given choice resolves to and how many records it can reach (``preview``);

and stores the default for a seed database (``set_default``). Everything here reads the seed
database's template; nothing runs gym code and nothing is written to a database.
"""

from __future__ import annotations

import asyncio
import re
from types import SimpleNamespace
from typing import Any

from rlgym_core import ActingPrincipal
from rlgym_envruntime import EpisodeConfigError, GymPackage, open_sqlite, principal_summary
from rlgym_envruntime.context import context_spec, context_values, display_name
from rlgym_sdk.declarative.schema import read_schema
from rlgym_sdk.declarative.toolkit import Toolkit
from sqlalchemy.ext.asyncio import AsyncSession

from ..context import PlatformContext
from ..db_mgmt import seeds as seed_service
from ..errors import Invalid
from .service import explorable_package

#: Columns that are never sent to the browser, whatever the gym calls them.
_SECRET = re.compile(r"token|secret|password|passwd|hash|api_?key|nonce|salt|ssn|embedding", re.IGNORECASE)
_NAME_COLUMNS = ("name", "full_name", "fullName", "display_name", "displayName", "user_name", "username", "title", "label", "email")
_ROLE_COLUMNS = ("role", "user_type", "userType", "type")
MAX_VALUES = 200
MAX_USERS = 100


def _q(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def _columns(db: Any, table: str) -> list[str]:
    return [row["name"] for row in db.query(f"PRAGMA table_info({_q(table)})")]


def _key_column(db: Any, table: str) -> str:
    rows = sorted((row for row in db.query(f"PRAGMA table_info({_q(table)})") if row["pk"]), key=lambda row: row["pk"])
    return rows[0]["name"] if rows else "id"


def _name_expression(columns: list[str], alias: str = "") -> str | None:
    """SQL for a readable name of a row: its name column, or first and last name."""
    prefix = f"{alias}." if alias else ""
    for candidate in _NAME_COLUMNS[:6]:
        if candidate in columns:
            return prefix + _q(candidate)
    first = next((c for c in ("first_name", "firstName") if c in columns), None)
    last = next((c for c in ("last_name", "lastName") if c in columns), None)
    if first and last:
        return f"TRIM(COALESCE({prefix}{_q(first)}, '') || ' ' || COALESCE({prefix}{_q(last)}, ''))"
    for candidate in _NAME_COLUMNS[6:]:
        if candidate in columns:
            return prefix + _q(candidate)
    return None


def _user_name_expression(columns: list[str]) -> str | None:
    """People are best named by first and last name when the table has both."""
    first = next((c for c in ("first_name", "firstName") if c in columns), None)
    last = next((c for c in ("last_name", "lastName") if c in columns), None)
    if first and last and not any(c in columns for c in ("name", "full_name", "fullName", "display_name", "displayName")):
        return f"TRIM(COALESCE({_q(first)}, '') || ' ' || COALESCE({_q(last)}, ''))"
    return _name_expression(columns)


class _Seed:
    """One seed database opened read-only, with what this module needs to know about the gym."""

    def __init__(self, platform: PlatformContext, package: GymPackage, seed_id: str | None) -> None:
        self.platform, self.package = platform, package
        self.seed = seed_service.get_seed(platform, package, seed_id)
        self.handle = open_sqlite(seed_service.template_path(platform, package, self.seed), read_only=True)
        self.db = self.handle.db
        self.spec = context_spec(package)
        self.table = self.spec["principal_table"]
        if not self.db.has_table(self.table):
            self.close()
            raise Invalid(f"This database has no table {self.table!r} (the table of the gym's acting user).")
        self.columns = _columns(self.db, self.table)
        self.key = _key_column(self.db, self.table)
        self.name = _user_name_expression(self.columns)
        self.role = next((c for c in _ROLE_COLUMNS if c in self.columns), None)
        self.fields = [item for item in self.spec["fields"] if item["field"] in self.columns]

    def close(self) -> None:
        self.handle.close()

    # ------------------------------------------------------------------ the acting user
    def resolve(self, principal: ActingPrincipal | None) -> Any:
        return self.platform.envs.principal_of(self.db, self.package, principal)

    def summary(self, principal: Any) -> dict[str, Any]:
        summary = principal_summary(principal)
        record = principal.record
        if not summary.get("name") and display_name(record):
            summary["name"] = display_name(record)
        return {**summary, "context": context_values(self.package, record)}

    def source(self, principal: Any) -> str:
        """Where the default acting user comes from."""
        manifest_default = self.package.manifest.environment.acting_principal
        configured = self.platform.envs.seeds.context_default(self.package, self.seed.id)
        if configured is not None and configured.user_ref == principal.user_ref:
            return "configured"
        if self.seed.acting_principal is not None and self.seed.acting_principal.user_ref == principal.user_ref:
            return "seed"
        return "gym" if manifest_default.user_ref == principal.user_ref else "fallback"

    # ------------------------------------------------------------------ what a context can reach
    def visibility(self, principal: Any) -> dict[str, Any] | None:
        """Per table: rows in the database and rows the tools can reach as ``principal``.

        Only gyms that declare a record scope have an answer the platform can compute; ``None``
        otherwise (their rules, if any, live in the tools' code).
        """
        scope = self.spec["scope"]
        if not scope:
            return None
        declared = {"column": scope["column"], "value": f"$principal.{scope['field']}" if scope["field"] else scope["fixed_value"], "except": scope["except"], "tables": scope["tables"]}
        toolkit = Toolkit(SimpleNamespace(db=self.db, principal=principal), read_schema(self.db), {}, scope=declared)  # type: ignore[arg-type]
        tables = []
        for table in sorted(toolkit.schema.tables):
            if table.startswith("_") or table.startswith("sqlite_"):
                continue
            total = int(self.db.scalar(f"SELECT COUNT(*) FROM {_q(table)}") or 0)
            params: dict[str, Any] = {}

            def bind(value: Any, params: dict[str, Any] = params) -> str:
                name = f"s{len(params)}"
                params[name] = value
                return f":{name}"

            condition = toolkit.scope_condition(table, bind)
            visible = int(self.db.scalar(f"SELECT COUNT(*) FROM {_q(table)} WHERE {condition}", **params) or 0) if condition else total
            tables.append({"table": table, "total": total, "visible": visible, "restricted": condition is not None})
        restricted = [item for item in tables if item["restricted"]]
        return {
            "tables": tables,
            "restricted_tables": len(restricted),
            "total": sum(item["total"] for item in restricted),
            "visible": sum(item["visible"] for item in restricted),
        }

    # ------------------------------------------------------------------ values of one context field
    def values(self, field: dict[str, Any]) -> dict[str, Any]:
        name = field["field"]
        users = {row["v"]: row["n"] for row in self.db.query(f"SELECT {_q(name)} AS v, COUNT(*) AS n FROM {_q(self.table)} GROUP BY 1")}
        labels: dict[Any, str] = {}
        lookup = None
        for row in self.db.query(f"PRAGMA foreign_key_list({_q(self.table)})"):
            if row["from"] == name and self.db.has_table(row["table"]):
                target_columns = _columns(self.db, row["table"])
                target_key = row["to"] or _key_column(self.db, row["table"])
                expression = _name_expression(target_columns)
                if expression:
                    lookup = row["table"]
                    for item in self.db.query(f"SELECT {_q(target_key)} AS k, {expression} AS label FROM {_q(row['table'])} LIMIT 5000"):
                        labels[item["k"]] = str(item["label"]) if item["label"] not in (None, "") else ""
                    for key in labels:
                        users.setdefault(key, 0)
                break
        records: dict[Any, int] = {}
        if field["restricts_records"] and field.get("column"):
            schema = read_schema(self.db)
            for table, info in schema.tables.items():
                column = info.find(field["column"])
                if column is None or table == self.table or table == lookup:
                    continue
                for row in self.db.query(f"SELECT {_q(column)} AS v, COUNT(*) AS n FROM {_q(table)} GROUP BY 1"):
                    records[row["v"]] = records.get(row["v"], 0) + row["n"]
        ordered = sorted(users, key=lambda value: (-(records.get(value, 0)), -users[value], str(value)))
        values = [
            {"value": value, "label": labels.get(value) or None, "users": users[value], "records": records.get(value) if records else None}
            for value in ordered
            if value is not None
        ]
        return {**field, "lookup_table": lookup, "value_count": len(values), "values": values[:MAX_VALUES]}


def _work(platform: PlatformContext, package: GymPackage, seed_id: str | None, work: Any) -> Any:
    seed = _Seed(platform, package, seed_id)
    try:
        return work(seed)
    finally:
        seed.close()


def _principal(data: dict[str, Any] | None) -> ActingPrincipal | None:
    if not data or not data.get("user_ref"):
        return None
    try:
        return ActingPrincipal(user_ref=str(data["user_ref"]).strip(), role=data.get("role") or None, context=data.get("context") or None)
    except ValueError as exc:
        raise Invalid(f"Invalid context: {exc}", details={"field": "principal"}) from exc


# --------------------------------------------------------------------------- describe
def _describe(seed: _Seed) -> dict[str, Any]:
    configured = seed.platform.envs.seeds.context_default(seed.package, seed.seed.id)
    try:
        principal = seed.resolve(None)
        default: dict[str, Any] = {**seed.summary(principal), "source": seed.source(principal), "visibility": seed.visibility(principal)}
    except EpisodeConfigError as exc:
        default = {"error": str(exc)}
    manifest_default = seed.package.manifest.environment.acting_principal
    role_values = [row["v"] for row in seed.db.query(f"SELECT DISTINCT {_q(seed.role)} AS v FROM {_q(seed.table)} WHERE {_q(seed.role)} IS NOT NULL ORDER BY 1 LIMIT 50")] if seed.role else []
    return {
        "gym_id": seed.package.id,
        "version": seed.package.version,
        "seed_id": seed.seed.id,
        "seed_name": seed.seed.name,
        "principal_table": seed.table,
        "key_column": seed.key,
        "role_column": seed.role,
        "role_values": role_values,
        "user_count": int(seed.db.scalar(f"SELECT COUNT(*) FROM {_q(seed.table)}") or 0),
        "declarative": seed.spec["declarative"],
        "scope": seed.spec["scope"],
        "identity_tools": seed.spec["identity_tools"],
        "coded_tools": seed.spec["coded_tools"],
        "tool_count": seed.spec["tool_count"],
        "roles": seed.spec["roles"],
        "fields": [seed.values(field) for field in seed.fields],
        "default": default,
        "configured": configured.model_dump(mode="json", exclude={"fallback_query"}) if configured else None,
        "gym_default": {"user_ref": manifest_default.user_ref, "role": manifest_default.role, "has_fallback": bool(manifest_default.fallback_query)},
    }


async def describe(platform: PlatformContext, session: AsyncSession, gym_id: str, version: str | None = None, seed_id: str | None = None) -> dict[str, Any]:
    package = await explorable_package(platform, session, gym_id, version)
    return await asyncio.to_thread(_work, platform, package, seed_id, _describe)


# --------------------------------------------------------------------------- users one can act as
def _users(seed: _Seed, q: str, field: str | None, value: str | None, limit: int, offset: int) -> dict[str, Any]:
    where, params = [], {}
    if q.strip():
        text = "%" + q.strip().lower().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        searched = [f"LOWER(CAST({_q(seed.key)} AS TEXT)) LIKE :q ESCAPE '\\'"]
        if seed.name:
            searched.append(f"LOWER({seed.name}) LIKE :q ESCAPE '\\'")
        if "email" in seed.columns:
            searched.append("LOWER(\"email\") LIKE :q ESCAPE '\\'")
        where.append("(" + " OR ".join(searched) + ")")
        params["q"] = text
    if field:
        if field not in [item["field"] for item in seed.fields] and field != seed.role:
            raise Invalid(f"{field!r} is not a context field of this gym.", details={"field": "field"})
        where.append(f"CAST({_q(field)} AS TEXT) = :value")
        params["value"] = "" if value is None else str(value)
    clause = (" WHERE " + " AND ".join(where)) if where else ""
    total = int(seed.db.scalar(f"SELECT COUNT(*) FROM {_q(seed.table)}{clause}", **params) or 0)
    wanted = [seed.key, *(item["field"] for item in seed.fields)]
    if seed.role:
        wanted.append(seed.role)
    for extra in ("email", "active", "is_active", "status"):
        if extra in seed.columns:
            wanted.append(extra)
    columns = ", ".join(_q(column) for column in dict.fromkeys(wanted) if not _SECRET.search(column))
    name = f", {seed.name} AS __name" if seed.name else ""
    order = "__name, " if seed.name else ""
    rows = seed.db.query(
        f"SELECT {columns}{name} FROM {_q(seed.table)}{clause} ORDER BY {order}{_q(seed.key)} LIMIT :limit OFFSET :offset",
        **params, limit=max(1, min(limit, MAX_USERS)), offset=max(0, offset),
    )
    items = []
    for row in rows:
        items.append(
            {
                "user_ref": f"{seed.table}:{row[seed.key]}",
                "id": row[seed.key],
                "name": row.get("__name") or None,
                "email": row.get("email"),
                "role": row.get(seed.role) if seed.role else None,
                "active": next((row[c] for c in ("active", "is_active") if c in row), None),
                "status": row.get("status"),
                "context": {item["field"]: row.get(item["field"]) for item in seed.fields},
            }
        )
    return {"items": items, "total": total, "limit": limit, "offset": offset}


async def users(
    platform: PlatformContext,
    session: AsyncSession,
    gym_id: str,
    *,
    version: str | None = None,
    seed_id: str | None = None,
    q: str = "",
    field: str | None = None,
    value: str | None = None,
    limit: int = 25,
    offset: int = 0,
) -> dict[str, Any]:
    package = await explorable_package(platform, session, gym_id, version)
    return await asyncio.to_thread(_work, platform, package, seed_id, lambda seed: _users(seed, q, field, value, limit, offset))


# --------------------------------------------------------------------------- preview of one choice
def _preview(seed: _Seed, principal: ActingPrincipal | None) -> dict[str, Any]:
    try:
        resolved = seed.resolve(principal)
    except EpisodeConfigError as exc:
        return {"ok": False, "error": str(exc)}
    stored = seed.db.get(seed.table, resolved.user_id, column=seed.key) or {}
    changed = sorted(key for key in (principal.context or {}) if stored.get(key) != resolved.record.get(key)) if principal else []
    return {
        "ok": True,
        "is_default": principal is None,
        "source": seed.source(resolved) if principal is None else "chosen",
        "principal": seed.summary(resolved),
        "permissions": sorted(resolved.permissions),
        "replaced": changed,
        "visibility": seed.visibility(resolved),
    }


async def preview(platform: PlatformContext, session: AsyncSession, gym_id: str, *, version: str | None = None, seed_id: str | None = None, principal: dict[str, Any] | None = None) -> dict[str, Any]:
    package = await explorable_package(platform, session, gym_id, version)
    chosen = _principal(principal)
    return await asyncio.to_thread(_work, platform, package, seed_id, lambda seed: _preview(seed, chosen))


# --------------------------------------------------------------------------- the default of a seed database
async def set_default(platform: PlatformContext, session: AsyncSession, gym_id: str, *, seed_id: str | None, principal: dict[str, Any] | None) -> dict[str, Any]:
    """Configure who episodes on one seed database act as when nothing else is chosen (``None`` clears it)."""
    package = await explorable_package(platform, session, gym_id, None)
    chosen = _principal(principal)

    def work(seed: _Seed) -> dict[str, Any]:
        if chosen is not None:
            checked = _preview(seed, chosen)
            if not checked["ok"]:
                raise Invalid(checked["error"], details={"field": "principal"})
        platform.envs.seeds.set_context_default(package, seed.seed.id, chosen)
        return _describe(seed)

    return await asyncio.to_thread(_work, platform, package, seed_id, work)
