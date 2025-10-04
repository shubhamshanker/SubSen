"""User profile endpoints."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.deps import get_current_user, get_user_repository
from app.core.security import get_password_hash, verify_password
from app.db.repositories.user import UserRepository
from app.schemas.user import PasswordChangeRequest, UserProfileUpdate, UserRead, UserUpdate

router = APIRouter(prefix="/api/v1/users", tags=["users"])


def _sanitize_user(payload: dict[str, Any]) -> UserRead:
    return UserRead(
        id=payload["id"],
        email=payload["email"],
        full_name=payload.get("full_name"),
        timezone=payload.get("timezone"),
        gmail_history_id=payload.get("gmail_history_id"),
    )


@router.get("/me", response_model=UserRead)
def read_profile(current_user: dict[str, Any] = Depends(get_current_user)) -> UserRead:
    """Return the current authenticated user profile."""

    return _sanitize_user(current_user)


@router.put("/me", response_model=UserRead)
def update_profile(
    payload: UserProfileUpdate,
    current_user: dict[str, Any] = Depends(get_current_user),
    user_repo: UserRepository = Depends(get_user_repository),
) -> UserRead:
    """Update the current user's profile."""

    update = UserUpdate(full_name=payload.full_name, timezone=payload.timezone)
    updated = user_repo.update(current_user["id"], update)
    return _sanitize_user(updated)


@router.post("/me/password")
def change_password(
    payload: PasswordChangeRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
    user_repo: UserRepository = Depends(get_user_repository),
) -> dict[str, str]:
    """Change the current user's password."""

    stored_hash = current_user.get("password_hash")
    if not stored_hash or not verify_password(payload.current_password, stored_hash):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Current password is incorrect")

    user_repo.update(
        current_user["id"],
        UserUpdate(password_hash=get_password_hash(payload.new_password)),
    )
    return {"status": "password_updated"}
