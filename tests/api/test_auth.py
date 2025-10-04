from __future__ import annotations

import uuid
import base64
from typing import Any, Dict

import pytest
from fastapi.testclient import TestClient

import app.api.v1.auth
from app.api.deps import get_user_repository
from app.main import app
from app.schemas.user import UserCreate, UserUpdate
from supabase_auth.errors import AuthApiError
from jose import jwt


class InMemoryUserRepository:
    def __init__(self) -> None:
        self.users: dict[str, dict[str, str | None]] = {}
        self.created: UserCreate | None = None
        self.updated_payloads: list[tuple[str, Dict[str, Any]]] = []

    def get_by_email(self, email: str):
        return self.users.get(email)

    def get_by_id(self, user_id: str):
        for user in self.users.values():
            if user["id"] == user_id:
                return user
        return None

    def create(self, user: UserCreate):
        self.created = user
        user_dict = {
            "id": str(uuid.uuid4()),
            "email": str(user.email),
            "full_name": user.full_name,
            "timezone": user.timezone,
            "gmail_history_id": None,
            "password_hash": user.password_hash,
        }
        self.users[user_dict["email"]] = user_dict
        return user_dict.copy()

    def update(self, user_id: str, payload: UserUpdate):
        user = self.get_by_id(user_id)
        if not user:
            raise KeyError(user_id)
        data = payload.model_dump(exclude_unset=True)
        self.updated_payloads.append((user_id, data))
        user.update({k: v for k, v in data.items() if v is not None})
        return user.copy()


@pytest.fixture
def user_repo_stub():
    return InMemoryUserRepository()


@pytest.fixture
def client(user_repo_stub):
    app.dependency_overrides[get_user_repository] = lambda: user_repo_stub
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def test_register_creates_user_and_returns_token(client, user_repo_stub):
    response = client.post(
        "/api/v1/auth/register",
        json={"email": "new@example.com", "password": "secret123", "full_name": "New User"},
    )
    assert response.status_code == 201
    payload = response.json()

    assert payload["user"]["email"] == "new@example.com"
    assert payload["user"]["full_name"] == "New User"
    assert payload["access_token"]
    assert "password_hash" not in payload["user"]
    assert user_repo_stub.created is not None
    assert user_repo_stub.created.password_hash != "secret123"


def test_login_returns_token_for_valid_credentials(client):
    register_response = client.post(
        "/api/v1/auth/register",
        json={"email": "login@example.com", "password": "secret123"},
    )
    assert register_response.status_code == 201

    login_response = client.post(
        "/api/v1/auth/login",
        json={"email": "login@example.com", "password": "secret123"},
    )
    assert login_response.status_code == 200
    payload = login_response.json()

    assert payload["user"]["email"] == "login@example.com"
    assert payload["access_token"]


def test_login_rejects_invalid_credentials(client):
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "missing@example.com", "password": "whatever"},
    )
    assert response.status_code == 401
    assert response.json()["detail"] == "Incorrect email or password"


def test_login_falls_back_to_supabase_when_hash_unknown(client, user_repo_stub, monkeypatch):
    user_repo_stub.users["legacy@example.com"] = {
        "id": str(uuid.uuid4()),
        "email": "legacy@example.com",
        "full_name": None,
        "timezone": "UTC",
        "gmail_history_id": None,
        "password_hash": "",  # triggers UnknownHashError
    }

    def fake_supabase_check(email: str, password: str) -> bool:
        assert email == "legacy@example.com"
        assert password == "secret123"
        return True

    monkeypatch.setattr("app.api.v1.auth._verify_with_supabase_password", fake_supabase_check)

    response = client.post(
        "/api/v1/auth/login",
        json={"email": "legacy@example.com", "password": "secret123"},
    )

    assert response.status_code == 200
    payload: dict[str, Any] = response.json()
    assert payload["user"]["email"] == "legacy@example.com"


