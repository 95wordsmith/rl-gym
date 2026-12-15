"""SQLite backend: connections, template building and per-instance copies (spec §5)."""

from __future__ import annotations

import hashlib
import json
import os
import random
import re
import shutil
import sqlite3
import threading
import uuid
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from rlgym_core import INTERNAL_TABLE_PREFIX, ActingPrincipal, SeedDatabaseSpec, to_iso
from rlgym_sdk import GymDatabase, ensure_internal_tables
from sqlalchemy import create_engine
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.pool import NullPool

from .package import GymPackage, GymPackageError
from .seedsql import freeze_time, run_script

BUSY_TIMEOUT_SECONDS = 15
_build_lock = threading.Lock()
#: Facts about the seed a database was built from (travels with every copy and snapshot of it).
SEED_INFO_TABLE = f"{INTERNAL_TABLE_PREFIX}seed"


def _connect_raw(path: Path, *, read_only: bool, create: bool = False) -> sqlite3.Connection:
    mode = "ro" if read_only else ("rwc" if create else "rw")
    uri = f"{Path(path).resolve().as_uri()}?mode={mode}"
    conn = sqlite3.connect(uri, uri=True, timeout=BUSY_TIMEOUT_SECONDS, check_same_thread=False)
    conn.execute("PRAGMA foreign_keys = ON")
    if read_only:
        conn.execute("PRAGMA query_only = ON")
    else:
        # Episode databases are disposable working copies: stay safe against process crashes
        # (rollback journal) but skip the per-commit fsync, which dominates step time (D-22).
        conn.execute("PRAGMA synchronous = OFF")
    return conn


def sqlite_engine(path: Path, *, read_only: bool = False, create: bool = False) -> Engine:
    """Engine bound to exactly one SQLite file. ``NullPool`` → no lingering file handles."""
    return create_engine(
        "sqlite://",
        creator=lambda: _connect_raw(path, read_only=read_only, create=create),
        poolclass=NullPool,
    )


@dataclass
class DbHandle:
    """An open database: dispose it to release the file."""

    engine: Engine
    connection: Connection
    db: GymDatabase
    path: Path | None = None

    def close(self) -> None:
        try:
            self.connection.close()
        finally:
            self.engine.dispose()

    def set_timeout(self, seconds: float | None) -> None:
        """Abort statements that run longer than ``seconds`` (SQLite progress handler)."""
        import time

        raw = self.connection.connection.driver_connection
        if seconds is None:
            raw.set_progress_handler(None, 0)
            return
        deadline = time.monotonic() + seconds
        raw.set_progress_handler(lambda: 1 if time.monotonic() > deadline else 0, 10_000)


def open_sqlite(path: Path, *, read_only: bool = False, create: bool = False) -> DbHandle:
    engine = sqlite_engine(path, read_only=read_only, create=create)
    connection = engine.connect()
    return DbHandle(engine=engine, connection=connection, db=GymDatabase(connection, read_only=read_only), path=Path(path))


@contextmanager
def sqlite_session(path: Path, *, read_only: bool = False, create: bool = False):
    handle = open_sqlite(path, read_only=read_only, create=create)
    try:
        yield handle.db
        if not read_only and handle.connection.in_transaction():
            handle.connection.commit()
    finally:
        handle.close()


def copy_database(source: Path, dest: Path) -> None:
    """Atomic file copy (callers guarantee ``source`` is quiescent or a snapshot/template)."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(f".{dest.name}.{uuid.uuid4().hex}.tmp")
    shutil.copyfile(source, tmp)
    _replace(tmp, dest)


def backup_database(source: Path, dest: Path) -> None:
    """Consistent copy of a possibly-live database using SQLite's online backup API."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    src = _connect_raw(source, read_only=True)
    try:
        dst = sqlite3.connect(dest)
        try:
            dst.execute("PRAGMA synchronous = OFF")
            src.backup(dst)
            dst.commit()
        finally:
            dst.close()
    finally:
        src.close()


def _replace(tmp: Path, dest: Path) -> None:
    try:
        os.replace(tmp, dest)
    except PermissionError:
        # Windows: destination is open elsewhere. If an identical file already exists we are done.
        if dest.exists():
            tmp.unlink(missing_ok=True)
        else:
            raise


