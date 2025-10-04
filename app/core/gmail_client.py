"""Gmail OAuth client utilities."""
from __future__ import annotations

import logging
import secrets
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Optional

logger = logging.getLogger(__name__)

try:  # pragma: no cover - optional dependency lookup
    from googleapiclient.discovery import build  # type: ignore
    from googleapiclient.http import BatchHttpRequest  # type: ignore
except ImportError:  # pragma: no cover
    build = None  # type: ignore
    BatchHttpRequest = None  # type: ignore

try:  # pragma: no cover - optional dependency lookup
    from google_auth_oauthlib.flow import Flow  # type: ignore
except ImportError:  # pragma: no cover
    Flow = None  # type: ignore

try:  # pragma: no cover - optional dependency lookup
    from google.oauth2.credentials import Credentials as GoogleCredentials  # type: ignore
except ImportError:  # pragma: no cover
    GoogleCredentials = None  # type: ignore

from app.config import settings

TOKEN_URI = "https://oauth2.googleapis.com/token"


@dataclass
class GmailMessage:
    """Parsed Gmail message data."""

    message_id: str
    subject: Optional[str]
    snippet: Optional[str]
    body: str
    from_email: Optional[str]
    internal_date: Optional[datetime]
    headers: dict[str, str]
    history_id: Optional[str]


@dataclass
class GmailSyncResult:
    """Result payload for a Gmail sync operation."""

    synced_count: int
    history_id: Optional[str]
    messages: list[GmailMessage]
    start_date: Optional[date] = None
    end_date: Optional[date] = None


@dataclass
class SimpleCredentials:
    """Fallback credentials container when google-auth is unavailable."""

    token: str
    refresh_token: Optional[str]
    expiry: Optional[datetime]
    scopes: list[str]


