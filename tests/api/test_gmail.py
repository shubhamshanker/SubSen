from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_current_user, get_oauth_token_repository, get_user_repository
from app.api.v1.gmail import get_gmail_client
from app.core.gmail_client import GmailSyncResult
from app.main import app
from app.schemas.oauth_token import OAuthTokenUpsert
from app.schemas.user import UserUpdate
from app.utils.encryption import decrypt_text, encrypt_text

USER_ID = "user-123"


class UserRepositoryStub:
    def __init__(self) -> None:
        self.users = {
            USER_ID: {
                "id": USER_ID,
                "email": "user@example.com",
                "gmail_history_id": None,
            }
        }
        self.update_calls: list[tuple[str, UserUpdate]] = []

    def get_by_id(self, user_id: str):
        return self.users.get(user_id)

    def update(self, user_id: str, payload: UserUpdate):
        self.update_calls.append((user_id, payload))
        data = self.users[user_id]
        updates = payload.model_dump(exclude_unset=True)
        data.update(updates)
        return data


class OAuthTokenRepositoryStub:
    def __init__(self) -> None:
        self.records: dict[str, dict[str, object]] = {}

    def upsert(self, token: OAuthTokenUpsert):
        data = token.model_dump()
        self.records[token.user_id] = data
        return {"id": "token"}

    def get_for_user(self, user_id: str):
        return self.records.get(user_id)


class CredentialsStub:
    def __init__(self) -> None:
        self.token = "access-token"
        self.refresh_token = "refresh-token"
        self.expiry = datetime.now(timezone.utc)
        self.scopes = ["scope1"]


class GmailClientStub:
    def __init__(self) -> None:
        self.authorization_url = "https://accounts.google.com/o/oauth2/auth?state=test"
        self.last_state: Optional[str] = None
        self.exchange_calls: list[str] = []
        self.sync_history_id: Optional[str] = None
        self.sync_result = GmailSyncResult(synced_count=5, history_id="history-99")
        self.credentials = CredentialsStub()

    def generate_authorization_url(self, state: str) -> str:
        self.last_state = state
        return self.authorization_url

    def exchange_code_for_credentials(self, code: str):
        self.exchange_calls.append(code)
        return self.credentials

    def fetch_history_id(self, credentials) -> Optional[str]:
        return "history-1"

    def sync_messages(self, credentials, *, history_id: Optional[str] = None) -> GmailSyncResult:
        self.sync_history_id = history_id
        return self.sync_result


@pytest.fixture
def user_repo_stub():
    return UserRepositoryStub()


@pytest.fixture
def token_repo_stub():
    return OAuthTokenRepositoryStub()


@pytest.fixture
def gmail_client_stub():
    return GmailClientStub()


@pytest.fixture
def current_user():
    return {"id": USER_ID, "email": "user@example.com", "gmail_history_id": None}


@pytest.fixture
def client(user_repo_stub, token_repo_stub, gmail_client_stub, current_user):
    app.dependency_overrides[get_current_user] = lambda: current_user
    app.dependency_overrides[get_user_repository] = lambda: user_repo_stub
    app.dependency_overrides[get_oauth_token_repository] = lambda: token_repo_stub
    app.dependency_overrides[get_gmail_client] = lambda: gmail_client_stub
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def test_authorize_returns_url_and_state(client, gmail_client_stub):
    response = client.get("/api/v1/gmail/oauth/authorize")
    assert response.status_code == 200

    data = response.json()
    assert data["authorization_url"] == gmail_client_stub.authorization_url
    assert data["state"].startswith(f"{USER_ID}:")
    assert gmail_client_stub.last_state == data["state"]


def test_callback_stores_tokens_and_updates_history(client, token_repo_stub, user_repo_stub, gmail_client_stub):
    state = f"{USER_ID}:nonce"
    response = client.get("/api/v1/gmail/oauth/callback", params={"code": "auth-code", "state": state})
    assert response.status_code == 200

    token_record = token_repo_stub.records[USER_ID]
    assert decrypt_text(token_record["access_token_encrypted"]) == gmail_client_stub.credentials.token
    assert decrypt_text(token_record["refresh_token_encrypted"]) == gmail_client_stub.credentials.refresh_token

    assert user_repo_stub.users[USER_ID]["gmail_history_id"] == "history-1"
    assert response.json()["history_id"] == "history-1"


def test_sync_uses_stored_tokens_and_returns_result(client, token_repo_stub, user_repo_stub, gmail_client_stub, current_user):
    token_repo_stub.records[USER_ID] = {
        "user_id": USER_ID,
        "access_token_encrypted": encrypt_text("stored-access"),
        "refresh_token_encrypted": encrypt_text("stored-refresh"),
        "expires_at": datetime.now(timezone.utc).isoformat(),
        "scope": ["scope1"],
    }
    user_repo_stub.users[USER_ID]["gmail_history_id"] = "history-10"

    response = client.post("/api/v1/gmail/sync", json={"history_id": "history-20"})
    assert response.status_code == 200
    payload = response.json()

    assert payload["synced_count"] == gmail_client_stub.sync_result.synced_count
    assert payload["history_id"] == gmail_client_stub.sync_result.history_id
    assert gmail_client_stub.sync_history_id == "history-20"
    assert user_repo_stub.users[USER_ID]["gmail_history_id"] == gmail_client_stub.sync_result.history_id