def integrity_problems(path: Path) -> list[str]:
    """SQLite integrity + foreign-key check; empty list when the file is sound."""
    problems: list[str] = []
    try:
        conn = _connect_raw(path, read_only=True)
    except sqlite3.Error as exc:
        return [f"not a readable SQLite database: {exc}"]
    try:
        rows = conn.execute("PRAGMA integrity_check").fetchall()
        if [r[0] for r in rows] != ["ok"]:
            problems.extend(f"integrity_check: {r[0]}" for r in rows[:10])
        fk_rows = conn.execute("PRAGMA foreign_key_check").fetchall()
        for row in fk_rows[:10]:
            problems.append(f"foreign key violation in table {row[0]!r} (rowid {row[1]}): {_dangling_reference(conn, *row[:4])}")
        if len(fk_rows) > 10:
            problems.append(f"… and {len(fk_rows) - 10} more foreign key violations")
    except sqlite3.Error as exc:
        problems.append(f"integrity check failed: {exc}")
    finally:
        conn.close()
    return problems


def _dangling_reference(conn: sqlite3.Connection, table: str, rowid: Any, parent: str, fk_id: Any) -> str:
    """Say which value of a row points nowhere, e.g. ``owner_id = 'user_404' has no matching row in 'users'``."""
    fallback = f"it refers to a row that does not exist in {parent!r}"
    if rowid is None:  # a table without row ids: the row cannot be looked up
        return fallback
    try:
        quoted = '"' + str(table).replace('"', '""') + '"'
        columns = [row[3] for row in conn.execute(f"PRAGMA foreign_key_list({quoted})").fetchall() if row[0] == fk_id]
        if not columns:
            return fallback
        selected = ", ".join('"' + column.replace('"', '""') + '"' for column in columns)
        found = conn.execute(f"SELECT {selected} FROM {quoted} WHERE rowid = ?", (rowid,)).fetchone()
        if found is None:
            return fallback
        values = ", ".join(f"{column} = {str(value)[:80]!r}" for column, value in zip(columns, found, strict=True))
        return f"{values} has no matching row in {parent!r}"
    except sqlite3.Error:
        return fallback


@dataclass
class SeedSource:
    """One seed database of a gym, ready to be built into a template.

    ``origin`` is ``"package"`` (declared in ``gym.json``) or ``"uploaded"`` (added at runtime).
    ``kind`` is ``"sql"``, ``"py"``, ``"sqlite"`` (an uploaded database file whose rows are copied
    into the gym's schema) or ``"none"`` (schema only).
    """

    id: str
    name: str = ""
    description: str = ""
    kind: str = "none"
    path: Path | None = None
    origin: str = "package"
    default: bool = False
    initial_time: datetime | None = None
    acting_principal: ActingPrincipal | None = None
    source: dict[str, str] = field(default_factory=dict)
    #: Package-relative file (package seeds) — what ``gym.json`` says.
    file: str | None = None
    created_at: str | None = None
    created_by: str | None = None
    fingerprint: str = ""
    #: A data dump: loaded with foreign keys deferred and verified as a whole afterwards (every seed of
    #: a ``database.seeds`` list and every upload). A classic single ``database.seed`` script is not.
    dump: bool = True

    @classmethod
    def from_spec(cls, package: GymPackage, spec: SeedDatabaseSpec, *, default: bool = False) -> SeedSource:
        kind = "none"
        path = None
        if spec.file:
            path = package.path(spec.file)
            kind = "py" if spec.file.endswith(".py") else "sql"
        return cls(
            id=spec.id,
            name=spec.name or spec.id,
            description=spec.description,
            kind=kind,
            path=path,
            origin="package",
            default=default,
            initial_time=spec.initial_time,
            acting_principal=spec.acting_principal,
            source=dict(spec.source),
            file=spec.file,
            dump=bool(package.manifest.database.seeds),
        )

    def summary(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "kind": self.kind,
            "origin": self.origin,
            "default": self.default,
            "initial_time": to_iso(self.initial_time) if self.initial_time else None,
            "acting_principal": self.acting_principal.model_dump() if self.acting_principal else None,
            "source": self.source,
            "file": self.file,
            "created_at": self.created_at,
            "created_by": self.created_by,
        }


