"""Database client helpers."""
from __future__ import annotations

from functools import lru_cache
from typing import TYPE_CHECKING, Any

from app.services.supabase import get_supabase_client

if TYPE_CHECKING:  # pragma: no cover
    from supabase import Client
else:  # pragma: no cover
    Client = Any  # type: ignore


@lru_cache
def get_db() -> Client:
    """Return the shared Supabase client for repository use."""

    return get_supabase_client()
