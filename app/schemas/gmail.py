"""Schemas for Gmail OAuth flow and sync."""
from __future__ import annotations

from datetime import date
from typing import Optional

from pydantic import AnyHttpUrl, BaseModel, Field, model_validator


class GmailAuthorizeResponse(BaseModel):
    authorization_url: AnyHttpUrl
    state: str


class GmailCallbackResponse(BaseModel):
    status: str = "connected"
    history_id: Optional[str] = None


class GmailSyncRequest(BaseModel):
    history_id: Optional[str] = None
    months: Optional[int] = Field(default=None, ge=1, le=24, description="Number of months to look back from end_date")
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    max_emails: Optional[int] = Field(default=50, ge=1, le=500, description="Maximum number of emails to sync")

    @model_validator(mode="after")
    def validate_window(self) -> "GmailSyncRequest":
        if self.months and self.start_date:
            raise ValueError("Provide either months or start_date, not both")
        if self.start_date and self.end_date and self.start_date > self.end_date:
            raise ValueError("start_date must be on or before end_date")
        return self


class GmailSyncResponse(BaseModel):
    status: str = "synced"
    synced_count: int
    skipped_count: int = 0
    history_id: Optional[str] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