def package_default_seed(package: GymPackage) -> SeedSource:
    return SeedSource.from_spec(package, package.manifest.database.default_seed(), default=True)


def file_fingerprint(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def template_file(templates_dir: Path, package: GymPackage, seed: SeedSource | None = None) -> Path:
    """Where the template of ``package`` + ``seed`` lives. The package's own default keeps the plain name."""
    base = f"{package.version}-{package.package_hash[:16]}"
    directory = templates_dir / package.id
    if seed is None or (seed.origin == "package" and seed.id == package.manifest.database.default_seed().id):
        return directory / f"{base}.sqlite"
    suffix = seed.id if seed.origin == "package" else f"{seed.id}-{(seed.fingerprint or 'upload')[:10]}"
    return directory / f"{base}.{suffix}.sqlite"


def _gym_tables(connection: sqlite3.Connection, schema: str = "main") -> dict[str, list[str]]:
    rows = connection.execute(f"SELECT name FROM {schema}.sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'").fetchall()
    tables: dict[str, list[str]] = {}
    for (name,) in rows:
        if name.startswith(INTERNAL_TABLE_PREFIX):
            continue
        quoted = '"' + name.replace('"', '""') + '"'
        tables[name] = [row[1] for row in connection.execute(f"PRAGMA {schema}.table_info({quoted})").fetchall()]
    return tables


def _open_untrusted_sqlite(source: Path) -> sqlite3.Connection:
    """Open an uploaded SQLite file for reading only, with SQLite's defences against hostile files on."""
    try:
        connection = sqlite3.connect(f"{Path(source).resolve().as_uri()}?mode=ro&immutable=1", uri=True, timeout=5)
    except sqlite3.Error as exc:
        raise GymPackageError(f"the uploaded file is not a readable SQLite database: {exc}") from exc
    try:
        # Schema objects of the file (generated columns, views, virtual tables) may not call unsafe functions.
        connection.execute("PRAGMA trusted_schema = OFF")
        connection.execute("PRAGMA cell_size_check = ON")
        if hasattr(connection, "setconfig") and hasattr(sqlite3, "SQLITE_DBCONFIG_DEFENSIVE"):
            connection.setconfig(sqlite3.SQLITE_DBCONFIG_DEFENSIVE, True)
        problems = [str(row[0]) for row in connection.execute("PRAGMA quick_check(10)").fetchall() if str(row[0]).lower() != "ok"]
    except sqlite3.Error as exc:
        connection.close()
        raise GymPackageError(f"the uploaded file is not a readable SQLite database: {exc}") from exc
    if problems:
        connection.close()
        raise GymPackageError(["the uploaded SQLite file is damaged", *problems])
    return connection


def _plain_tables(connection: sqlite3.Connection) -> dict[str, list[str]]:
    """Ordinary tables of a database with their columns (virtual tables, views and internals are left out)."""
    rows = connection.execute("SELECT name, sql FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'").fetchall()
    tables: dict[str, list[str]] = {}
    for name, sql in rows:
        if str(name).startswith(INTERNAL_TABLE_PREFIX) or not re.match(r"\s*CREATE\s+(TEMP\w*\s+)?TABLE\b", str(sql or ""), re.IGNORECASE):
            continue
        quoted = '"' + str(name).replace('"', '""') + '"'
        tables[str(name)] = [str(row[1]) for row in connection.execute(f"PRAGMA table_info({quoted})")]
    return tables


#: Rows copied per round trip when importing an uploaded SQLite file.
_IMPORT_BATCH = 2000


def import_sqlite_rows(connection: sqlite3.Connection, source: Path) -> list[str]:
    """Copy the rows of an uploaded SQLite file into the gym's own (already created) tables.

    The upload is opened on its own read-only connection and never attached: only its rows travel,
    read table by table for the tables and columns the gym's schema knows. The result therefore always
    has exactly the gym's schema - nothing of the upload's schema (triggers, views, indexes, extra
    tables) comes along. Returns plain-language notes about what did not line up.
    """
    notes: list[str] = []
    src = _open_untrusted_sqlite(source)
    try:
        try:
            theirs = _plain_tables(src)
        except sqlite3.Error as exc:
            raise GymPackageError(f"the uploaded file is not a readable SQLite database: {exc}") from exc
        ours = _gym_tables(connection, "main")
        missing_tables = [name for name in ours if name not in theirs]
        extra_tables = [name for name in theirs if name not in ours]
        if missing_tables:
            notes.append(f"{len(missing_tables)} table(s) of the gym are absent from the upload and stay empty: {', '.join(missing_tables[:12])}")
        if extra_tables:
            notes.append(f"{len(extra_tables)} table(s) in the upload are not part of the gym and were ignored: {', '.join(extra_tables[:12])}")
        if not set(ours) & set(theirs):
            raise GymPackageError("the upload shares no table with this gym's schema")
        connection.execute("PRAGMA foreign_keys = OFF")
        connection.execute("BEGIN")
        for name, columns in ours.items():
            if name not in theirs:
                continue
            common = [column for column in columns if column in theirs[name]]
            missing = [column for column in columns if column not in theirs[name]]
            extra = [column for column in theirs[name] if column not in columns]
            if missing:
                notes.append(f"table {name!r}: column(s) {', '.join(missing)} are absent from the upload and left empty")
            if extra:
                notes.append(f"table {name!r}: column(s) {', '.join(extra)} are not part of the gym and were ignored")
            if not common:
                continue
            quoted_table = '"' + name.replace('"', '""') + '"'
            column_sql = ", ".join('"' + column.replace('"', '""') + '"' for column in common)
            insert = f"INSERT INTO main.{quoted_table} ({column_sql}) VALUES ({', '.join('?' for _ in common)})"
            try:
                cursor = src.execute(f"SELECT {column_sql} FROM {quoted_table}")
                while batch := cursor.fetchmany(_IMPORT_BATCH):
                    connection.executemany(insert, batch)
            except sqlite3.Error as exc:
                connection.rollback()
                raise GymPackageError(f"copying table {name!r} from the upload failed: {exc}") from exc
        connection.commit()
    finally:
        src.close()
    return notes


def write_seed_info(connection: sqlite3.Connection, seed: SeedSource, moment: datetime) -> None:
    connection.execute(f"CREATE TABLE IF NOT EXISTS {SEED_INFO_TABLE} (key TEXT PRIMARY KEY, value TEXT)")
    facts = {
        "seed_id": seed.id,
        "seed_name": seed.name,
        "origin": seed.origin,
        "initial_time": to_iso(moment),
        "acting_principal": json.dumps(seed.acting_principal.model_dump()) if seed.acting_principal else None,
    }
    connection.execute(f"DELETE FROM {SEED_INFO_TABLE}")
    connection.executemany(f"INSERT INTO {SEED_INFO_TABLE} (key, value) VALUES (?, ?)", list(facts.items()))


def read_seed_info(db: GymDatabase) -> dict[str, Any]:
    """Seed facts stored in a database by :func:`build_template` (empty for foreign databases)."""
    if not db.has_table(SEED_INFO_TABLE):
        return {}
    facts: dict[str, Any] = {row["key"]: row["value"] for row in db.query(f"SELECT key, value FROM {SEED_INFO_TABLE}")}
    if facts.get("acting_principal"):
        try:
            facts["acting_principal"] = ActingPrincipal(**json.loads(facts["acting_principal"]))
        except (ValueError, TypeError):
            facts["acting_principal"] = None
    return facts


def build_template(
    package: GymPackage,
    dest: Path,
    seed: SeedSource | None = None,
    *,
    max_bytes: int | None = None,
    notes: list[str] | None = None,
) -> Path:
    """Build the immutable template database of a gym for one seed: schema → migrations → seed.

    SQL of an untrusted package and every uploaded seed runs under an authorizer (rows of the gym's
    own tables only). A ``.py`` seed executes package code, so the package must be trusted *in this
    process* (the sandbox harness loads uploaded packages as trusted: the container is the boundary).
    The wall clock is frozen at the seed's start time, so two builds are always identical.
    """
    manifest = package.manifest
    if manifest.database.engine != "sqlite":
        raise GymPackageError(f"build_template(sqlite) called for engine {manifest.database.engine!r}")
    seed = seed or package_default_seed(package)
    moment = seed.initial_time or manifest.environment.initial_time
    untrusted_sql = None if package.trusted else "schema"
    seed_mode = "data" if (seed.origin != "package" or not package.trusted) else None
    if seed.kind == "py" and seed.origin != "package":
        raise GymPackageError("an uploaded seed must be a .sql script or a SQLite file")
    #: How messages call this seed: people who upload a file never chose an id for it.
    called = "the uploaded file" if seed.origin != "package" else f"seed {seed.id!r}"

    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(f".{dest.name}.{uuid.uuid4().hex}.building")
    try:
        raw = sqlite3.connect(tmp)
        try:
            raw.execute("PRAGMA synchronous = OFF")
            raw.execute("PRAGMA foreign_keys = ON")
            scripts = [(manifest.database.schema_file, package.schema_sql())]
            scripts += [(migration.name, migration.read_text(encoding="utf-8")) for migration in package.migration_files()]
            for label, sql in scripts:
                if untrusted_sql is None:
                    raw.executescript(freeze_time(sql, moment))
                    continue
                report = run_script(raw, sql, restricted=untrusted_sql, freeze_at=moment, diagnose=False)
                if not report.ok:
                    raise GymPackageError([f"{label}: {problem}" for problem in report.errors])
            if seed.kind == "sql":
                assert seed.path is not None
                try:
                    text = seed.path.read_text(encoding="utf-8")
                except (OSError, UnicodeDecodeError) as exc:
                    raise GymPackageError(f"{called} is neither a SQLite database nor a SQL script in UTF-8 text ({exc})") from exc
                if not seed.dump and seed_mode is None:
                    raw.executescript(freeze_time(text, moment))
                else:
                    # Dumps list tables in any order: load with enforcement off, verify every key afterwards.
                    raw.execute("PRAGMA foreign_keys = OFF")
                    report = run_script(raw, text, restricted=seed_mode, freeze_at=moment, max_bytes=max_bytes, database_path=tmp)
                    if not report.ok:
                        more = f" (+{report.error_count - len(report.errors)} more)" if report.error_count > len(report.errors) else ""
                        raise GymPackageError([f"{called} does not fit the gym's schema{more}", *report.errors])
            elif seed.kind == "sqlite":
                assert seed.path is not None
                found = import_sqlite_rows(raw, seed.path)
                if notes is not None:
                    notes.extend(found)
            raw.commit()
        except sqlite3.Error as exc:
            raise GymPackageError(f"database schema/seed SQL failed: {exc}") from exc
        finally:
            raw.close()

        seed_module = package.load_seed_module(seed.file) if seed.kind == "py" else None
        with sqlite_session(tmp) as db:
            if seed_module is not None:
                seed_fn = getattr(seed_module, "seed", None)
                if not callable(seed_fn):
                    raise GymPackageError(f"{seed.file}: must define seed(db, rng, initial_time)")
                rng = random.Random(getattr(seed_module, "SEED", 0))
                try:
                    with db.transaction():
                        seed_fn(db, rng, moment)
                except GymPackageError:
                    raise
                except Exception as exc:
                    raise GymPackageError(f"seed generator failed: {type(exc).__name__}: {exc}") from exc
            ensure_internal_tables(db)
            write_seed_info(db.connection.connection.driver_connection, seed, moment)
            db.connection.commit()
            existing = set(db.table_names())
            missing = [t for t in manifest.database.required_tables if t not in existing]
            if missing:
                raise GymPackageError(f"required tables missing after schema+seed: {', '.join(missing)}")

        problems = integrity_problems(tmp)
        if problems:
            headline = "seeded database failed integrity checks" if seed.origin == "package" else f"{called} does not fit the gym's schema"
            raise GymPackageError([headline, *problems])
        raw = sqlite3.connect(tmp)
        try:
            raw.execute("VACUUM")
        finally:
            raw.close()
        _replace(tmp, dest)
    finally:
        Path(tmp).unlink(missing_ok=True)
    return dest


def ensure_template(package: GymPackage, templates_dir: Path, seed: SeedSource | None = None) -> Path:
    """Return the template path for ``package`` + ``seed``, building it once (keyed by package hash)."""
    dest = template_file(templates_dir, package, seed)
    if dest.exists():
        return dest
    with _build_lock:
        if not dest.exists():
            if seed is None:
                build_template(package, dest)
            else:
                build_template(package, dest, seed)
    return dest
