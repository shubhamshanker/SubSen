"""User repository."""
from __future__ import annotations

from typing import Any, Optional

from postgrest.exceptions import APIError

from app.db.repositories.base import BaseRepository
from app.schemas.user import UserCreate, UserUpdate


class UserRepository(BaseRepository[dict[str, Any]]):
    table_name = "users"

    def create(self, user: UserCreate) -> dict[str, Any]:
        builder = self.table.insert(user.model_dump())
        return self._execute(builder, single=True)

    def get_by_email(self, email: str) -> Optional[dict[str, Any]]:
        try:
            response = (
                self.table
                .select("*")
                .eq("email", email)
                .single()
                .execute()
            )
            return self._unwrap_response(response)
        except APIError as e:
            if e.code == "PGRST116":  # No rows found
                return None
            raise

    def get_by_id(self, user_id: str) -> Optional[dict[str, Any]]:
        try:
            response = (
                self.table
                .select("*")
                .eq("id", user_id)
                .single()
                .execute()
            )
            return self._unwrap_response(response)
        except APIError as e:
            if e.code == "PGRST116":  # No rows found
                return None
            raise

    def update(self, user_id: str, payload: UserUpdate) -> dict[str, Any]:
        builder = (
            self.table
            .update(payload.model_dump(exclude_unset=True))
            .eq("id", user_id)
        )
        return self._execute(builder, single=True)
