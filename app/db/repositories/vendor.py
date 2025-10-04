"""Vendor repository."""
from __future__ import annotations

from typing import Any, List, Optional

from app.db.repositories.base import BaseRepository
from app.schemas.vendor import VendorCreate


class VendorRepository(BaseRepository[dict[str, Any]]):
    table_name = "vendors"

    def create(self, vendor: VendorCreate) -> dict[str, Any]:
        builder = self.table.insert(vendor.model_dump())
        return self._execute(builder, single=True)

    def get_by_id(self, vendor_id: str) -> Optional[dict[str, Any]]:
        response = (
            self.table
            .select("*")
            .eq("id", vendor_id)
            .single()
            .execute()
        )
        return self._unwrap_response(response)

    def search_by_name(self, name: str, limit: int = 10) -> List[dict[str, Any]]:
        response = (
            self.table
            .select("*")
            .ilike("canonical_name", f"%{name}%")
            .limit(limit)
            .execute()
        )
        return self._unwrap_response(response) or []

    def list_for_user(self, user_id: str) -> List[dict[str, Any]]:
        response = (
            self.table
            .select("*")
            .eq("user_id", user_id)
            .execute()
        )
        return self._unwrap_response(response) or []
