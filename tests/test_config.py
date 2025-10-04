from __future__ import annotations

import os
from contextlib import contextmanager

import pytest

from app.config import Settings, get_settings


@contextmanager
def temp_env(**overrides: str):
    original = {key: os.environ.get(key) for key in overrides}
    os.environ.update(overrides)
    try:
        yield
    finally:
        for key, value in original.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


def test_settings_alias_loading():
    with temp_env(
        APP_URL="http://localhost:8000",
        NEXT_PUBLIC_SUPABASE_URL="https://example.supabase.co",
        NEXT_PUBLIC_SUPABASE_ANON_KEY="anon",
        SUPABASE_SERVICE_ROLE_KEY="service",
        SUPABASE_JWT_SECRET="jwt",
        SECRET_KEY="a" * 32,
        GOOGLE_CLIENT_ID="cid",
        GOOGLE_CLIENT_SECRET="secret",
        GMAIL_REDIRECT_URI="http://localhost:8000/callback",
        STRIPE_SECRET_KEY="sk_test",
        STRIPE_WEBHOOK_SECRET="whsec_test",
        RESEND_API_KEY="re_test",
    ):
        settings = Settings()
        assert settings.supabase_url.host == "example.supabase.co"
        assert settings.allowed_origins_list == ["http://localhost:3000", "http://localhost:8000"]


def test_get_settings_cached(monkeypatch):
    monkeypatch.setenv("APP_URL", "http://localhost:8000")
    monkeypatch.setenv("NEXT_PUBLIC_SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("NEXT_PUBLIC_SUPABASE_ANON_KEY", "anon")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "service")
    monkeypatch.setenv("SUPABASE_JWT_SECRET", "jwt")
    monkeypatch.setenv("SECRET_KEY", "b" * 32)
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "cid")
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "secret")
    monkeypatch.setenv("GMAIL_REDIRECT_URI", "http://localhost:8000/callback")
    monkeypatch.setenv("STRIPE_SECRET_KEY", "sk_test")
    monkeypatch.setenv("STRIPE_WEBHOOK_SECRET", "whsec_test")
    monkeypatch.setenv("RESEND_API_KEY", "re_test")

    s1 = get_settings()
    s2 = get_settings()
    assert s1 is s2
