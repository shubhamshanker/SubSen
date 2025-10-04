"""Subscription schemas."""
from __future__ import annotations

from datetime import date
from typing import Optional

from pydantic import BaseModel


class SubscriptionUpsert(BaseModel):
    id: Optional[str] = None
    user_id: str
    vendor_id: Optional[str] = None
    plan_name: Optional[str] = None
    subscription_type: str = "recurring"
    billing_interval: Optional[str] = None
    amount: Optional[float] = None
    currency: str = "USD"
    next_charge_date: Optional[date] = None
    status: str = "active"
    meta: Optional[dict[str, str]] = None


class SubscriptionUpdate(BaseModel):
    status: Optional[str] = None
    cancelled_at: Optional[date] = None
    next_charge_date: Optional[date] = None
    meta: Optional[dict[str, str]] = None
