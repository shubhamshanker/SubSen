"""Email repository."""
from __future__ import annotations

from typing import Any, Optional

from app.db.repositories.base import BaseRepository
from app.schemas.email import EmailCreate, EmailUpdate


class EmailRepository(BaseRepository[dict[str, Any]]):
    table_name = "emails"

    def create(self, email: EmailCreate) -> dict[str, Any]:
        builder = self.table.insert(email.model_dump(mode='json'))
        return self._execute(builder, single=True)

    def exists_by_hash(self, user_id: str, body_hash: str) -> bool:
        response = (
            self.table
            .select("id")
            .eq("user_id", user_id)
            .eq("body_hash", body_hash)
            .limit(1)
            .execute()
        )
        data = self._unwrap_response(response)
        return bool(data)

    def get_by_id(self, email_id: str) -> Optional[dict[str, Any]]:
        response = (
            self.table
            .select("*")
            .eq("id", email_id)
            .single()
            .execute()
        )
        return self._unwrap_response(response)

    def update(self, email_id: str, payload: EmailUpdate) -> dict[str, Any]:
        builder = (
            self.table
            .update(payload.model_dump(exclude_unset=True))
            .eq("id", email_id)
        )
        return self._execute(builder, single=True)
