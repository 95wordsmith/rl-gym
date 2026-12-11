"""Hardening for untrusted uploads: ZIP archives (gym packages) and SQLite files (spec §21)."""

from __future__ import annotations

import io
import re
import shutil
import sqlite3
import stat
import zipfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

#: File types a gym package may contain.
PACKAGE_SUFFIXES = frozenset({".json", ".md", ".sql", ".py", ".txt", ".csv", ".yml", ".yaml", ".toml", ".cfg", ".ini"})
PACKAGE_BARE_NAMES = frozenset({"LICENSE", "NOTICE", "README", ".gitkeep", ".gitignore"})
SQLITE_MAGIC = b"SQLite format 3\x00"
MAX_COMPRESSION_RATIO = 200
_DRIVE = re.compile(r"^[A-Za-z]:")
_CONTROL = re.compile(r"[\x00-\x1f\x7f]")
_CHUNK = 1024 * 1024


class UploadRejected(Exception):
    """The upload violates a hardening rule. ``problems`` is safe to show to the uploader."""

    def __init__(self, problems: list[str] | str) -> None:
        self.problems = [problems] if isinstance(problems, str) else list(problems)
        super().__init__("; ".join(self.problems))


@dataclass(frozen=True)
class ArchiveLimits:
    max_entries: int = 2000
    max_unpacked_bytes: int = 100 * 1024 * 1024
    max_file_bytes: int = 50 * 1024 * 1024


def _entry_problem(info: zipfile.ZipInfo) -> str | None:
    name = info.filename
    if not name or _CONTROL.search(name):
        return f"{name!r}: invalid entry name"
    if "\\" in name:
        return f"{name!r}: backslashes are not allowed in entry names"
    if name.startswith("/") or _DRIVE.match(name):
        return f"{name!r}: absolute paths are not allowed"
    parts = PurePosixPath(name).parts
    if any(part == ".." for part in parts):
        return f"{name!r}: path traversal ('..') is not allowed"
    mode = info.external_attr >> 16
    if mode and stat.S_ISLNK(mode):
        return f"{name!r}: symbolic links are not allowed"
    if mode and not (stat.S_ISREG(mode) or stat.S_ISDIR(mode)) and stat.S_IFMT(mode) != 0:
        return f"{name!r}: special files are not allowed"
    if info.flag_bits & 0x1:
        return f"{name!r}: encrypted entries are not allowed"
    return None


def _allowed_type(name: str) -> bool:
    path = PurePosixPath(name)
    return path.suffix.lower() in PACKAGE_SUFFIXES or path.name in PACKAGE_BARE_NAMES


def inspect_archive(data: bytes, limits: ArchiveLimits, *, check_types: bool = True) -> list[zipfile.ZipInfo]:
    """Validate a ZIP without extracting it. Returns the file entries (directories excluded)."""
    if not zipfile.is_zipfile(io.BytesIO(data)):
        raise UploadRejected("the upload is not a ZIP archive")
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as exc:
        raise UploadRejected(f"the ZIP archive is corrupt: {exc}") from exc
    with archive:
        infos = archive.infolist()
        if len(infos) > limits.max_entries:
            raise UploadRejected(f"the archive has {len(infos)} entries; the limit is {limits.max_entries}")
        problems: list[str] = []
        files: list[zipfile.ZipInfo] = []
        total = 0
        seen: set[str] = set()
        for info in infos:
            problem = _entry_problem(info)
            if problem:
                problems.append(problem)
                continue
            if info.is_dir():
                continue
            key = info.filename.lower()
            if key in seen:
                problems.append(f"{info.filename!r}: duplicate entry")
                continue
            seen.add(key)
            if check_types and not _allowed_type(info.filename):
                problems.append(f"{info.filename!r}: file type is not allowed in a gym package")
            if info.file_size > limits.max_file_bytes:
                problems.append(f"{info.filename!r}: {info.file_size} bytes exceeds the per-file limit of {limits.max_file_bytes}")
            if info.file_size > 1024 * 1024 and info.compress_size and info.file_size / info.compress_size > MAX_COMPRESSION_RATIO:
                problems.append(f"{info.filename!r}: suspicious compression ratio (possible ZIP bomb)")
            total += info.file_size
            files.append(info)
        if total > limits.max_unpacked_bytes:
            problems.append(f"the archive unpacks to {total} bytes; the limit is {limits.max_unpacked_bytes} (possible ZIP bomb)")
        if problems:
            raise UploadRejected(problems[:50])
        if not files:
            raise UploadRejected("the archive contains no files")
        return files


