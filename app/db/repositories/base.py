"""Shared repository utilities."""
from __future__ import annotations

from typing import Any, Generic, Sequence, TypeVar

from app.db.base import Client, get_db

T = TypeVar("T")


class BaseRepository(Generic[T]):
    """Base repository that exposes a Supabase table handle."""

    table_name: str

    def __init__(self, client: Client | None = None) -> None:
        self._client = client or get_db()

    @property
    def client(self) -> Client:
        return self._client

    @property
    def table(self):  # type: ignore[no-any-unimported]
        return self._client.table(self.table_name)

    @staticmethod
    def _unwrap_response(response: Any) -> Any:
        data = getattr(response, "data", None)
        if data is not None:
            return data
        if isinstance(response, dict) and "data" in response:
            return response["data"]
        return response

    @staticmethod
    def _unwrap_single(response: Any) -> Any:
        data = BaseRepository._unwrap_response(response)
        if isinstance(data, Sequence) and not isinstance(data, (str, bytes, bytearray)):
            if not data:
                raise ValueError("Expected at least one row in response")
            return data[0]
        return data

    @staticmethod
    def _execute(builder: Any, *, single: bool = False) -> Any:
        if hasattr(builder, "select"):
            try:
                builder = builder.select("*")
            except TypeError:
                builder = builder.select("*")
            if single and hasattr(builder, "single"):
                builder = builder.single()
        response = builder.execute()
        return (
            BaseRepository._unwrap_single(response)
            if single
            else BaseRepository._unwrap_response(response)
        )
