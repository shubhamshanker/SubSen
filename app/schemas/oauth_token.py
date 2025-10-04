"""OAuth token schemas."""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class OAuthTokenUpsert(BaseModel):
    id: Optional[str] = None
    user_id: str
    provider: str = "google"
    access_token_encrypted: str
    refresh_token_encrypted: Optional[str] = None
    expires_at: datetime
    scope: Optional[list[str]] = None
