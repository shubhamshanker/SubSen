from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_current_user
from app.main import app


@pytest.fixture
def authed_client():
    app.dependency_overrides[get_current_user] = lambda: {
        "id": "user-1",
        "email": "user@example.com",
        "timezone": "UTC",
        "password_hash": "hash",
    }
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()


def test_get_analytics_summary(authed_client):
    response = authed_client.get("/api/v1/dashboard/analytics")
    assert response.status_code == 200
    data = response.json()
    assert data["active_subscriptions"] == 6
    assert data["monthly_recurring"]["amount"] == 210.42
    assert data["highest_subscription"]["vendor"] == "AWS"


def test_list_subscriptions(authed_client):
    response = authed_client.get("/api/v1/dashboard/subscriptions")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 6
    assert data[0]["vendor"] == "Netflix"
