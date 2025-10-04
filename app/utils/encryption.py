"""Fernet encryption helpers for storing sensitive tokens."""
from __future__ import annotations

import base64
from functools import lru_cache

from cryptography.fernet import Fernet

from app.config import settings


def _derive_key(secret: str) -> bytes:
    """Derive a valid Fernet key from the configured secret."""

    secret_bytes = secret.encode("utf-8")
    padded = secret_bytes[:32].ljust(32, b"0")
    return base64.urlsafe_b64encode(padded)


@lru_cache
def _get_fernet() -> Fernet:
    """Return cached Fernet instance based on current secret."""

    return Fernet(_derive_key(settings.secret_key))


def reset_fernet_cache() -> None:
    """Reset the cached Fernet instance (useful in tests)."""

    _get_fernet.cache_clear()


def encrypt_text(plaintext: str) -> str:
    """Encrypt plaintext to a Fernet token string."""

    return _get_fernet().encrypt(plaintext.encode("utf-8")).decode("utf-8")


def decrypt_text(ciphertext: str) -> str:
    """Decrypt ciphertext back to plaintext."""

    return _get_fernet().decrypt(ciphertext.encode("utf-8")).decode("utf-8")


__all__ = [
    "encrypt_text",
    "decrypt_text",
    "reset_fernet_cache",
    "_derive_key",
]
