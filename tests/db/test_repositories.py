from __future__ import annotations

from datetime import datetime, date

import pytest

from app.db.repositories.charge import ChargeRepository
from app.db.repositories.email import EmailRepository
from app.db.repositories.oauth_token import OAuthTokenRepository
from app.db.repositories.subscription import SubscriptionRepository
from app.db.repositories.user import UserRepository
from app.db.repositories.vendor import VendorRepository
from app.schemas.charge import ChargeCreate
from app.schemas.email import EmailCreate, EmailUpdate
from app.schemas.oauth_token import OAuthTokenUpsert
from app.schemas.subscription import SubscriptionUpdate, SubscriptionUpsert
from app.schemas.user import UserCreate, UserUpdate
from app.schemas.vendor import VendorCreate


class ResponseStub:
    def __init__(self, data):
        self.data = data


class QueryStub:
    def __init__(self, result=None):
        self.calls = []
        self.result = result

    def insert(self, payload):
        self.calls.append(("insert", payload))
        return self

    def upsert(self, payload):
        self.calls.append(("upsert", payload))
        return self

    def update(self, payload):
        self.calls.append(("update", payload))
        return self

    def delete(self):
        self.calls.append(("delete",))
        return self

    def select(self, columns="*"):
        self.calls.append(("select", columns))
        return self

    def single(self):
        self.calls.append(("single",))
        return self

    def eq(self, column, value):
        self.calls.append(("eq", column, value))
        return self

    def ilike(self, column, pattern):
        self.calls.append(("ilike", column, pattern))
        return self

    def order(self, column, desc=False):
        self.calls.append(("order", column, desc))
        return self

    def limit(self, limit):
        self.calls.append(("limit", limit))
        return self

    def execute(self):
        self.calls.append(("execute",))
        return ResponseStub(self.result)


class PostgrestStub:
    def __init__(self, response=None):
        self.calls = []
        self.response = response

    def rpc(self, name, params):
        self.calls.append((name, params))
        return ExecStub(self.response)


class ExecStub:
    def __init__(self, response=None):
        self._response = response

    def execute(self):
        return ResponseStub(self._response)


class ClientStub:
    def __init__(self):
        self.tables = {}
        self.postgrest = PostgrestStub({"total": 0})

    def table(self, name):
        table = self.tables.setdefault(name, QueryStub())
        return table


@pytest.fixture
def client_stub():
    return ClientStub()


def test_user_repository_create(monkeypatch, client_stub):
    repo = UserRepository(client=client_stub)
    user = UserCreate(email="user@example.com", password_hash="hashed")
    client_stub.tables["users"] = QueryStub({"id": "123"})

    created = repo.create(user)

    assert created == {"id": "123"}
    calls = client_stub.tables["users"].calls
    assert ("insert", user.model_dump()) in calls


def test_user_repository_update(monkeypatch, client_stub):
    repo = UserRepository(client=client_stub)
    client_stub.tables["users"] = QueryStub({"id": "123", "timezone": "UTC"})
    updated = repo.update("123", UserUpdate(timezone="EST"))
    assert updated["timezone"] == "UTC"
    calls = client_stub.tables["users"].calls
    assert ("update", {"timezone": "EST"}) in calls


def test_oauth_token_repository_upsert(client_stub):
    repo = OAuthTokenRepository(client=client_stub)
    client_stub.tables["oauth_tokens"] = QueryStub({"id": "token"})
    token = OAuthTokenUpsert(
        user_id="123",
        access_token_encrypted="enc",
        expires_at=datetime.utcnow(),
    )
    result = repo.upsert(token)
    assert result == {"id": "token"}
    calls = client_stub.tables["oauth_tokens"].calls
    assert calls[0][0] == "upsert"


def test_email_repository_exists_by_hash(client_stub):
    repo = EmailRepository(client=client_stub)
    client_stub.tables["emails"] = QueryStub([{"id": "1"}])
    exists = repo.exists_by_hash("user", "hash")
    assert exists is True
    calls = client_stub.tables["emails"].calls
    assert ("eq", "user_id", "user") in calls
    assert ("eq", "body_hash", "hash") in calls


def test_email_repository_update(client_stub):
    repo = EmailRepository(client=client_stub)
    client_stub.tables["emails"] = QueryStub({"id": "1", "parse_status": "parsed"})
    result = repo.update("1", EmailUpdate(parse_status="parsed"))
    assert result["parse_status"] == "parsed"


def test_vendor_repository_search(client_stub):
    repo = VendorRepository(client=client_stub)
    client_stub.tables["vendors"] = QueryStub([{"id": "vendor"}])
    results = repo.search_by_name("net")
    assert results == [{"id": "vendor"}]
    calls = client_stub.tables["vendors"].calls
    assert ("ilike", "canonical_name", "%net%") in calls


def test_charge_repository_get_monthly_summary(client_stub):
    repo = ChargeRepository(client=client_stub)
    client_stub.postgrest = PostgrestStub({"total": 10})
    repo.client.postgrest = client_stub.postgrest
    summary = repo.get_monthly_summary("user", 2024, 1)
    assert summary == {"total": 10}
    rpc_call = client_stub.postgrest.calls[0]
    assert rpc_call[0] == "get_monthly_charges"


def test_subscription_repository_cancel(client_stub):
    repo = SubscriptionRepository(client=client_stub)
    client_stub.tables["subscriptions"] = QueryStub({"status": "cancelled"})
    cancel_date = date(2024, 1, 1)
    updated = repo.cancel("sub", SubscriptionUpdate(cancelled_at=cancel_date))
    assert updated["status"] == "cancelled"
    calls = client_stub.tables["subscriptions"].calls
    assert ("update", {"status": "cancelled", "cancelled_at": cancel_date}) in calls
