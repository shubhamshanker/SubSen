#!/usr/bin/env python3
"""Execute the project SQL schema against Supabase."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import httpx

from app.config import settings

DEFAULT_SQL_PATH = Path(__file__).resolve().parent / "init_db.sql"


def read_sql(path: Path) -> str:
    if not path.exists():
        raise FileNotFoundError(f"SQL file not found: {path}")
    return path.read_text(encoding="utf-8")


def execute_sql(sql: str) -> None:
    url = f"{settings.supabase_url}/rest/v1/rpc/pg_execute"
    headers = {
        "apikey": settings.supabase_service_role_key,
        "Authorization": f"Bearer {settings.supabase_service_role_key}",
        "Content-Type": "application/json",
    }
    with httpx.Client() as client:
        response = client.post(url, headers=headers, json={"query": sql})
    if response.status_code >= 400:
        sys.stderr.write(f"Supabase returned error {response.status_code}: {response.text}\n")
        response.raise_for_status()


def main() -> None:
    parser = argparse.ArgumentParser(description="Apply Supabase schema for Email Subscription Parser")
    parser.add_argument("--sql-file", type=Path, default=DEFAULT_SQL_PATH, help="Path to SQL file")
    args = parser.parse_args()

    sql = read_sql(args.sql_file)
    execute_sql(sql)
    print("Database schema applied successfully.")


if __name__ == "__main__":
    main()
