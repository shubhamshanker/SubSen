from __future__ import annotations

import base64

import pytest

from app.config import settings
from app.utils.encryption import decrypt_text, encrypt_text, reset_fernet_cache, _derive_key


def test_encrypt_decrypt_roundtrip(monkeypatch):
    monkeypatch.setattr(settings, "secret_key", "c" * 32)
    reset_fernet_cache()
    token = encrypt_text("hello")
    assert decrypt_text(token) == "hello"


def test_derive_key_returns_urlsafe_bytes():
    key = _derive_key("short")
    assert isinstance(key, (bytes, bytearray))
    decoded = base64.urlsafe_b64decode(key)
    assert len(decoded) == 32
