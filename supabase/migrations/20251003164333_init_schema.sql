-- Supabase schema for Email Subscription Parser

-- Extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- Users table (app-specific metadata; distinct from auth.users)
CREATE TABLE IF NOT EXISTS users (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  email TEXT NOT NULL UNIQUE,
  password_hash TEXT NOT NULL,
  full_name TEXT,
  timezone TEXT DEFAULT 'UTC',
  gmail_history_id TEXT,
  created_at TIMESTAMPTZ DEFAULT NOW(),
  updated_at TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);

-- Vendors table
CREATE TABLE IF NOT EXISTS vendors (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID REFERENCES users(id) ON DELETE CASCADE,
  canonical_name TEXT NOT NULL,
  domain TEXT,
  aliases TEXT[],
  category TEXT,
  logo_url TEXT,
  created_at TIMESTAMPTZ DEFAULT NOW(),
  UNIQUE(canonical_name, user_id)
);
CREATE INDEX IF NOT EXISTS idx_vendors_domain ON vendors(domain);
CREATE INDEX IF NOT EXISTS idx_vendors_aliases ON vendors USING GIN(aliases);

-- Emails table (fresh ingestion target; legacy data should live in emails_train)
CREATE TABLE IF NOT EXISTS emails (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  gmail_message_id TEXT NOT NULL,
  subject TEXT,
  snippet TEXT,
  body TEXT,
  body_hash TEXT NOT NULL,
  from_email TEXT,
  history_id TEXT,
  internal_date TIMESTAMPTZ,
  headers JSONB,
  model_version TEXT,
  parsed_category TEXT,
  parse_status TEXT,
  vendor_id UUID REFERENCES vendors(id),
  created_at TIMESTAMPTZ DEFAULT NOW(),
  updated_at TIMESTAMPTZ DEFAULT NOW()
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_emails_idempotency ON emails(user_id, gmail_message_id, body_hash);
CREATE INDEX IF NOT EXISTS idx_emails_user_history ON emails(user_id, history_id);

-- Subscriptions table
CREATE TABLE IF NOT EXISTS subscriptions (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  vendor_id UUID REFERENCES vendors(id),
  plan_name TEXT,
  subscription_type TEXT DEFAULT 'recurring' CHECK (subscription_type IN ('one_time', 'recurring')),
  billing_interval TEXT CHECK (billing_interval IN ('monthly', 'quarterly', 'yearly', 'one_time')),
  amount NUMERIC(12,2),
  currency TEXT DEFAULT 'USD',
  next_charge_date DATE,
  status TEXT DEFAULT 'active' CHECK (status IN ('active', 'paused', 'cancelled')),
  external_ref TEXT,
  model_version TEXT,
  meta JSONB,
  created_at TIMESTAMPTZ DEFAULT NOW(),
  updated_at TIMESTAMPTZ DEFAULT NOW()
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_subscriptions_unique_active ON subscriptions(user_id, vendor_id, plan_name, currency) WHERE status = 'active';
CREATE INDEX IF NOT EXISTS idx_subscriptions_user_status ON subscriptions(user_id, status);

-- OAuth tokens
CREATE TABLE IF NOT EXISTS oauth_tokens (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  provider TEXT NOT NULL DEFAULT 'google',
  access_token_encrypted TEXT NOT NULL,
  refresh_token_encrypted TEXT,
  expires_at TIMESTAMPTZ NOT NULL,
  scope TEXT[],
  created_at TIMESTAMPTZ DEFAULT NOW(),
  UNIQUE(user_id, provider)
);

-- Charges table (analytics source of truth)
CREATE TABLE IF NOT EXISTS charges (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  subscription_id UUID REFERENCES subscriptions(id) ON DELETE SET NULL,
  vendor_id UUID REFERENCES vendors(id),
  source_email_id UUID REFERENCES emails(id),
  amount NUMERIC(12,2) NOT NULL,
  currency TEXT NOT NULL DEFAULT 'USD',
  billed_at TIMESTAMPTZ NOT NULL,
  status TEXT NOT NULL DEFAULT 'posted' CHECK (status IN ('posted', 'refunded', 'void')),
  confidence REAL,
  meta JSONB,
  created_at TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_charges_user_billed ON charges(user_id, billed_at DESC);
CREATE INDEX IF NOT EXISTS idx_charges_user_vendor ON charges(user_id, vendor_id, billed_at DESC);
CREATE INDEX IF NOT EXISTS idx_charges_status_posted ON charges(status) WHERE status = 'posted';

-- FX rates table
CREATE TABLE IF NOT EXISTS fx_rates (
  date DATE NOT NULL,
  from_currency TEXT NOT NULL,
  to_currency TEXT NOT NULL,
  rate NUMERIC(12,6) NOT NULL,
  PRIMARY KEY (date, from_currency, to_currency)
);
CREATE INDEX IF NOT EXISTS idx_fx_rates_date ON fx_rates(date DESC);

-- Analytics helper functions
DROP FUNCTION IF EXISTS get_monthly_charges(UUID, TIMESTAMPTZ, TIMESTAMPTZ);
CREATE OR REPLACE FUNCTION get_monthly_charges(
    p_user_id UUID,
    p_start TIMESTAMPTZ,
    p_end TIMESTAMPTZ
)
RETURNS TABLE (
    total NUMERIC,
    charge_count BIGINT,
    vendors JSONB,
    by_currency JSONB
) AS $$
BEGIN
    RETURN QUERY
    SELECT
        COALESCE(SUM(c.amount), 0) AS total,
        COUNT(*) AS charge_count,
        jsonb_agg(jsonb_build_object('vendor', v.canonical_name, 'amount', c.amount)) AS vendors,
        jsonb_object_agg(c.currency, SUM(c.amount)) AS by_currency
    FROM charges c
    LEFT JOIN vendors v ON c.vendor_id = v.id
    WHERE c.user_id = p_user_id
      AND c.status = 'posted'
      AND c.billed_at >= p_start
      AND c.billed_at < p_end;
END;
$$ LANGUAGE plpgsql;

DROP FUNCTION IF EXISTS get_yearly_charges(UUID, INTEGER);
CREATE OR REPLACE FUNCTION get_yearly_charges(
    p_user_id UUID,
    p_year INTEGER
)
RETURNS TABLE (
    month INTEGER,
    month_total NUMERIC,
    charge_count BIGINT
) AS $$
BEGIN
    RETURN QUERY
    SELECT
        EXTRACT(MONTH FROM c.billed_at)::INTEGER AS month,
        SUM(c.amount) AS month_total,
        COUNT(*) AS charge_count
    FROM charges c
    WHERE c.user_id = p_user_id
      AND c.status = 'posted'
      AND EXTRACT(YEAR FROM c.billed_at) = p_year
    GROUP BY EXTRACT(MONTH FROM c.billed_at)
    ORDER BY month;
END;
$$ LANGUAGE plpgsql;

-- Ensure legacy training table remains untouched
-- (Expect existing `emails_train` table with historical data.)
