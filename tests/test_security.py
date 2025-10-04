from __future__ import annotations

from datetime import timedelta

import pytest

from app.core.security import (
    create_access_token,
    decode_access_token,
    get_password_hash,
    verify_password,
)


def test_password_hash_round_trip():
    plain = "s3cur3"
    hashed = get_password_hash(plain)

    assert hashed != plain
    assert verify_password(plain, hashed) is True
    assert verify_password("wrong", hashed) is False


def test_access_token_encode_decode():
    token = create_access_token("user-123", expires_delta=timedelta(minutes=5))
    payload = decode_access_token(token)

    assert payload["sub"] == "user-123"
    assert "exp" in payload


def test_decode_access_token_invalid():
    with pytest.raises(ValueError):
        decode_access_token("invalid.token.value")
