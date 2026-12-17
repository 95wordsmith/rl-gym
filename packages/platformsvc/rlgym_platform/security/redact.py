"""Redaction of secrets from logs, errors and trajectories."""

from __future__ import annotations

import logging
import re
from typing import Any

_SENSITIVE_KEY = re.compile(r"(api[_-]?key|authorization|passw(or)?d|secret|token|nonce|private[_-]?key|dsn|credential|cookie)", re.I)
_PATTERNS = [
    re.compile(r"(?i)\b(bearer)\s+[a-z0-9._~+/=-]{8,}"),
    re.compile(r"\bsk-[A-Za-z0-9_-]{16,}"),
    re.compile(r"\bsk-ant-[A-Za-z0-9_-]{16,}"),
    re.compile(r"\bAIza[0-9A-Za-z_-]{20,}"),
    re.compile(r"\brlg_[0-9a-f]{8}_[A-Za-z0-9_-]{20,}"),
    re.compile(r"(?i)\b(postgres(?:ql)?(?:\+\w+)?://[^:/\s]+):[^@\s]+@"),
]
REDACTED = "***"


def redact_text(text: str, extra: tuple[str, ...] = ()) -> str:
    for secret in extra:
        if secret and len(secret) >= 6:
            text = text.replace(secret, REDACTED)
    text = _PATTERNS[5].sub(lambda m: f"{m.group(1)}:{REDACTED}@", text)
    text = _PATTERNS[0].sub(lambda m: f"{m.group(1)} {REDACTED}", text)
    for pattern in _PATTERNS[1:5]:
        text = pattern.sub(REDACTED, text)
    return text


def redact(value: Any, extra: tuple[str, ...] = ()) -> Any:
    """Deep copy of ``value`` with secret-looking keys and token-looking strings masked."""
    if isinstance(value, dict):
        return {
            key: (REDACTED if isinstance(key, str) and _SENSITIVE_KEY.search(key) and item not in (None, "") else redact(item, extra))
            for key, item in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [redact(item, extra) for item in value]
    if isinstance(value, str):
        return redact_text(value, extra)
    return value


def scrub_secrets(value: Any, secrets: tuple[str, ...]) -> Any:
    """Deep copy of ``value`` with exact occurrences of the given secrets masked (nothing else is touched).

    Used on trajectories: tool results are gym data and must not be altered by pattern guessing, but a
    configured credential must never be persisted even if a provider echoes it back.
    """
    secrets = tuple(secret for secret in secrets if secret and len(secret) >= 6)
    if not secrets:
        return value

    def walk(node: Any) -> Any:
        if isinstance(node, str):
            for secret in secrets:
                if secret in node:
                    node = node.replace(secret, REDACTED)
            return node
        if isinstance(node, dict):
            return {key: walk(item) for key, item in node.items()}
        if isinstance(node, list):
            return [walk(item) for item in node]
        return node

    return walk(value)


class RedactingFilter(logging.Filter):
    """Last line of defence: scrub token-looking strings from every log record."""

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            message = record.getMessage()
        except Exception:  # noqa: BLE001
            return True
        cleaned = redact_text(message)
        if cleaned != message:
            record.msg = cleaned
            record.args = ()
        return True