def _common_root(names: list[str]) -> str:
    """The single top-level folder all entries live in, or ``""``."""
    tops = {PurePosixPath(name).parts[0] for name in names}
    if len(tops) == 1 and all(len(PurePosixPath(name).parts) > 1 for name in names):
        return next(iter(tops)) + "/"
    return ""


def safe_extract(data: bytes, dest: Path, limits: ArchiveLimits, *, check_types: bool = True) -> list[str]:
    """Validate and extract a ZIP into the (new) directory ``dest``; returns the extracted relative paths.

    The declared sizes are not trusted: extraction counts the bytes actually produced and aborts past the
    limits, and every target path is re-checked to resolve inside ``dest``.
    """
    files = inspect_archive(data, limits, check_types=check_types)
    root = _common_root([info.filename for info in files])
    dest = dest.resolve()
    dest.mkdir(parents=True, exist_ok=False)
    written: list[str] = []
    total = 0
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            for info in files:
                relative = info.filename[len(root) :]
                if not relative:
                    continue
                target = (dest / relative).resolve()
                if dest != target and dest not in target.parents:
                    raise UploadRejected(f"{info.filename!r}: resolves outside the extraction directory")
                target.parent.mkdir(parents=True, exist_ok=True)
                produced = 0
                with archive.open(info) as source, open(target, "wb") as sink:
                    while True:
                        chunk = source.read(_CHUNK)
                        if not chunk:
                            break
                        produced += len(chunk)
                        total += len(chunk)
                        if produced > limits.max_file_bytes or total > limits.max_unpacked_bytes:
                            raise UploadRejected("the archive expands beyond the allowed size (possible ZIP bomb)")
                        sink.write(chunk)
                written.append(relative)
    except UploadRejected:
        shutil.rmtree(dest, ignore_errors=True)
        raise
    except (zipfile.BadZipFile, OSError, RuntimeError, EOFError) as exc:
        shutil.rmtree(dest, ignore_errors=True)
        raise UploadRejected(f"the ZIP archive could not be read: {exc}") from exc
    return written


def check_sqlite_file(path: Path, *, max_bytes: int) -> dict[str, int]:
    """Verify an uploaded SQLite file: magic header, size, integrity. Returns ``{tables, size_bytes}``."""
    size = path.stat().st_size
    if size > max_bytes:
        raise UploadRejected(f"the database is {size} bytes; the limit is {max_bytes}")
    with open(path, "rb") as handle:
        if handle.read(16) != SQLITE_MAGIC:
            raise UploadRejected("the file is not a SQLite 3 database")
    try:
        connection = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True, timeout=5)
    except sqlite3.Error as exc:
        raise UploadRejected(f"the SQLite file cannot be opened: {exc}") from exc
    try:
        connection.execute("PRAGMA trusted_schema = OFF")
        connection.execute("PRAGMA cell_size_check = ON")
        rows = connection.execute("PRAGMA integrity_check(20)").fetchall()
        problems = [str(row[0]) for row in rows if str(row[0]).lower() != "ok"]
        if problems:
            raise UploadRejected(["SQLite integrity check failed: " + problem for problem in problems[:10]])
        fk_problems = connection.execute("PRAGMA foreign_key_check").fetchmany(5)
        tables = connection.execute("SELECT COUNT(*) FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'").fetchone()[0]
    except sqlite3.Error as exc:
        raise UploadRejected(f"the SQLite file is corrupt or unreadable: {exc}") from exc
    finally:
        connection.close()
    if tables == 0:
        raise UploadRejected("the database contains no tables")
    return {"tables": int(tables), "size_bytes": size, "foreign_key_violations": len(fk_problems)}


_SAFE_NAME = re.compile(r"[^A-Za-z0-9._-]+")


def safe_filename(name: str, default: str = "upload") -> str:
    base = PurePosixPath(name.replace("\\", "/")).name
    cleaned = _SAFE_NAME.sub("_", base).strip("._")
    return cleaned[:120] or default
