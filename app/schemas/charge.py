"""Charge schemas."""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, Field


class ChargeCreate(BaseModel):
    user_id: str
    amount: Decimal = Field(..., gt=0)
    currency: str = "USD"
    billed_at: datetime
    subscription_id: Optional[str] = None
    vendor_id: Optional[str] = None
    source_email_id: Optional[str] = None
    status: str = "posted"
    confidence: Optional[float] = None
    meta: Optional[dict[str, str]] = None
