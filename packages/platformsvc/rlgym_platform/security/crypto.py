"""Encryption at rest for provider credentials and database DSNs (Fernet: AES-128-CBC + HMAC-SHA256)."""

from __future__ import annotations

from cryptography.fernet import Fernet, InvalidToken


class DecryptionError(Exception):
    pass


class SecretBox:
    def __init__(self, key: str) -> None:
        self._fernet = Fernet(key.encode("ascii"))

    def encrypt(self, plaintext: str) -> str:
        return self._fernet.encrypt(plaintext.encode("utf-8")).decode("ascii")

    def decrypt(self, token: str) -> str:
        try:
            return self._fernet.decrypt(token.encode("ascii")).decode("utf-8")
        except (InvalidToken, ValueError) as exc:
            raise DecryptionError(
                "stored secret cannot be decrypted with the configured RLGYM_ENCRYPTION_KEY"
            ) from exc

    def __repr__(self) -> str:  # never leak key material through reprs
        return "SecretBox(***)"


def mask_secret(hint: str | None) -> str | None:
    """Masked form shown instead of a stored secret."""
    if hint is None:
        return None
    return "••••••••" + hint


def secret_hint(plaintext: str) -> str:
    return plaintext[-4:] if len(plaintext) >= 12 else ""
