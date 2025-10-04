"""Dashboard-related response schemas."""
from __future__ import annotations

from datetime import date
from typing import Optional

from pydantic import BaseModel


class MonetaryAmount(BaseModel):
    amount: float
    currency: str = "USD"


class TrendSummary(BaseModel):
    label: str
    percentage_change: float


class TopSubscriptionSummary(BaseModel):
    vendor: str
    amount: MonetaryAmount
    interval: str


class AnalyticsSummary(BaseModel):
    active_subscriptions: int
    monthly_recurring: MonetaryAmount
    monthly_trend: Optional[TrendSummary] = None
    estimated_yearly: MonetaryAmount
    highest_subscription: TopSubscriptionSummary


class SubscriptionSummary(BaseModel):
    id: str
    vendor: str
    amount: MonetaryAmount
    subscription_type: str
    billing_interval: str
    next_bill_date: date
    logo_url: Optional[str] = None


class SyncStatus(BaseModel):
    status: str
    synced_count: int
    history_id: Optional[str] = None
