"""A gym as one file to hand to somebody outside: its starting database, the schema and the tools (D-111).

The package is a ZIP made on request and stored nowhere:

    README.md               what is in the package, in plain words
    manifest.json           gym, version, hashes, the seed database, every file with size and SHA-256
    database/<seed>.sqlite  the starting database, as episodes of the gym begin with it
    database/schema.sql     the statements that create its tables, indexes, views and triggers
    database/schema.json    tables, columns, keys and row counts
    tools/tools.json        every tool with its description and its input and output schema
    tools/TOOLS.md          the same as a readable list
    gym/…                   the gym's description, the instructions and the default system message

Columns a gym marks as private (tokens, password hashes, bank numbers: ``tables.<table>.hide`` in its
``tools/bindings.json``) are blanked in the copy unless an administrator asks for the exact file. Blanking
works on a private copy; the platform's own database file is opened read-only and never changed. No gym code
runs here, and tasks, golden solutions and verifiers are not part of the package.
"""

from __future__ import annotations

import hashlib
import io
import json
import re
import sqlite3
import tempfile
import zipfile
from contextlib import closing
from pathlib import Path
from typing import Any

from rlgym_envruntime import GymPackage, GymPackageError, SeedNotFound, UntrustedPackageError

from ..context import PlatformContext
from ..db import utcnow
from ..errors import Conflict, Invalid, NotFound
from . import service

PARTS = ("database", "schema", "tools", "docs")
SECRETS = ("hidden", "kept")
_NUMERIC = re.compile(r"INT|REAL|FLOA|DOUB|NUM|DEC|BOOL", re.IGNORECASE)


