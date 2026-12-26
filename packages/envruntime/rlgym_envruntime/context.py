"""What a gym's tools take from the user the agent acts as.

Every episode has an *acting user* — a row of one of the gym's tables. Tools use that row in three
ways, and a gym may use none, one or all of them:

* **record scope** — the tools only reach records that carry one value of the acting user (in the
  ITSM gym: the organisation). Declared once in ``tools/bindings.json`` → ``scope``.
* **values for new records** — a record a tool creates gets a value of the acting user
  (``"defaults": {"org_id": "$principal.org_id"}``).
* **identity and role** — tools written as code check who is acting and which permissions the role
  grants.

This module reads the first two from the package's data files (no gym code runs) and reports the
third from the manifest, so that the platform can show and let people change the *context*.
"""

from __future__ import annotations

import json
from pathlib import PurePosixPath
from typing import Any

from .package import GymPackage

_CACHE: dict[str, dict[str, Any]] = {}


def _walk(node: Any, path: tuple[str, ...], found: list[tuple[tuple[str, ...], str]]) -> None:
    if isinstance(node, dict):
        for key, value in node.items():
            _walk(value, (*path, str(key)), found)
    elif isinstance(node, list):
        for value in node:
            _walk(value, path, found)
    elif isinstance(node, str) and node.startswith("$principal."):
        found.append((path, node.split(".", 1)[1]))


def _bindings(package: GymPackage) -> dict[str, Any] | None:
    file = package.root / PurePosixPath(package.manifest.runtime.entrypoint).parent / "bindings.json"
    if not file.is_file():
        return None
    try:
        data = json.loads(file.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None
    return data if isinstance(data, dict) else None


def context_spec(package: GymPackage) -> dict[str, Any]:
    """How the tools of ``package`` depend on the acting user (see the module text)."""
    cached = _CACHE.get(package.package_hash)
    if cached is not None:
        return cached
    manifest = package.manifest
    bindings = _bindings(package)
    fields: dict[str, dict[str, Any]] = {}

    def entry(name: str) -> dict[str, Any]:
        return fields.setdefault(name, {"field": name, "restricts_records": False, "column": None, "new_record_tools": 0, "filter_tools": 0})

    scope: dict[str, Any] | None = None
    identity_tools = 0
    coded_tools = 0
    tools = {}
    if bindings is not None:
        tools = bindings.get("tools") if isinstance(bindings.get("tools"), dict) else {k: v for k, v in bindings.items() if k not in ("scope", "tables") and isinstance(v, dict)}
        declared = bindings.get("scope")
        if isinstance(declared, dict) and declared.get("column"):
            value = declared.get("value")
            name = value.split(".", 1)[1] if isinstance(value, str) and value.startswith("$principal.") else None
            scope = {
                "column": str(declared["column"]),
                "field": name,
                "fixed_value": None if name else value,
                "except": sorted(declared.get("except") or []),
                "tables": sorted(declared.get("tables") or []),
                "unscoped_tools": sorted(tool for tool, spec in tools.items() if spec.get("unscoped")),
            }
            if name and name != "id":
                item = entry(name)
                item["restricts_records"], item["column"] = True, str(declared["column"])
        for spec in tools.values():
            if spec.get("op") == "handler":
                coded_tools += 1
            found: list[tuple[tuple[str, ...], str]] = []
            _walk(spec, (), found)
            seen: set[tuple[str, str]] = set()
            uses_identity = False
            for path, name in found:
                if name == "id":
                    uses_identity = True
                    continue
                kind = "new_record_tools" if {"defaults", "set"} & set(path) else "filter_tools"
                if (name, kind) not in seen:
                    seen.add((name, kind))
                    entry(name)[kind] += 1
            identity_tools += uses_identity
    spec_out = {
        "principal_table": manifest.environment.acting_principal.table,
        "declarative": bindings is not None,
        "scope": scope,
        "fields": sorted(fields.values(), key=lambda item: (not item["restricts_records"], item["field"])),
        "identity_tools": identity_tools,
        "coded_tools": coded_tools,
        "tool_count": len(tools),
        "roles": {role: list(permissions) for role, permissions in manifest.environment.roles.items()},
    }
    if len(_CACHE) > 64:
        _CACHE.clear()
    _CACHE[package.package_hash] = spec_out
    return spec_out


def context_fields(package: GymPackage) -> list[str]:
    """Names of the acting user's fields the tools depend on (the ones a context may replace)."""
    return [item["field"] for item in context_spec(package)["fields"]]


def context_values(package: GymPackage, record: Any) -> dict[str, Any]:
    """The value each context field has for an acting user (``record`` is the user's row as the tools see it)."""
    return {name: record.get(name) for name in context_fields(package)}


def display_name(record: Any) -> str | None:
    """A readable name for an acting user whose table has no single name column."""
    for key in ("name", "full_name", "fullName", "display_name", "displayName"):
        if record.get(key):
            return str(record[key])
    parts = [str(record.get(key) or "").strip() for key in ("first_name", "firstName", "last_name", "lastName")]
    joined = " ".join(part for part in parts if part)
    return joined or next((str(record[key]) for key in ("user_name", "username") if record.get(key)), None)
