from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_current_user, get_user_repository
from app.core.security import get_password_hash, verify_password
from app.db.repositories.user import UserRepository
from app.main import app
from app.schemas.user import UserUpdate


class UserRepositoryStub(UserRepository):
    def __init__(self) -> None:  # type: ignore[no-untyped-def]
        self.user = {
            "id": "user-1",
            "email": "user@example.com",
            "full_name": "Jane Doe",
            "timezone": "UTC",
            "gmail_history_id": None,
            "password_hash": get_password_hash("oldpass"),
        }

    def update(self, user_id, payload: UserUpdate):  # type: ignore[no-untyped-def]
        updates = payload.model_dump(exclude_unset=True)
        self.user.update(updates)
        return self.user.copy()


@pytest.fixture
def repo_stub():
    return UserRepositoryStub()


@pytest.fixture
def authed_client(repo_stub):
    app.dependency_overrides[get_current_user] = lambda: repo_stub.user
    app.dependency_overrides[get_user_repository] = lambda: repo_stub
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()


def test_read_profile(authed_client):
    response = authed_client.get("/api/v1/users/me")
    assert response.status_code == 200
    data = response.json()
    assert data["email"] == "user@example.com"
    assert "password_hash" not in data


def test_update_profile(authed_client, repo_stub):
    response = authed_client.put("/api/v1/users/me", json={"full_name": "Updated", "timezone": "EST"})
    assert response.status_code == 200
    data = response.json()
    assert data["full_name"] == "Updated"
    assert repo_stub.user["timezone"] == "EST"


def test_change_password_success(authed_client, repo_stub):
    response = authed_client.post(
        "/api/v1/users/me/password",
        json={"current_password": "oldpass", "new_password": "newpass"},
    )
    assert response.status_code == 200
    assert response.json()["status"] == "password_updated"
    assert verify_password("newpass", repo_stub.user["password_hash"]) is True


def test_change_password_failure(authed_client):
    response = authed_client.post(
        "/api/v1/users/me/password",
        json={"current_password": "wrong", "new_password": "newpass"},
    )
    assert response.status_code == 400
    assert response.json()["detail"] == "Current password is incorrect"