class GmailClient:
    """Wrapper around Google OAuth flow and Gmail API interactions."""

    DEFAULT_SCOPES = [
        "https://www.googleapis.com/auth/gmail.readonly",
    ]

    def __init__(self, scopes: Optional[list[str]] = None) -> None:
        self.scopes = scopes or self.DEFAULT_SCOPES

    @staticmethod
    def build_state(user_id: str) -> str:
        """Return a signed-looking state value tied to the user."""

        nonce = secrets.token_urlsafe(16)
        return f"{user_id}:{nonce}"

    @staticmethod
    def parse_state(state: str) -> str:
        """Extract the user id from a state string."""

        if ":" not in state:
            raise ValueError("Invalid state format")
        user_id, _ = state.split(":", 1)
        if not user_id:
            raise ValueError("Invalid state format")
        return user_id

    def _client_config(self) -> dict[str, Any]:
        return {
            "web": {
                "client_id": settings.google_client_id,
                "client_secret": settings.google_client_secret,
                "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                "token_uri": TOKEN_URI,
            }
        }

    def _flow(self):  # type: ignore[no-any-unimported]
        if Flow is None:  # pragma: no cover - dependency missing guard
            raise RuntimeError("google-auth-oauthlib is required. Install via `pip install google-auth-oauthlib`. ")
        return Flow.from_client_config(
            self._client_config(),
            scopes=self.scopes,
            redirect_uri=str(settings.gmail_redirect_uri),
        )

    def generate_authorization_url(self, state: str) -> str:
        """Return user-consent URL for Gmail OAuth."""

        flow = self._flow()
        authorization_url, _ = flow.authorization_url(
            access_type="offline",
            include_granted_scopes="true",
            prompt="consent",
            state=state,
        )
        return authorization_url

    def exchange_code_for_credentials(self, code: str):  # type: ignore[no-any-unimported]
        """Exchange the OAuth code for credentials."""

        flow = self._flow()
        flow.fetch_token(code=code)
        return flow.credentials

    def fetch_history_id(self, credentials) -> Optional[str]:  # type: ignore[no-any-unimported]
        """Fetch the latest Gmail history id for the account."""

        if build is None:  # pragma: no cover - dependency missing guard
            raise RuntimeError("google-api-python-client is required. Install via `pip install google-api-python-client`.")
        service = build("gmail", "v1", credentials=credentials, cache_discovery=False)
        profile = service.users().getProfile(userId="me").execute()
        history_id = profile.get("historyId")
        if history_id is None:
            return None
        return str(history_id)

    def _parse_message(self, message: dict[str, Any]) -> Optional[GmailMessage]:
        """Parse a Gmail API message into a GmailMessage object."""
        from app.utils.email_processing import (
            clean_email_address,
            extract_plain_text,
            parse_email_headers,
            parse_internal_date,
        )

        try:
            message_id = message.get("id", "")
            if not message_id:
                logger.warning("Message missing ID, skipping")
                return None

            # Extract basic fields
            snippet = message.get("snippet", "")
            internal_date_ms = message.get("internalDate")
            internal_date = parse_internal_date(internal_date_ms) if internal_date_ms else None

            # Parse payload
            payload = message.get("payload", {})
            headers_list = payload.get("headers", [])
            headers = parse_email_headers(headers_list)

            # Extract subject and from
            subject = headers.get("Subject")
            from_email = headers.get("From")
            if from_email:
                from_email = clean_email_address(from_email)

            # Extract body text
            body = extract_plain_text(payload)
            if not body:
                body = snippet  # Fallback to snippet if body extraction fails

            # Get history ID
            history_id = message.get("historyId")

            return GmailMessage(
                message_id=message_id,
                subject=subject,
                snippet=snippet,
                body=body,
                from_email=from_email,
                internal_date=internal_date,
                headers=headers,
                history_id=history_id,
            )
        except Exception as exc:
            logger.error(f"Failed to parse message: {exc}")
            return None

    def sync_messages(
        self,
        credentials,
        *,
        history_id: Optional[str] = None,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        max_emails: Optional[int] = None,
    ) -> GmailSyncResult:  # type: ignore[no-any-unimported]
        """Fetch and parse Gmail messages within the specified date range.

        Args:
            credentials: Google OAuth credentials
            history_id: Optional history ID for incremental sync (not yet implemented)
            start_date: Start date for fetching messages
            end_date: End date for fetching messages
            max_emails: Maximum number of emails to sync (default: 50, max: 500)

        Returns:
            GmailSyncResult with parsed messages and metadata
        """
        if build is None:  # pragma: no cover - dependency missing guard
            raise RuntimeError("google-api-python-client is required. Install via `pip install google-api-python-client`.")

        if BatchHttpRequest is None:  # pragma: no cover - dependency missing guard
            raise RuntimeError("googleapiclient.http is required for batch requests.")

        try:
            # Build Gmail service
            try:
                service = build("gmail", "v1", credentials=credentials, cache_discovery=False)
                logger.info(f"Successfully built Gmail service")
            except Exception as exc:
                logger.error(f"Failed to build Gmail service: {exc}", exc_info=True)
                raise

            # Apply limits
            max_emails = max_emails or 50  # Default to 50
            max_emails = min(max_emails, 500)  # Cap at 500
            logger.info(f"Starting Gmail sync from {start_date} to {end_date} (max {max_emails} emails)")

            # Build query string for date filtering
            query_parts = []
            if start_date:
                query_parts.append(f"after:{start_date.strftime('%Y/%m/%d')}")
            if end_date:
                query_parts.append(f"before:{end_date.strftime('%Y/%m/%d')}")

            query = " ".join(query_parts) if query_parts else None
            logger.info(f"Gmail API query: {query}")

            # Fetch message IDs
            all_message_ids = []
            page_token = None

            # Fetch message IDs until we have enough or run out
            while len(all_message_ids) < max_emails:
                try:
                    # Fetch this page
                    remaining = max_emails - len(all_message_ids)
                    page_size = min(remaining, 100)  # Gmail API allows up to 500, but 100 is reasonable

                    results = service.users().messages().list(
                        userId="me",
                        q=query,
                        maxResults=page_size,
                        pageToken=page_token,
                    ).execute()

                    page_ids = results.get("messages", [])
                    all_message_ids.extend(page_ids)
                    logger.info(f"Fetched {len(page_ids)} message IDs (total: {len(all_message_ids)})")

                    # Check for next page
                    page_token = results.get("nextPageToken")
                    if not page_token:
                        break

                except Exception as exc:
                    logger.error(f"Error fetching message IDs: {exc}", exc_info=True)
                    break

            # Trim to max_emails
            all_message_ids = all_message_ids[:max_emails]
            logger.info(f"Will fetch {len(all_message_ids)} messages using batch requests")

            # Fetch messages in batches using Gmail API batch requests
            messages = []
            batch_size = 20  # Optimal batch size for Gmail API (avoids rate limits)
            failed_count = 0

            for batch_start in range(0, len(all_message_ids), batch_size):
                batch_ids = all_message_ids[batch_start:batch_start + batch_size]
                batch_messages = []

                def create_callback(message_list):
                    """Create callback for batch request."""
                    def callback(request_id, response, exception):
                        if exception:
                            nonlocal failed_count
                            failed_count += 1
                            logger.error(f"Batch request failed for message: {exception}")
                            return

                        parsed = self._parse_message(response)
                        if parsed:
                            message_list.append(parsed)

                    return callback

                # Create batch request using new API-specific endpoint
                batch = service.new_batch_http_request()
                for msg_ref in batch_ids:
                    msg_id = msg_ref.get("id")
                    if msg_id:
                        batch.add(
                            service.users().messages().get(userId="me", id=msg_id, format="full"),
                            callback=create_callback(batch_messages)
                        )

                # Execute batch
                try:
                    batch.execute()
                    messages.extend(batch_messages)
                    progress = ((batch_start + len(batch_ids)) / len(all_message_ids)) * 100
                    logger.info(f"Batch {batch_start//batch_size + 1} complete: {len(batch_messages)} messages parsed ({progress:.1f}% complete)")
                except Exception as exc:
                    logger.error(f"Batch execution failed: {exc}", exc_info=True)
                    continue

            logger.info(f"Successfully fetched {len(messages)} messages ({failed_count} failed)")

            # Get latest history ID from profile
            latest_history_id = history_id
            try:
                profile = service.users().getProfile(userId="me").execute()
                latest_history_id = profile.get("historyId")
            except Exception as exc:
                logger.warning(f"Failed to fetch updated history ID: {exc}")

            return GmailSyncResult(
                synced_count=len(messages),
                history_id=latest_history_id,
                messages=messages,
                start_date=start_date,
                end_date=end_date,
            )

        except Exception as exc:
            logger.error(f"Gmail sync failed: {exc}", exc_info=True)
            # Return empty result on failure
            return GmailSyncResult(
                synced_count=0,
                history_id=history_id,
                messages=[],
                start_date=start_date,
                end_date=end_date,
            )


