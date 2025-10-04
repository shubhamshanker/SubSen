"""Gmail OAuth and sync routes."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
import calendar
import logging
from typing import Any, Optional

from fastapi import APIRouter, Body, Depends, HTTPException, Response, status
from fastapi.responses import RedirectResponse

from app.api.deps import (
    get_current_user,
    get_email_repository,
    get_oauth_token_repository,
    get_user_repository,
)
from app.config import settings
from app.core.gmail_client import GmailClient, GmailMessage, GmailSyncResult, build_credentials
from app.db.repositories.email import EmailRepository
from app.db.repositories.oauth_token import OAuthTokenRepository
from app.db.repositories.user import UserRepository
from app.schemas.email import EmailCreate
from app.schemas.gmail import (
    GmailAuthorizeResponse,
    GmailSyncRequest,
    GmailSyncResponse,
)
from app.schemas.oauth_token import OAuthTokenUpsert
from app.schemas.user import UserUpdate
from app.utils.email_processing import compute_body_hash
from app.utils.encryption import decrypt_text, encrypt_text

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/gmail", tags=["gmail"])


def get_gmail_client() -> GmailClient:
    """Return Gmail client instance."""

    return GmailClient()


@router.get("/oauth/authorize", response_model=GmailAuthorizeResponse)
def authorize(
    current_user: dict[str, Any] = Depends(get_current_user),
    gmail_client: GmailClient = Depends(get_gmail_client),
) -> GmailAuthorizeResponse:
    """Return the Google consent screen URL."""

    state = GmailClient.build_state(current_user["id"])
    authorization_url = gmail_client.generate_authorization_url(state)
    return GmailAuthorizeResponse(authorization_url=authorization_url, state=state)


def _ensure_expiry(expiry: Optional[datetime]) -> datetime:
    if expiry is None:
        return datetime.now(timezone.utc) + timedelta(hours=1)
    if expiry.tzinfo is None:
        return expiry.replace(tzinfo=timezone.utc)
    return expiry


@router.get("/oauth/callback")
def callback(
    code: str,
    state: str,
    gmail_client: GmailClient = Depends(get_gmail_client),
    token_repo: OAuthTokenRepository = Depends(get_oauth_token_repository),
    user_repo: UserRepository = Depends(get_user_repository),
) -> Response:
    """Handle OAuth callback, store tokens, and capture Gmail history id."""

    # Parse and validate state
    try:
        user_id = GmailClient.parse_state(state)
        logger.info(f"Processing Gmail OAuth callback for user: {user_id}")
    except ValueError as exc:
        logger.error(f"Invalid OAuth state received: {state}")
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid state") from exc

    # Exchange code for credentials
    try:
        credentials = gmail_client.exchange_code_for_credentials(code)
        logger.info(f"Successfully exchanged OAuth code for credentials for user: {user_id}")
    except Exception as exc:
        logger.error(f"Failed to exchange OAuth code for user {user_id}: {exc}")
        frontend_url = str(settings.frontend_url).rstrip('/')
        redirect_url = f"{frontend_url}/dashboard?gmail=error&message=auth_failed"
        return RedirectResponse(url=redirect_url, status_code=status.HTTP_303_SEE_OTHER)

    # Validate credentials
    access_token = getattr(credentials, "token", None)
    refresh_token = getattr(credentials, "refresh_token", None)

    if not access_token:
        logger.error(f"Missing access token in credentials for user: {user_id}")
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing access token")

    # Prepare token data
    expires_at = _ensure_expiry(getattr(credentials, "expiry", None))
    scopes = list(getattr(credentials, "scopes", GmailClient.DEFAULT_SCOPES))

    # Store OAuth tokens
    try:
        token_repo.upsert(
            OAuthTokenUpsert(
                user_id=user_id,
                access_token_encrypted=encrypt_text(access_token),
                refresh_token_encrypted=encrypt_text(refresh_token) if refresh_token else None,
                expires_at=expires_at,
                scope=scopes,
            )
        )
        logger.info(f"Successfully stored OAuth tokens for user: {user_id}")
    except Exception as exc:
        logger.error(f"Failed to store OAuth tokens for user {user_id}: {exc}")
        frontend_url = str(settings.frontend_url).rstrip('/')
        redirect_url = f"{frontend_url}/dashboard?gmail=error&message=storage_failed"
        return RedirectResponse(url=redirect_url, status_code=status.HTTP_303_SEE_OTHER)

    # Fetch and store Gmail history ID
    try:
        history_id = gmail_client.fetch_history_id(credentials)
        user_repo.update(user_id, UserUpdate(gmail_history_id=history_id))
        logger.info(f"Successfully fetched and stored Gmail history ID for user: {user_id}")
    except Exception as exc:
        logger.warning(f"Failed to fetch Gmail history ID for user {user_id}: {exc}")
        # This is not critical - user can still use Gmail, just without incremental sync

    # Redirect to frontend with success message
    frontend_url = str(settings.frontend_url).rstrip('/')
    redirect_url = f"{frontend_url}/dashboard?gmail=connected"
    logger.info(f"Redirecting user {user_id} to: {redirect_url}")
    return RedirectResponse(url=redirect_url, status_code=status.HTTP_303_SEE_OTHER)


def _parse_expires_at(raw: Any) -> Optional[datetime]:
    if raw is None:
        return None
    if isinstance(raw, datetime):
        return raw if raw.tzinfo else raw.replace(tzinfo=timezone.utc)
    if isinstance(raw, str):
        try:
            parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        except ValueError:
            return None
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
    return None


@router.post("/sync", response_model=GmailSyncResponse)
def sync(
    payload: Optional[GmailSyncRequest] = Body(default=None),
    current_user: dict[str, Any] = Depends(get_current_user),
    token_repo: OAuthTokenRepository = Depends(get_oauth_token_repository),
    user_repo: UserRepository = Depends(get_user_repository),
    email_repo: EmailRepository = Depends(get_email_repository),
    gmail_client: GmailClient = Depends(get_gmail_client),
) -> GmailSyncResponse:
    """Trigger a synchronous Gmail sync using stored tokens."""

    user_id = current_user["id"]
    logger.info(f"Starting Gmail sync for user {user_id}")

    # Get OAuth tokens
    token_record = token_repo.get_for_user(user_id)
    if not token_record:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Gmail account not connected")

    # Build credentials
    expires_at = _parse_expires_at(token_record.get("expires_at"))
    credentials = build_credentials(
        access_token=decrypt_text(token_record["access_token_encrypted"]),
        refresh_token=decrypt_text(token_record["refresh_token_encrypted"]) if token_record.get("refresh_token_encrypted") else None,
        expiry=expires_at,
        scopes=token_record.get("scope"),
    )

    # Determine sync window
    requested_history_id = payload.history_id if payload else None
    starting_history_id = requested_history_id or current_user.get("gmail_history_id")

    sync_request = payload or GmailSyncRequest()
    start_date, end_date = _resolve_sync_window(sync_request)
    max_emails = sync_request.max_emails or 50

    # Fetch messages from Gmail
    try:
        result: GmailSyncResult = gmail_client.sync_messages(
            credentials,
            history_id=starting_history_id,
            start_date=start_date,
            end_date=end_date,
            max_emails=max_emails,
        )
        logger.info(f"Fetched {len(result.messages)} messages from Gmail for user {user_id}")
    except Exception as exc:
        logger.error(f"Failed to fetch messages from Gmail for user {user_id}: {exc}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to fetch messages from Gmail"
        ) from exc

    # Store messages in database
    stored_count = 0
    skipped_count = 0

    for message in result.messages:
        try:
            # Compute body hash for deduplication
            body_hash = compute_body_hash(message.body)

            # Check if email already exists
            if email_repo.exists_by_hash(user_id, body_hash):
                skipped_count += 1
                logger.debug(f"Skipping duplicate email {message.message_id}")
                continue

            # Create email record
            email_create = EmailCreate(
                user_id=user_id,
                gmail_message_id=message.message_id,
                subject=message.subject,
                snippet=message.snippet,
                body=message.body,
                body_hash=body_hash,
                from_email=message.from_email,
                history_id=message.history_id,
                internal_date=message.internal_date,
                headers=message.headers,
            )

            # Store in database
            email_repo.create(email_create)
            stored_count += 1

        except Exception as exc:
            logger.error(f"Failed to store email {message.message_id} for user {user_id}: {exc}")
            # Continue processing other emails
            continue

    logger.info(f"Stored {stored_count} new emails for user {user_id} (skipped {skipped_count} duplicates)")

    # Update user's history ID
    if result.history_id and result.history_id != current_user.get("gmail_history_id"):
        try:
            user_repo.update(user_id, UserUpdate(gmail_history_id=result.history_id))
            logger.info(f"Updated history ID for user {user_id}")
        except Exception as exc:
            logger.warning(f"Failed to update history ID for user {user_id}: {exc}")

    return GmailSyncResponse(
        synced_count=stored_count,
        skipped_count=skipped_count,
        history_id=result.history_id or starting_history_id,
        start_date=result.start_date or start_date,
        end_date=result.end_date or end_date,
    )


def _resolve_sync_window(payload: GmailSyncRequest) -> tuple[Optional[date], date]:
    today = datetime.now(timezone.utc).date()
    end_date = payload.end_date or today
    start_date = payload.start_date
    if payload.months:
        start_date = _subtract_months(end_date, payload.months)
    return start_date, end_date


def _subtract_months(anchor: date, months: int) -> date:
    year = anchor.year
    month = anchor.month - months
    while month <= 0:
        month += 12
        year -= 1
    day = min(anchor.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


@router.delete("/oauth/disconnect")
def disconnect(
    current_user: dict[str, Any] = Depends(get_current_user),
    token_repo: OAuthTokenRepository = Depends(get_oauth_token_repository),
    user_repo: UserRepository = Depends(get_user_repository),
) -> dict[str, str]:
    """Disconnect Gmail by removing stored credentials."""

    record = token_repo.get_for_user(current_user["id"])
    token_id = record.get("id") if record else None
    if token_id:
        token_repo.delete(token_id)
    user_repo.update(current_user["id"], UserUpdate(gmail_history_id=None))
    return {"status": "disconnected"}
