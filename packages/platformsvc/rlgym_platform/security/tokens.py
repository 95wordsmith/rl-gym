"""Session tokens (signed JWT) and API keys (random secret, stored hashed)."""

from __future__ import annotations

import hashlib
import hmac
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import jwt

ALGORITHM = "HS256"
API_KEY_PREFIX = "rlg"


class TokenError(Exception):
    pass


def issue_session_token(secret: str, *, user_id: str, ttl_minutes: int, now: datetime | None = None) -> tuple[str, datetime]:
    issued = now or datetime.now(UTC)
    expires = issued + timedelta(minutes=ttl_minutes)
    token = jwt.encode(
        {"sub": user_id, "iat": int(issued.timestamp()), "exp": int(expires.timestamp()), "typ": "session"},
        secret,
        algorithm=ALGORITHM,
    )
    return token, expires


def read_session_token(secret: str, token: str) -> str:
    """Return the user id, or raise ``TokenError``."""
    try:
        claims = jwt.decode(token, secret, algorithms=[ALGORITHM], options={"require": ["sub", "exp"]})
    except jwt.PyJWTError as exc:
        raise TokenError(str(exc)) from exc
    if claims.get("typ") != "session":
        raise TokenError("not a session token")
    return str(claims["sub"])


@dataclass(frozen=True)
class NewApiKey:
    #: Shown to the user exactly once.
    plaintext: str
    prefix: str
    key_hash: str


def hash_api_key(plaintext: str) -> str:
    return hashlib.sha256(plaintext.encode("utf-8")).hexdigest()


def generate_api_key() -> NewApiKey:
    prefix = secrets.token_hex(4)
    plaintext = f"{API_KEY_PREFIX}_{prefix}_{secrets.token_urlsafe(32)}"
    return NewApiKey(plaintext=plaintext, prefix=prefix, key_hash=hash_api_key(plaintext))


def api_key_prefix(plaintext: str) -> str | None:
    parts = plaintext.split("_", 2)
    if len(parts) != 3 or parts[0] != API_KEY_PREFIX or not parts[1] or not parts[2]:
        return None
    return parts[1]


def api_key_matches(plaintext: str, key_hash: str) -> bool:
    return hmac.compare_digest(hash_api_key(plaintext), key_hash)
