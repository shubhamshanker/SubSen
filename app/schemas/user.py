"""User schemas."""
from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, EmailStr


class UserBase(BaseModel):
    email: EmailStr
    full_name: Optional[str] = None
    timezone: Optional[str] = "UTC"


class UserCreate(UserBase):
    password_hash: str


class UserUpdate(BaseModel):
    full_name: Optional[str] = None
    timezone: Optional[str] = None
    gmail_history_id: Optional[str] = None
    password_hash: Optional[str] = None


class UserRead(UserBase):
    id: str
    gmail_history_id: Optional[str] = None


class UserProfileUpdate(BaseModel):
    full_name: Optional[str] = None
    timezone: Optional[str] = None


class PasswordChangeRequest(BaseModel):
    current_password: str
    new_password: str
