"""Shared FastAPI dependencies for authentication."""
from __future__ import annotations

from typing import Any, Dict

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer

from app.core.security import decode_access_token
from app.db.repositories.email import EmailRepository
from app.db.repositories.oauth_token import OAuthTokenRepository
from app.db.repositories.user import UserRepository

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")


def get_user_repository() -> UserRepository:
    """Provide a UserRepository instance."""

    return UserRepository()


def get_oauth_token_repository() -> OAuthTokenRepository:
    """Provide an OAuthTokenRepository instance."""

    return OAuthTokenRepository()


def get_email_repository() -> EmailRepository:
    """Provide an EmailRepository instance."""

    return EmailRepository()


async def get_current_user(
    token: str = Depends(oauth2_scheme),
    user_repo: UserRepository = Depends(get_user_repository),
) -> Dict[str, Any]:
    """Retrieve the current user from the provided bearer token."""

    try:
        payload = decode_access_token(token)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token missing subject",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = user_repo.get_by_id(user_id)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return user
