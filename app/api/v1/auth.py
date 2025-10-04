"""Authentication API routes."""
from __future__ import annotations

from contextlib import suppress
from typing import Any, Dict, Iterable
import base64
import binascii

from fastapi import APIRouter, Depends, HTTPException, status
from supabase_auth.errors import AuthApiError, AuthInvalidCredentialsError
from jose import JWTError, jwt

from app.api.deps import get_user_repository
from app.core.security import create_access_token, get_password_hash, verify_password
from app.db.repositories.user import UserRepository
from app.schemas.auth import (
    AuthResponse,
    LoginRequest,
    PasswordResetConfirmRequest,
    PasswordResetRequest,
    RegisterRequest,
)
from app.schemas.user import UserCreate, UserRead, UserUpdate
from app.services.supabase import get_supabase_client
from app.config import settings

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


def _to_user_read(payload: Dict[str, Any]) -> UserRead:
    """Convert raw repository payload to a sanitized UserRead model."""

    return UserRead(
        id=payload["id"],
        email=payload["email"],
        full_name=payload.get("full_name"),
        timezone=payload.get("timezone"),
        gmail_history_id=payload.get("gmail_history_id"),
    )


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(
    data: RegisterRequest,
    user_repo: UserRepository = Depends(get_user_repository),
) -> AuthResponse:
    """Register a new user and return an access token."""

    if user_repo.get_by_email(str(data.email)):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email already registered")

    user_create = UserCreate(
        email=data.email,
        full_name=data.full_name,
        timezone=data.timezone or "UTC",
        password_hash=get_password_hash(data.password),
    )
    user = user_repo.create(user_create)
    token = create_access_token(user["id"])

    return AuthResponse(access_token=token, user=_to_user_read(user))


@router.post("/login", response_model=AuthResponse)
def login(
    data: LoginRequest,
    user_repo: UserRepository = Depends(get_user_repository),
) -> AuthResponse:
    """Authenticate a user and return an access token."""

    user = user_repo.get_by_email(str(data.email))
    if not user or not _password_matches(user, data.password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = create_access_token(user["id"])
    return AuthResponse(access_token=token, user=_to_user_read(user))


@router.post("/password/reset", status_code=status.HTTP_202_ACCEPTED)
def request_password_reset(data: PasswordResetRequest) -> Dict[str, str]:
    """Trigger Supabase to send a password reset email."""

    client = get_supabase_client()
    options: Dict[str, Any] = {}
    if settings.password_reset_redirect_url:
        options["redirect_to"] = str(settings.password_reset_redirect_url)

    try:
        client.auth.reset_password_for_email(str(data.email), options=options)
    except AuthInvalidCredentialsError:
        # Supabase hides whether the email exists; match that behaviour.
        pass
    except AuthApiError as exc:
        if exc.status >= 500:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Unable to process password reset",
            ) from exc
        # Treat client errors as accepted to avoid leaking account existence.
    return {"status": "accepted"}


@router.post("/password/reset/confirm", status_code=status.HTTP_200_OK)
def confirm_password_reset(
    data: PasswordResetConfirmRequest,
    user_repo: UserRepository = Depends(get_user_repository),
) -> Dict[str, str]:
    """Complete a Supabase password reset using the recovery token."""

    try:
        payload = _decode_supabase_token(data.token)
    except JWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired reset token",
        ) from exc

    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid reset token")

    client = get_supabase_client()
    try:
        client.auth.admin.update_user_by_id(user_id, {"password": data.new_password})
    except AuthApiError as exc:
        status_code = status.HTTP_400_BAD_REQUEST if exc.status < 500 else status.HTTP_502_BAD_GATEWAY
        raise HTTPException(status_code=status_code, detail="Unable to reset password") from exc

    # Best-effort update of any local password hash store.
    new_hash = get_password_hash(data.new_password)
    with suppress(Exception):
        user_repo.update(user_id, UserUpdate(password_hash=new_hash))

    return {"status": "password_updated"}


def _password_matches(user: Dict[str, Any], plain_password: str) -> bool:
    """Return True when the supplied password matches stored credentials."""

    password_hash = user.get("password_hash")
    if password_hash and verify_password(plain_password, password_hash):
        return True

    return _verify_with_supabase_password(user.get("email", ""), plain_password)


def _verify_with_supabase_password(email: str, password: str) -> bool:
    """Authenticate a user against Supabase when local hashes are missing."""

    if not email:
        return False

    client = get_supabase_client()
    try:
        client.auth.sign_in_with_password({"email": email, "password": password})
    except (AuthInvalidCredentialsError, AuthApiError):
        return False
    except Exception:  # pragma: no cover - unexpected Supabase failures
        return False
    else:
        with suppress(Exception):
            client.auth.sign_out()
        return True


def _decode_supabase_token(token: str) -> Dict[str, Any]:
    """Return the decoded Supabase recovery token payload."""

    last_error: JWTError | None = None
    for key in _supabase_secret_keys(settings.supabase_jwt_secret):
        try:
            return jwt.decode(
                token,
                key,
                algorithms=["HS256"],
                options={"verify_aud": False},
            )
        except JWTError as exc:
            last_error = exc
    raise JWTError("Supabase token verification failed") from last_error


def _supabase_secret_keys(secret: str) -> Iterable[bytes | str]:
    """Yield candidate keys for Supabase JWT verification."""

    normalized = secret.strip()
    if normalized:
        yield normalized

    padded = normalized + "=" * (-len(normalized) % 4)
    for decoder in (base64.urlsafe_b64decode, base64.b64decode):
        try:
            decoded = decoder(padded.encode())
        except (ValueError, binascii.Error):
            continue
        if decoded:
            yield decoded
