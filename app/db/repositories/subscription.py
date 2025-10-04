"""Subscription repository."""
from __future__ import annotations

from typing import Any, List, Optional

from app.db.repositories.base import BaseRepository
from app.schemas.subscription import SubscriptionUpdate, SubscriptionUpsert


class SubscriptionRepository(BaseRepository[dict[str, Any]]):
    table_name = "subscriptions"

    def upsert(self, payload: SubscriptionUpsert) -> dict[str, Any]:
        builder = self.table.upsert(payload.model_dump(exclude_none=True))
        return self._execute(builder, single=True)

    def list_for_user(self, user_id: str) -> List[dict[str, Any]]:
        response = (
            self.table
            .select("*")
            .eq("user_id", user_id)
            .order("created_at", desc=True)
            .execute()
        )
        return self._unwrap_response(response) or []

    def get_by_id(self, subscription_id: str) -> Optional[dict[str, Any]]:
        response = (
            self.table
            .select("*")
            .eq("id", subscription_id)
            .single()
            .execute()
        )
        return self._unwrap_response(response)

    def cancel(self, subscription_id: str, payload: SubscriptionUpdate) -> dict[str, Any]:
        data = {"status": "cancelled"}
        data.update(payload.model_dump(exclude_unset=True, exclude_none=True))
        builder = (
            self.table
            .update(data)
            .eq("id", subscription_id)
        )
        return self._execute(builder, single=True)
