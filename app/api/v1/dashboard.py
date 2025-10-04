"""Dashboard endpoints serving mock data until full pipeline is ready."""
from __future__ import annotations

from datetime import date
from typing import Any

from fastapi import APIRouter, Depends

from app.api.deps import get_current_user
from app.schemas.dashboard import AnalyticsSummary, MonetaryAmount, SubscriptionSummary, TopSubscriptionSummary, TrendSummary

router = APIRouter(prefix="/api/v1/dashboard", tags=["dashboard"])


STATIC_SUBSCRIPTIONS = [
    SubscriptionSummary(
        id="sub-1",
        vendor="Netflix",
        amount=MonetaryAmount(amount=15.99),
        subscription_type="Recurring",
        billing_interval="Monthly",
        next_bill_date=date(2025, 11, 15),
    ),
    SubscriptionSummary(
        id="sub-2",
        vendor="Spotify",
        amount=MonetaryAmount(amount=9.99),
        subscription_type="Recurring",
        billing_interval="Monthly",
        next_bill_date=date(2025, 11, 8),
    ),
    SubscriptionSummary(
        id="sub-3",
        vendor="Adobe Creative Cloud",
        amount=MonetaryAmount(amount=52.99),
        subscription_type="Recurring",
        billing_interval="Monthly",
        next_bill_date=date(2025, 11, 20),
    ),
    SubscriptionSummary(
        id="sub-4",
        vendor="AWS",
        amount=MonetaryAmount(amount=127.45),
        subscription_type="Recurring",
        billing_interval="Monthly",
        next_bill_date=date(2025, 11, 1),
    ),
    SubscriptionSummary(
        id="sub-5",
        vendor="GitHub Pro",
        amount=MonetaryAmount(amount=4.0),
        subscription_type="Recurring",
        billing_interval="Monthly",
        next_bill_date=date(2025, 11, 10),
    ),
    SubscriptionSummary(
        id="sub-6",
        vendor="Domain Renewal",
        amount=MonetaryAmount(amount=14.99),
        subscription_type="One-Time",
        billing_interval="Yearly",
        next_bill_date=date(2026, 3, 15),
    ),
]


ANALYTICS_SUMMARY = AnalyticsSummary(
    active_subscriptions=6,
    monthly_recurring=MonetaryAmount(amount=210.42),
    monthly_trend=TrendSummary(label="12% from last month", percentage_change=-12.0),
    estimated_yearly=MonetaryAmount(amount=2539.03),
    highest_subscription=TopSubscriptionSummary(
        vendor="AWS",
        amount=MonetaryAmount(amount=127.45),
        interval="Monthly",
    ),
)


@router.get("/analytics", response_model=AnalyticsSummary)
def get_analytics_summary(current_user: dict[str, Any] = Depends(get_current_user)) -> AnalyticsSummary:
    """Return mock analytics figures for the dashboard."""

    return ANALYTICS_SUMMARY


@router.get("/subscriptions", response_model=list[SubscriptionSummary])
def list_subscriptions(current_user: dict[str, Any] = Depends(get_current_user)) -> list[SubscriptionSummary]:
    """Return mock subscription records."""

    return STATIC_SUBSCRIPTIONS
