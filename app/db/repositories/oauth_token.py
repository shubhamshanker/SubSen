"""OAuth token repository."""
from __future__ import annotations

from typing import Any, Optional

from postgrest.exceptions import APIError

from app.db.repositories.base import BaseRepository
from app.schemas.oauth_token import OAuthTokenUpsert


class OAuthTokenRepository(BaseRepository[dict[str, Any]]):
    table_name = "oauth_tokens"

    def upsert(self, token: OAuthTokenUpsert) -> dict[str, Any]:
        payload = token.model_dump(mode="json", exclude_none=True)
        builder = self.table.upsert(
            payload,
            on_conflict="user_id,provider",
            ignore_duplicates=False,
        )
        return self._execute(builder, single=True)

    def get_for_user(self, user_id: str) -> Optional[dict[str, Any]]:
        try:
            response = (
                self.table
                .select("*")
                .eq("user_id", user_id)
                .single()
                .execute()
            )
        except APIError as exc:
            if exc.code == "PGRST116":
                return None
            raise
        return self._unwrap_response(response)

    def delete(self, token_id: str) -> None:
        self.table.delete().eq("id", token_id).execute()