def test_login_rejects_when_supabase_fallback_fails(client, user_repo_stub, monkeypatch):
    user_repo_stub.users["broken@example.com"] = {
        "id": str(uuid.uuid4()),
        "email": "broken@example.com",
        "full_name": None,
        "timezone": "UTC",
        "gmail_history_id": None,
        "password_hash": "",  # triggers UnknownHashError
    }

    monkeypatch.setattr("app.api.v1.auth._verify_with_supabase_password", lambda *_: False)

    response = client.post(
        "/api/v1/auth/login",
        json={"email": "broken@example.com", "password": "wrong"},
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Incorrect email or password"


def test_request_password_reset_handles_supabase_errors(client, monkeypatch):
    called: Dict[str, Any] = {}

    class DummyAuth:
        def reset_password_for_email(self, email: str, options: Dict[str, Any]):
            called["email"] = email
            called["options"] = options
            raise AuthApiError("No user", status=400, code="user_not_found")

    class DummyClient:
        def __init__(self) -> None:
            self.auth = DummyAuth()

    monkeypatch.setattr("app.api.v1.auth.get_supabase_client", lambda: DummyClient())
    original_redirect = getattr(app.api.v1.auth.settings, "password_reset_redirect_url")
    app.api.v1.auth.settings.password_reset_redirect_url = "http://example.com/reset"
    try:
        response = client.post(
            "/api/v1/auth/password/reset",
            json={"email": "someone@example.com"},
        )
    finally:
        app.api.v1.auth.settings.password_reset_redirect_url = original_redirect

    assert response.status_code == 202
    assert called["email"] == "someone@example.com"
    assert called["options"]["redirect_to"] == "http://example.com/reset"


def test_confirm_password_reset_updates_supabase_and_local_hash(client, user_repo_stub, monkeypatch):
    user_repo_stub.users["user@example.com"] = {
        "id": "123e4567-e89b-12d3-a456-426614174000",
        "email": "user@example.com",
        "full_name": None,
        "timezone": "UTC",
        "gmail_history_id": None,
        "password_hash": "",
    }

    calls: Dict[str, Any] = {}

    class DummyAdmin:
        def update_user_by_id(self, uid: str, attrs: Dict[str, Any]):
            calls["uid"] = uid
            calls["attrs"] = attrs

    class DummyAuthClient:
        def __init__(self) -> None:
            self.admin = DummyAdmin()

    class DummyClient:
        def __init__(self) -> None:
            self.auth = DummyAuthClient()

    monkeypatch.setattr("app.api.v1.auth.get_supabase_client", lambda: DummyClient())
    monkeypatch.setattr(
        "app.api.v1.auth.jwt.decode",
        lambda token, secret, algorithms: {"sub": "123e4567-e89b-12d3-a456-426614174000"},
    )

    response = client.post(
        "/api/v1/auth/password/reset/confirm",
        json={"token": "token", "new_password": "newStrongPass!"},
    )

    assert response.status_code == 200
    assert calls["uid"] == "123e4567-e89b-12d3-a456-426614174000"
    assert calls["attrs"]["password"] == "newStrongPass!"
    assert user_repo_stub.updated_payloads


def test_confirm_password_reset_rejects_bad_token(client):
    response = client.post(
        "/api/v1/auth/password/reset/confirm",
        json={"token": "invalid", "new_password": "whatever"},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid or expired reset token"


def test_decode_supabase_token_supports_base64_secret(monkeypatch):
    actual_key = b"another-secret"
    encoded = base64.urlsafe_b64encode(actual_key).decode().rstrip("=")
    monkeypatch.setattr(app.api.v1.auth.settings, "supabase_jwt_secret", encoded)
    token = jwt.encode({"sub": "abc"}, actual_key, algorithm="HS256")
    payload = app.api.v1.auth._decode_supabase_token(token)
    assert payload["sub"] == "abc"
