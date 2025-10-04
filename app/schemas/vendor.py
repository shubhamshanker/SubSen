"""Vendor schemas."""
from __future__ import annotations

from typing import Optional

from pydantic import BaseModel


class VendorCreate(BaseModel):
    canonical_name: str
    domain: Optional[str] = None
    aliases: Optional[list[str]] = None
    category: Optional[str] = None
    logo_url: Optional[str] = None
    user_id: Optional[str] = None
