"""SQLite backend: connections, template building and per-instance copies (spec §5)."""

from __future__ import annotations

import os
import random
import shutil
import sqlite3
import threading
import uuid
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from rlgym_sdk import GymDatabase, ensure_internal_tables
from sqlalchemy import create_engine
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.pool import NullPool

from .package import GymPackage, GymPackageError

BUSY_TIMEOUT_SECONDS = 15
_build_lock = threading.Lock()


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
            problems.append(f"foreign key violation in table {row[0]!r} (rowid {row[1]}) → {row[2]!r}")
        if len(fk_rows) > 10:
            problems.append(f"… and {len(fk_rows) - 10} more foreign key violations")
    except sqlite3.Error as exc:
        problems.append(f"integrity check failed: {exc}")
    finally:
        conn.close()
    return problems


def build_template(package: GymPackage, dest: Path) -> Path:
    """Build the immutable template database for a gym package: schema → migrations → seed.

    Executes package code for ``.py`` seeds, so the package must be trusted *in this process* (the
    sandbox harness loads uploaded packages as trusted because the container is the boundary).
    """
    manifest = package.manifest
    if manifest.database.engine != "sqlite":
        raise GymPackageError(f"build_template(sqlite) called for engine {manifest.database.engine!r}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(f".{dest.name}.{uuid.uuid4().hex}.building")
    try:
        raw = sqlite3.connect(tmp)
        try:
            raw.execute("PRAGMA foreign_keys = ON")
            try:
                raw.executescript(package.schema_sql())
                for migration in package.migration_files():
                    raw.executescript(migration.read_text(encoding="utf-8"))
                seed = manifest.database.seed
                if seed and seed.endswith(".sql"):
                    raw.executescript(package.read_text(seed))
                raw.commit()
            except sqlite3.Error as exc:
                raise GymPackageError(f"database schema/seed SQL failed: {exc}") from exc
        finally:
            raw.close()

        seed_module = package.load_seed_module()
        with sqlite_session(tmp) as db:
            if seed_module is not None:
                seed_fn = getattr(seed_module, "seed", None)
                if not callable(seed_fn):
                    raise GymPackageError(f"{manifest.database.seed}: must define seed(db, rng, initial_time)")
                rng = random.Random(getattr(seed_module, "SEED", 0))
                try:
                    with db.transaction():
                        seed_fn(db, rng, manifest.environment.initial_time)
                except GymPackageError:
                    raise
                except Exception as exc:
                    raise GymPackageError(f"seed generator failed: {type(exc).__name__}: {exc}") from exc
            ensure_internal_tables(db)
            db.connection.commit()
            existing = set(db.table_names())
            missing = [t for t in manifest.database.required_tables if t not in existing]
            if missing:
                raise GymPackageError(f"required tables missing after schema+seed: {', '.join(missing)}")

        problems = integrity_problems(tmp)
        if problems:
            raise GymPackageError(["seeded database failed integrity checks", *problems])
        raw = sqlite3.connect(tmp)
        try:
            raw.execute("VACUUM")
        finally:
            raw.close()
        _replace(tmp, dest)
    finally:
        Path(tmp).unlink(missing_ok=True)
    return dest


def ensure_template(package: GymPackage, templates_dir: Path) -> Path:
    """Return the template path for ``package``, building it once (keyed by package hash)."""
    dest = templates_dir / package.id / f"{package.version}-{package.package_hash[:16]}.sqlite"
    if dest.exists():
        return dest
    with _build_lock:
        if not dest.exists():
            build_template(package, dest)
    return dest
