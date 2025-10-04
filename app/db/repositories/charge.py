"""Charge repository."""
from __future__ import annotations

from datetime import datetime
from typing import Any, List

import pytz

from app.db.repositories.base import BaseRepository
from app.schemas.charge import ChargeCreate


class ChargeRepository(BaseRepository[dict[str, Any]]):
    table_name = "charges"

    def create(self, charge: ChargeCreate) -> dict[str, Any]:
        builder = self.table.insert(charge.model_dump())
        return self._execute(builder, single=True)

    def list_for_user(self, user_id: str, limit: int = 100) -> List[dict[str, Any]]:
        response = (
            self.table
            .select("*")
            .eq("user_id", user_id)
            .order("billed_at", desc=True)
            .limit(limit)
            .execute()
        )
        return self._unwrap_response(response) or []

    def get_monthly_summary(self, user_id: str, year: int, month: int, tz: str = "UTC") -> Any:
        timezone = pytz.timezone(tz)
        start = timezone.localize(datetime(year, month, 1))
        if month == 12:
            end = timezone.localize(datetime(year + 1, 1, 1))
        else:
            end = timezone.localize(datetime(year, month + 1, 1))
        response = self.client.postgrest.rpc(
            "get_monthly_charges",
            {
                "p_user_id": user_id,
                "p_start": start.isoformat(),
                "p_end": end.isoformat(),
            },
        ).execute()
        return self._unwrap_response(response)
