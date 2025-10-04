"""Email schemas."""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class EmailBase(BaseModel):
    model_config = {"protected_namespaces": ()}
    user_id: str
    gmail_message_id: str
    subject: Optional[str] = None
    snippet: Optional[str] = None
    body: Optional[str] = None
    body_hash: str
    from_email: Optional[str] = None
    history_id: Optional[str] = None
    internal_date: Optional[datetime] = None
    headers: Optional[dict[str, str]] = None
    model_version: Optional[str] = None


class EmailCreate(EmailBase):
    pass


class EmailUpdate(BaseModel):
    model_config = {"protected_namespaces": ()}
    parsed_category: Optional[str] = None
    parse_status: Optional[str] = None
    vendor_id: Optional[str] = None
    model_version: Optional[str] = None
    meta: Optional[dict[str, str]] = None
