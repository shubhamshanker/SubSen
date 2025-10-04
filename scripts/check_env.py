#!/usr/bin/env python3
"""Validate required environment variables for the Email Subscription Parser backend.

Loads `.env` if present and checks for missing or placeholder values so misconfiguration is
caught early in local dev, CI, or deployment scripts.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

try:
    from dotenv import load_dotenv
except ImportError as exc:  # pragma: no cover - safety net when dependency missing
    sys.stderr.write("python-dotenv is required to run this script. Install dependencies first.\n")
    raise SystemExit(1) from exc

ENV_FILE = Path(__file__).resolve().parent.parent / ".env"

if ENV_FILE.exists():
    load_dotenv(ENV_FILE)

REQUIRED_KEYS = {
    "NEXT_PUBLIC_SUPABASE_URL": "Supabase project URL",
    "NEXT_PUBLIC_SUPABASE_ANON_KEY": "Supabase anon key (for client calls, if used)",
    "SUPABASE_SERVICE_ROLE_KEY": "Supabase service role key",
    "SUPABASE_JWT_SECRET": "Supabase JWT secret",
    "GOOGLE_CLIENT_ID": "Google OAuth client ID",
    "GOOGLE_CLIENT_SECRET": "Google OAuth client secret",
    "GMAIL_REDIRECT_URI": "Gmail OAuth redirect URI",
    "SECRET_KEY": "FastAPI signing secret (>=32 bytes)",
    "STRIPE_SECRET_KEY": "Stripe API secret key",
    "STRIPE_WEBHOOK_SECRET": "Stripe webhook secret",
    "RESEND_API_KEY": "Resend API key",
    "PASSWORD_RESET_REDIRECT_URL": "URL where Supabase should redirect after password reset",
    "FRONTEND_APP_URL": "Frontend application base URL",
    "ALERT_CRON_TOKEN": "Alert cron bearer token",
    "REDIS_HOST": "Redis host",
    "REDIS_PORT": "Redis port",
}

PLACEHOLDER_PREFIXES = (
    "replace",
    "your-",
    "set-a",
    "generate-",
    "pk_test",
    "sk_test",
    "whsec",
)

missing: list[str] = []
placeholders: list[str] = []

for key, description in REQUIRED_KEYS.items():
    value = os.getenv(key)
    if not value:
        missing.append(f"{key} ({description})")
        continue

    prefix = value.lower()
    if prefix.startswith(PLACEHOLDER_PREFIXES):
        placeholders.append(f"{key} currently set to placeholder value")

if missing or placeholders:
    if missing:
        sys.stderr.write("Missing required environment variables:\n")
        for item in missing:
            sys.stderr.write(f"  - {item}\n")
    if placeholders:
        sys.stderr.write("\nPlaceholder values detected (update before running the app):\n")
        for item in placeholders:
            sys.stderr.write(f"  - {item}\n")
    raise SystemExit(1)

print("All required environment variables look good.")