def _quote(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def read_parts(parts: str | None) -> list[str]:
    wanted = [part.strip() for part in (parts or ",".join(PARTS)).split(",") if part.strip()]
    unknown = sorted(set(wanted) - set(PARTS))
    if unknown or not wanted:
        raise Invalid(f"A hand-over package is made of: {', '.join(PARTS)}.", details={"code": "PARTS", "unknown": unknown})
    return [part for part in PARTS if part in wanted]


def private_columns(package: GymPackage) -> dict[str, list[str]]:
    """Columns the gym's tools never return, by table, as the gym declares them. Empty when it declares none."""
    path = package.root / "tools" / "bindings.json"
    try:
        tables = json.loads(path.read_text(encoding="utf-8")).get("tables") if path.is_file() else None
    except (OSError, ValueError, AttributeError):
        tables = None
    found: dict[str, list[str]] = {}
    for table, options in (tables or {}).items() if isinstance(tables, dict) else ():
        hide = options.get("hide") if isinstance(options, dict) else None
        if isinstance(hide, list) and hide:
            found[str(table)] = [str(column) for column in hide]
    return found


def _copy(source: Path, dest: Path) -> None:
    """A consistent copy of a SQLite file that may be in use; the source is opened read-only."""
    with closing(sqlite3.connect(f"{source.as_uri()}?mode=ro", uri=True)) as origin, closing(sqlite3.connect(dest)) as target:
        origin.backup(target)
        target.execute("PRAGMA journal_mode = DELETE")
        target.commit()


def _blank(path: Path, private: dict[str, list[str]]) -> list[dict[str, Any]]:
    """Replace the values of private columns in the copy at ``path``; says what was blanked.

    Text becomes ``hidden-<row number>`` (so NOT NULL and UNIQUE still hold), numbers become NULL or 0, and an
    empty value stays empty. Triggers are taken off while this runs and put back unchanged, and the file is
    rebuilt afterwards so that the old values are not left in unused pages.
    """
    done: list[dict[str, Any]] = []
    with closing(sqlite3.connect(path)) as db:
        db.execute("PRAGMA trusted_schema = OFF")
        db.execute("PRAGMA foreign_keys = OFF")
        tables = {row[0].lower(): row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        triggers = [(row[0], row[1]) for row in db.execute("SELECT name, sql FROM sqlite_master WHERE type = 'trigger' AND sql IS NOT NULL")]
        for name, _ in triggers:
            db.execute(f"DROP TRIGGER {_quote(name)}")
        for wanted_table, wanted_columns in private.items():
            table = tables.get(wanted_table.lower())
            if table is None:
                continue
            columns = {row[1].lower(): row for row in db.execute(f"PRAGMA table_info({_quote(table)})")}
            for wanted in wanted_columns:
                column = columns.get(wanted.lower())
                if column is None:
                    continue
                name, declared, not_null = column[1], column[2] or "", bool(column[3])
                if _NUMERIC.search(declared):
                    attempts = ["0" if not_null else "NULL"]
                else:
                    attempts = ["'hidden-' || rowid", "'hidden'"]
                for value in attempts:
                    try:
                        changed = db.execute(f"UPDATE {_quote(table)} SET {_quote(name)} = {value} WHERE {_quote(name)} IS NOT NULL").rowcount
                        break
                    except sqlite3.Error:
                        continue
                else:
                    raise Conflict(
                        f"The private column {table}.{name} could not be blanked, so the database was not handed out.",
                        details={"code": "CANNOT_BLANK", "table": table, "column": name},
                    )
                done.append({"table": table, "column": name, "rows": changed})
        for _, sql in triggers:
            db.execute(sql)
        db.commit()
        db.execute("VACUUM")
    return done


def _ddl(path: Path) -> str:
    order = "CASE type WHEN 'table' THEN 0 WHEN 'index' THEN 1 WHEN 'view' THEN 2 ELSE 3 END"
    with closing(sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True)) as db:
        rows = db.execute(f"SELECT sql FROM sqlite_master WHERE sql IS NOT NULL AND name NOT LIKE 'sqlite_%' ORDER BY {order}, name").fetchall()
    return "\n\n".join(row[0].rstrip().rstrip(";") + ";" for row in rows) + "\n"


def _tools_markdown(package: GymPackage, tools: list[dict[str, Any]]) -> str:
    lines = [f"# Tools of {package.manifest.name} ({len(tools)})", "", "The exact definitions are in `tools.json`.", ""]
    for tool in tools:
        lines += [f"## `{tool['name']}`", "", (tool.get("description") or "").strip() or "No description.", ""]
        lines.append("Changes data: " + ("no (read-only)" if tool.get("read_only") else "yes"))
        lines.append("")
        if tool.get("parameters"):
            lines += ["| Input | Type | Required | Meaning |", "|---|---|---|---|"]
            for parameter in tool["parameters"]:
                meaning = " ".join(str(parameter.get("description") or "").split()).replace("|", "\\|")
                kind = parameter.get("type")
                lines.append(f"| `{parameter['name']}` | {', '.join(kind) if isinstance(kind, list) else kind or ''} | {'yes' if parameter.get('required') else 'no'} | {meaning} |")
            lines.append("")
        else:
            lines += ["Takes no input.", ""]
    return "\n".join(lines)


def _readme(manifest: dict[str, Any]) -> str:
    gym, database = manifest["gym"], manifest.get("database")
    lines = [
        f"# {gym['name']} - hand-over package",
        "",
        f"Gym `{gym['id']}`, version {gym['version']}. Made on {manifest['generated_at']}.",
        "",
        (gym.get("description") or "").strip(),
        "",
        "## What is in this package",
        "",
    ]
    told = {
        "database": f"- `database/{(database or {}).get('seed_id', 'seed')}.sqlite` - the starting database (SQLite 3). Every episode of the gym begins with a private copy of it.",
        "schema": "- `database/schema.sql` - the statements that create the tables, indexes, views and triggers.\n- `database/schema.json` - tables, columns, keys and the number of rows in each table.",
        "tools": "- `tools/tools.json` - every tool an agent can call, with its description and its input and output schema (JSON Schema).\n- `tools/TOOLS.md` - the same as a readable list.",
        "docs": "- `gym/` - the gym's own description, the instructions for agents and the default system message.",
    }
    lines += [told[part] for part in manifest["parts"]]
    lines += ["- `manifest.json` - versions, hashes, and every file with its size and SHA-256.", ""]
    if database:
        lines += ["## The database", "", f"Seed database: **{database['seed_name']}** (`{database['seed_id']}`), {database['total_rows']} rows in {database['tables']} tables."]
        if database.get("initial_time"):
            lines.append(f"The gym's clock starts at {database['initial_time']}.")
        lines.append("")
        if database.get("unavailable"):
            lines += [f"The database file is not included: {database['unavailable']}", ""]
        elif database["secrets"] == "kept":
            lines += ["This is the exact file the platform uses, including columns the gym marks as private. Treat it accordingly.", ""]
            if database["private_columns"]:
                lines += ["Private columns: " + ", ".join(f"`{table}.{column}`" for table, columns in database["private_columns"].items() for column in columns) + ".", ""]
        elif database["blanked"]:
            lines += [
                "Columns the gym marks as private (tokens, password hashes, account numbers) were blanked in this copy: text reads",
                "`hidden-<row number>`, numbers are empty. The tools never return these columns. Everything else is as the platform",
                "uses it. Because of the blanked values, a fingerprint of this file differs from the platform's own.",
                "",
                "| Table | Column | Rows blanked |",
                "|---|---|---|",
                *[f"| `{item['table']}` | `{item['column']}` | {item['rows']} |" for item in database["blanked"]],
                "",
            ]
        else:
            lines += ["The gym marks no column as private; the file is the one the platform uses.", ""]
    lines += [
        "## What is not in this package",
        "",
        "Tasks, their golden solutions and verifiers, runs and results are not included. The code behind the tools is not included",
        "either: `tools.json` says what each tool takes and returns, not how it is built.",
        "",
    ]
    return "\n".join(lines)


def build(
    platform: PlatformContext, package: GymPackage, *, seed_id: str | None = None, parts: list[str], secrets: str = "hidden", system_message: str | None = None
) -> tuple[str, bytes, dict[str, Any]]:
    """The package as ``(file name, ZIP bytes, manifest)``. Blocking: run it in a thread.

    ``system_message`` is the one in force on this platform when it differs from the gym's own.
    """
    if secrets not in SECRETS:
        raise Invalid("Private columns are either 'hidden' or 'kept'.", details={"code": "SECRETS"})
    try:
        seed = platform.envs.seeds.get(package, seed_id)
    except SeedNotFound:
        raise NotFound(f"Gym {package.id!r} has no seed database {seed_id!r}.") from None
    files: dict[str, bytes] = {}
    manifest: dict[str, Any] = {
        "kind": "rlgym.handover",
        "format": 1,
        "generated_at": utcnow().replace(microsecond=0).isoformat(),
        "gym": {
            "id": package.id,
            "name": package.manifest.name,
            "version": package.version,
            "description": package.manifest.description,
            "domain": package.manifest.domain,
            "package_hash": package.package_hash,
        },
        "parts": parts,
    }

    if "database" in parts or "schema" in parts:
        facts = service._template_facts(platform, package, seed.id)
        private = private_columns(package)
        database: dict[str, Any] = {
            "seed_id": seed.id,
            "seed_name": seed.name,
            "engine": "sqlite",
            "initial_time": facts.get("initial_time"),
            "acting_user": facts.get("principal"),
            "tables": len((facts.get("schema") or {}).get("tables", [])),
            "total_rows": facts.get("total_rows", 0),
            "secrets": secrets,
            "private_columns": private,
            "blanked": [],
        }
        manifest["database"] = database
        if not facts.get("available"):
            database["unavailable"] = facts.get("reason") or "The database has not been built yet."
        else:
            try:
                source = platform.envs.template_path(package, seed.id)
            except (UntrustedPackageError, GymPackageError) as exc:
                raise Conflict(f"The database of {package.id!r} is not available: {exc}") from exc
            with tempfile.TemporaryDirectory(prefix="rlgym-handover-") as folder:
                copy = Path(folder) / "copy.sqlite"
                _copy(source, copy)
                if secrets == "hidden" and private:
                    database["blanked"] = _blank(copy, private)
                if "schema" in parts:
                    files["database/schema.sql"] = _ddl(copy).encode("utf-8")
                    files["database/schema.json"] = json.dumps(facts["schema"], indent=2, ensure_ascii=False, default=str).encode("utf-8")
                if "database" in parts:
                    files[f"database/{seed.id}.sqlite"] = copy.read_bytes()

    if "tools" in parts:
        tools = service.list_tools(package)
        manifest["tools"] = len(tools)
        files["tools/tools.json"] = json.dumps(
            [{key: tool[key] for key in ("name", "description", "read_only", "idempotent", "paginated", "permissions", "input_schema", "output_schema", "examples")} for tool in tools],
            indent=2,
            ensure_ascii=False,
            default=str,
        ).encode("utf-8")
        files["tools/TOOLS.md"] = _tools_markdown(package, tools).encode("utf-8")

    if "docs" in parts:
        for name, text in (("gym/README.md", package.readme), ("gym/instructions.md", package.instructions), ("gym/system_message.md", system_message or package.system_message)):
            if text and text.strip():
                files[name] = (text.strip() + "\n").encode("utf-8")

    manifest["files"] = [{"path": name, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()} for name, data in sorted(files.items())]
    files["README.md"] = _readme(manifest).encode("utf-8")
    files["manifest.json"] = json.dumps(manifest, indent=2, ensure_ascii=False, default=str).encode("utf-8")

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name in sorted(files):
            archive.writestr(name, files[name])
    suffix = "" if secrets == "hidden" else "-exact"
    return f"{package.id}-{package.version}-{seed.id}-handover{suffix}.zip", buffer.getvalue(), manifest
