"""Content-addressed snapshot store for SQLite gym databases (spec §5, D-07)."""

from __future__ import annotations

import os
import sqlite3
import uuid
from pathlib import Path

from rlgym_core import SnapshotRef
from rlgym_sdk import META_TABLE, STEPS_TABLE

from .diff import state_hash
from .sqlite_backend import DbHandle, _replace, backup_database, copy_database, open_sqlite, sqlite_session


class SnapshotNotFound(KeyError):
    pass


def _fsync(path: Path) -> None:
    """One durability point per stored snapshot (the preparation itself runs unsynchronised)."""
    with open(path, "rb+") as handle:
        os.fsync(handle.fileno())


class SnapshotStore:
    def __init__(self, root: str | Path) -> None:
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        #: (source file, mtime, size) → hash of the initial snapshot of an untouched copy of it.
        self._initial_by_source: dict[tuple[str, int, int], str] = {}

    @staticmethod
    def _source_key(source: Path) -> tuple[str, int, int]:
        stat = Path(source).stat()
        return (str(Path(source).resolve()), stat.st_mtime_ns, stat.st_size)

    def known_initial(self, source: Path) -> str | None:
        """Initial-snapshot hash of an untouched copy of ``source`` when one is already stored."""
        try:
            found = self._initial_by_source.get(self._source_key(source))
        except OSError:
            return None
        return found if found and self.exists(found) else None

    def remember_initial(self, source: Path, snapshot_hash: str) -> None:
        try:
            self._initial_by_source[self._source_key(source)] = snapshot_hash
        except OSError:
            pass

    def path_for(self, snapshot_hash: str) -> Path:
        if not snapshot_hash or any(c not in "0123456789abcdef" for c in snapshot_hash):
            raise SnapshotNotFound(snapshot_hash)
        return self.root / snapshot_hash[:2] / f"{snapshot_hash}.sqlite"

    def exists(self, snapshot_hash: str) -> bool:
        try:
            return self.path_for(snapshot_hash).is_file()
        except SnapshotNotFound:
            return False

    def require(self, snapshot_hash: str) -> Path:
        path = self.path_for(snapshot_hash)
        if not path.is_file():
            raise SnapshotNotFound(snapshot_hash)
        return path

    def put_sqlite(self, source: Path, *, gym_id: str | None = None, gym_version: str | None = None) -> SnapshotRef:
        """Store a consistent copy of ``source`` and return its reference.

        Episode bookkeeping (``_rlgym_meta``, ``_rlgym_steps``) is stripped so the stored file is a
        pure state; identical states are stored once.
        """
        tmp = self.root / f".incoming-{uuid.uuid4().hex}.sqlite"
        try:
            backup_database(Path(source), tmp)
            raw = sqlite3.connect(tmp)
            try:
                # ``tmp`` is private until it is renamed into place, so journalling is unnecessary.
                raw.execute("PRAGMA journal_mode = OFF")
                raw.execute("PRAGMA synchronous = OFF")
                raw.execute("PRAGMA secure_delete = ON")
                for table in (META_TABLE, STEPS_TABLE):
                    try:
                        raw.execute(f"DELETE FROM {table}")
                    except sqlite3.OperationalError:
                        pass  # table absent (e.g. a raw uploaded database)
                raw.commit()
                raw.execute("VACUUM")
            finally:
                raw.close()
            with sqlite_session(tmp, read_only=True) as db:
                snapshot_hash = state_hash(db)
            dest = self.path_for(snapshot_hash)
            if not dest.exists():
                dest.parent.mkdir(parents=True, exist_ok=True)
                _fsync(tmp)
                _replace(tmp, dest)
            return SnapshotRef(
                snapshot_hash=snapshot_hash,
                engine="sqlite",
                gym_id=gym_id,
                gym_version=gym_version,
                size_bytes=dest.stat().st_size,
                uri=str(dest),
            )
        finally:
            tmp.unlink(missing_ok=True)

    def open(self, snapshot_hash: str) -> DbHandle:
        """Read-only handle on a stored snapshot."""
        return open_sqlite(self.require(snapshot_hash), read_only=True)

    def materialize(self, snapshot_hash: str, dest: Path) -> None:
        copy_database(self.require(snapshot_hash), dest)

    def delete(self, snapshot_hash: str) -> bool:
        path = self.path_for(snapshot_hash)
        if path.is_file():
            path.unlink()
            return True
        return False

    def size(self, snapshot_hash: str) -> int:
        return self.require(snapshot_hash).stat().st_size
