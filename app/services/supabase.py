"""Supabase client singleton."""
from __future__ import annotations

from functools import lru_cache
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:  # pragma: no cover
    from supabase import Client
    from supabase.lib.client_options import ClientOptions
else:  # pragma: no cover
    Client = Any  # type: ignore

try:
    from supabase import create_client
except ImportError:  # pragma: no cover
    def create_client(*args: Any, **kwargs: Any) -> Any:  # type: ignore
        raise RuntimeError(
            "supabase package is required to create a Supabase client. Install dependencies first."
        )

from app.config import settings


@lru_cache
def get_supabase_client() -> Client:
    """Return a cached Supabase client instance."""

    return create_client(
        str(settings.supabase_url),
        settings.supabase_service_role_key,
    )
