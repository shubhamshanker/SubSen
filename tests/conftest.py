"""Shared pytest configuration for the backend tests."""
from __future__ import annotations

import sys
import types


def _ensure_postgrest_stub() -> None:
    """Provide a minimal stub for the postgrest package when unavailable."""

    if "postgrest" in sys.modules:
        return

    postgrest_module = types.ModuleType("postgrest")
    exceptions_module = types.ModuleType("postgrest.exceptions")

    class APIError(Exception):
        def __init__(self, payload: dict | None = None):
            super().__init__(payload)
            self.code = (payload or {}).get("code") if isinstance(payload, dict) else None

    exceptions_module.APIError = APIError  # type: ignore[attr-defined]
    postgrest_module.exceptions = exceptions_module  # type: ignore[attr-defined]

    sys.modules["postgrest"] = postgrest_module
    sys.modules["postgrest.exceptions"] = exceptions_module


_ensure_postgrest_stub()
