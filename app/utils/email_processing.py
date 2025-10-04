"""Email processing utilities for parsing and hashing Gmail messages."""
from __future__ import annotations

import base64
import hashlib
import logging
from datetime import datetime, timezone
from email import message_from_string
from typing import Any, Optional

logger = logging.getLogger(__name__)


def compute_body_hash(body: str) -> str:
    """Compute SHA256 hash of email body for deduplication."""
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


def parse_email_headers(headers: list[dict[str, str]]) -> dict[str, str]:
    """Parse Gmail API headers into a dictionary."""
    result = {}
    for header in headers:
        name = header.get("name", "")
        value = header.get("value", "")
        if name and value:
            result[name] = value
    return result


def extract_plain_text(payload: dict[str, Any]) -> str:
    """Extract plain text body from Gmail message payload.

    Handles both simple and multipart messages.
    """
    body_text = ""

    # Check if this part has a body
    if "body" in payload and "data" in payload["body"]:
        try:
            decoded = base64.urlsafe_b64decode(payload["body"]["data"]).decode("utf-8", errors="ignore")
            body_text += decoded
        except Exception as exc:
            logger.warning(f"Failed to decode message body: {exc}")

    # Recursively process parts for multipart messages
    if "parts" in payload:
        for part in payload["parts"]:
            mime_type = part.get("mimeType", "")

            # Prefer plain text, fall back to HTML
            if mime_type == "text/plain":
                if "body" in part and "data" in part["body"]:
                    try:
                        decoded = base64.urlsafe_b64decode(part["body"]["data"]).decode("utf-8", errors="ignore")
                        body_text += decoded
                    except Exception as exc:
                        logger.warning(f"Failed to decode text/plain part: {exc}")

            elif mime_type == "text/html" and not body_text:
                # Only use HTML if no plain text found
                if "body" in part and "data" in part["body"]:
                    try:
                        decoded = base64.urlsafe_b64decode(part["body"]["data"]).decode("utf-8", errors="ignore")
                        body_text += decoded
                    except Exception as exc:
                        logger.warning(f"Failed to decode text/html part: {exc}")

            # Recursively handle nested parts
            elif "parts" in part:
                body_text += extract_plain_text(part)

    return body_text.strip()


def parse_internal_date(internal_date_ms: str) -> Optional[datetime]:
    """Convert Gmail's internalDate (milliseconds since epoch) to datetime."""
    try:
        timestamp_seconds = int(internal_date_ms) / 1000
        return datetime.fromtimestamp(timestamp_seconds, tz=timezone.utc)
    except (ValueError, TypeError) as exc:
        logger.warning(f"Failed to parse internal date {internal_date_ms}: {exc}")
        return None


def clean_email_address(email: str) -> str:
    """Extract clean email address from formatted string like 'Name <email@domain.com>'."""
    if "<" in email and ">" in email:
        start = email.index("<") + 1
        end = email.index(">")
        return email[start:end].strip()
    return email.strip()


__all__ = [
    "compute_body_hash",
    "parse_email_headers",
    "extract_plain_text",
    "parse_internal_date",
    "clean_email_address",
]
