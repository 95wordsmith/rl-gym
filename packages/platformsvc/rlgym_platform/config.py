"""Platform configuration, read from the environment (prefix ``RLGYM_``) and an optional ``.env`` file."""

from __future__ import annotations

import base64
import json
import logging
import secrets
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger("rlgym.platform")

#: Repository root when running from a source checkout or the container image (``/app``).
REPO_ROOT = Path(__file__).resolve().parents[3]

_DEV_SECRETS_FILE = ".dev-secrets.json"


class ConfigurationError(RuntimeError):
    pass


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="RLGYM_", env_file=".env", extra="ignore", populate_by_name=True)

    env: Literal["dev", "test", "prod"] = "dev"

    # ---- storage
    #: SQLAlchemy async URL of the platform metadata database (PostgreSQL in every deployment).
    database_url: str = ""
    data_dir: Path = Path("data")
    builtin_gyms_dir: Path = REPO_ROOT / "packages" / "gyms"
    examples_dir: Path = REPO_ROOT / "examples"
    redis_url: str = "redis://127.0.0.1:6379/0"
    #: Admin URL of the PostgreSQL server that hosts Postgres-backed gym databases (optional).
    gymdb_url: str = ""

    # ---- execution
    queue_backend: Literal["arq", "inline"] = "arq"
    allow_inline_queue: bool = False
    event_backend: Literal["redis", "memory"] = "redis"
    worker_concurrency: int = Field(4, ge=1, le=64)
    max_batch_concurrency: int = Field(8, ge=1, le=64)
    retention_days: int = Field(7, ge=0, le=3650)
    run_job_timeout_seconds: int = 6 * 3600

    # ---- security
    secret_key: str = ""
    #: Fernet key (url-safe base64, 32 bytes) used to encrypt provider credentials and database DSNs.
    encryption_key: str = ""
    session_ttl_minutes: int = Field(12 * 60, ge=5)
    cookie_name: str = "rlgym_session"
    cookie_secure: bool = False
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    admin_email: str = ""
    admin_password: str = ""
    auth_rate_limit_per_minute: int = Field(10, ge=1)
    expensive_rate_limit_per_minute: int = Field(30, ge=1)

    # ---- uploads
    max_package_upload_mb: int = Field(20, ge=1)
    max_package_unpacked_mb: int = Field(100, ge=1)
    max_package_entries: int = Field(2000, ge=1)
    max_database_upload_mb: int = Field(200, ge=1)
    max_sql_dump_mb: int = Field(50, ge=1)

    # ---- sandbox
    sandbox_runner_url: str = ""
    sandbox_token: str = ""
    sandbox_image: str = "rlgym-sandbox:latest"
    #: Development / tests: start sandbox containers through the local Docker CLI instead of the runner service.
    sandbox_local_docker: bool = False

    # ---- providers
    ollama_url: str = "http://localhost:11434"

    # ---- SQL console
    sql_console_row_limit: int = Field(500, ge=1, le=10000)
    sql_console_timeout_seconds: float = Field(5.0, gt=0, le=120)

    log_level: str = "INFO"
    log_json: bool = True

    @field_validator("data_dir", "builtin_gyms_dir", "examples_dir")
    @classmethod
    def _absolute(cls, value: Path) -> Path:
        return value if value.is_absolute() else (Path.cwd() / value).resolve()

    # ------------------------------------------------------------------ derived
    @property
    def effective_database_url(self) -> str:
        if self.database_url:
            return normalize_database_url(self.database_url)
        if self.env == "prod":
            raise ConfigurationError("RLGYM_DATABASE_URL is required when RLGYM_ENV=prod")
        return f"sqlite+aiosqlite:///{(self.data_dir / 'platform.sqlite').as_posix()}"

    @property
    def uses_fallback_database(self) -> bool:
        return not self.database_url

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def installed_gyms_dir(self) -> Path:
        return self.data_dir / "gyms"

    @property
    def uploads_dir(self) -> Path:
        return self.data_dir / "uploads"

    @property
    def databases_dir(self) -> Path:
        return self.data_dir / "databases"

    def resolved_secrets(self) -> tuple[str, str]:
        """``(secret_key, encryption_key)``.

        Production requires both in the environment. In dev/test, missing keys are generated once and
        kept in ``<data_dir>/.dev-secrets.json`` so stored credentials stay decryptable across restarts.
        """
        secret, encryption = self.secret_key, self.encryption_key
        if secret and encryption:
            _check_fernet_key(encryption)
            return secret, encryption
        if self.env == "prod":
            raise ConfigurationError("RLGYM_SECRET_KEY and RLGYM_ENCRYPTION_KEY are required when RLGYM_ENV=prod")
        self.data_dir.mkdir(parents=True, exist_ok=True)
        file = self.data_dir / _DEV_SECRETS_FILE
        stored: dict[str, str] = {}
        if file.is_file():
            try:
                stored = json.loads(file.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                stored = {}
        changed = False
        if not secret:
            secret = stored.get("secret_key") or secrets.token_urlsafe(48)
            changed = changed or stored.get("secret_key") != secret
        if not encryption:
            encryption = stored.get("encryption_key") or base64.urlsafe_b64encode(secrets.token_bytes(32)).decode()
            changed = changed or stored.get("encryption_key") != encryption
        if changed:
            file.write_text(json.dumps({"secret_key": secret, "encryption_key": encryption}), encoding="utf-8")
            logger.warning("generated development secrets in %s (set RLGYM_SECRET_KEY / RLGYM_ENCRYPTION_KEY for real use)", file)
        _check_fernet_key(encryption)
        return secret, encryption


def _check_fernet_key(key: str) -> None:
    try:
        raw = base64.urlsafe_b64decode(key.encode())
    except Exception as exc:  # noqa: BLE001
        raise ConfigurationError("RLGYM_ENCRYPTION_KEY must be url-safe base64") from exc
    if len(raw) != 32:
        raise ConfigurationError("RLGYM_ENCRYPTION_KEY must decode to exactly 32 bytes (use `python -m rlgym_platform.cli gen-keys`)")


def normalize_database_url(url: str) -> str:
    """Accept plain ``postgresql://`` / ``sqlite:///`` URLs and pick the async driver."""
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://") :]
    if url.startswith("postgresql://"):
        return "postgresql+asyncpg://" + url[len("postgresql://") :]
    if url.startswith("sqlite:///"):
        return "sqlite+aiosqlite:///" + url[len("sqlite:///") :]
    return url


def sync_database_url(url: str) -> str:
    """Synchronous flavour of an async platform URL (Alembic, scripts)."""
    return url.replace("+asyncpg", "+psycopg").replace("+aiosqlite", "")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