def build_credentials(
    *,
    access_token: str,
    refresh_token: Optional[str],
    expiry: Optional[datetime],
    scopes: Optional[list[str]] = None,
) -> Any:  # type: ignore[no-any-unimported]
    """Helper to build credentials even when google-auth is unavailable."""
    from datetime import timezone as tz

    scopes_list = scopes or GmailClient.DEFAULT_SCOPES
    if GoogleCredentials is None:  # pragma: no cover - dependency missing guard
        return SimpleCredentials(
            token=access_token,
            refresh_token=refresh_token,
            expiry=expiry,
            scopes=scopes_list,
        )

    # Google's credentials library uses timezone-naive datetimes internally
    # Convert timezone-aware to naive UTC for compatibility
    if expiry and expiry.tzinfo is not None:
        expiry = expiry.replace(tzinfo=None)

    credentials = GoogleCredentials(
        token=access_token,
        refresh_token=refresh_token,
        token_uri=TOKEN_URI,
        client_id=settings.google_client_id,
        client_secret=settings.google_client_secret,
        scopes=scopes_list,
    )
    if expiry:
        credentials.expiry = expiry
    return credentials


__all__ = [
    "GmailClient",
    "GmailMessage",
    "GmailSyncResult",
    "SimpleCredentials",
    "build_credentials",
]
