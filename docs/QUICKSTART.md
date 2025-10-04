# 🚀 Quick Start Guide - Production MVP

## Prerequisites
```bash
Python 3.10+
Redis (Docker or local)
Supabase account
Gmail API credentials
Stripe account
```

## 1. Database Setup (5 minutes)

### Run these SQL scripts in Supabase SQL Editor:

```sql
-- 1. Vendors table
CREATE TABLE vendors (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  canonical_name TEXT NOT NULL UNIQUE,
  domain TEXT,
  aliases TEXT[],
  category TEXT,
  logo_url TEXT,
  created_at TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX idx_vendors_domain ON vendors(domain);
CREATE INDEX idx_vendors_aliases ON vendors USING GIN(aliases);

-- 2. OAuth tokens (encrypted)
CREATE TABLE oauth_tokens (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  provider TEXT NOT NULL DEFAULT 'google',
  access_token_encrypted TEXT NOT NULL,
  refresh_token_encrypted TEXT NOT NULL,
  expires_at TIMESTAMPTZ NOT NULL,
  scope TEXT[],
  created_at TIMESTAMPTZ DEFAULT NOW(),
  UNIQUE(user_id, provider)
);

-- 3. Enhance emails table
ALTER TABLE emails 
  ADD COLUMN IF NOT EXISTS history_id TEXT,
  ADD COLUMN IF NOT EXISTS internal_date TIMESTAMPTZ,
  ADD COLUMN IF NOT EXISTS from_domain TEXT,
  ADD COLUMN IF NOT EXISTS headers JSONB,
  ADD COLUMN IF NOT EXISTS body_hash TEXT,
  ADD COLUMN IF NOT EXISTS model_version TEXT;

CREATE INDEX idx_emails_history ON emails(user_id, history_id);
CREATE UNIQUE INDEX idx_emails_idempotency ON emails(user_id, gmail_message_id, body_hash);

-- 4. Charges table (CRITICAL)
CREATE TABLE charges (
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
CREATE INDEX idx_charges_user_billed ON charges(user_id, billed_at);
CREATE INDEX idx_charges_user_vendor ON charges(user_id, vendor_id, billed_at);
CREATE INDEX idx_charges_status ON charges(status) WHERE status = 'posted';

-- 5. Enhance subscriptions table
ALTER TABLE subscriptions
  ADD COLUMN IF NOT EXISTS vendor_id UUID REFERENCES vendors(id),
  ADD COLUMN IF NOT EXISTS subscription_type TEXT DEFAULT 'recurring' 
    CHECK (subscription_type IN ('one_time', 'recurring')),
  ADD COLUMN IF NOT EXISTS billing_interval TEXT 
    CHECK (billing_interval IN ('monthly', 'quarterly', 'yearly', 'one_time')),
  ADD COLUMN IF NOT EXISTS start_date DATE,
  ADD COLUMN IF NOT EXISTS end_date DATE,
  ADD COLUMN IF NOT EXISTS plan_name TEXT,
  ADD COLUMN IF NOT EXISTS external_ref TEXT,
  ADD COLUMN IF NOT EXISTS model_version TEXT,
  ADD COLUMN IF NOT EXISTS meta JSONB;

CREATE UNIQUE INDEX idx_subs_unique_active ON subscriptions(user_id, vendor_id, plan_name, currency) 
  WHERE status = 'active';
CREATE INDEX idx_subs_user_next_charge ON subscriptions(user_id, next_charge_date);

-- 6. Add timezone to users
ALTER TABLE users
  ADD COLUMN IF NOT EXISTS timezone TEXT DEFAULT 'UTC';

-- 7. FX rates table
CREATE TABLE fx_rates (
  date DATE NOT NULL,
  from_currency TEXT NOT NULL,
  to_currency TEXT NOT NULL,
  rate NUMERIC(12,6) NOT NULL,
  PRIMARY KEY (date, from_currency, to_currency)
);
CREATE INDEX idx_fx_rates_date ON fx_rates(date DESC);

-- 8. SQL functions for analytics
CREATE OR REPLACE FUNCTION get_monthly_charges(
    p_user_id UUID,
    p_start_date TIMESTAMPTZ,
    p_end_date TIMESTAMPTZ
)
RETURNS TABLE (
    total_spend NUMERIC,
    charge_count BIGINT,
    vendors JSONB,
    by_currency JSONB
) AS $$
BEGIN
    RETURN QUERY
    SELECT
        COALESCE(SUM(c.amount), 0) as total_spend,
        COUNT(*) as charge_count,
        jsonb_agg(
            jsonb_build_object(
                'vendor', v.canonical_name,
                'amount', c.amount,
                'currency', c.currency,
                'billed_at', c.billed_at
            )
        ) as vendors,
        jsonb_object_agg(c.currency, SUM(c.amount)) as by_currency
    FROM charges c
    LEFT JOIN vendors v ON c.vendor_id = v.id
    WHERE c.user_id = p_user_id
      AND c.status = 'posted'
      AND c.billed_at >= p_start_date
      AND c.billed_at < p_end_date
    GROUP BY c.user_id;
END;
$$ LANGUAGE plpgsql;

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
        EXTRACT(MONTH FROM c.billed_at)::INTEGER as month,
        SUM(c.amount) as month_total,
        COUNT(*) as charge_count
    FROM charges c
    WHERE c.user_id = p_user_id
      AND c.status = 'posted'
      AND EXTRACT(YEAR FROM c.billed_at) = p_year
    GROUP BY EXTRACT(MONTH FROM c.billed_at)
    ORDER BY month;
END;
$$ LANGUAGE plpgsql;
```

## 2. Project Setup (5 minutes)

```bash
# Clone/create project
mkdir email-subscription-parser && cd email-subscription-parser

# Create virtual environment
python3.10 -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Download spaCy model
python -m spacy download en_core_web_sm

# Setup Redis
docker run -d -p 6379:6379 --name redis redis:7-alpine
```

## 3. Configuration (2 minutes)

Copy `.env.example` to `.env`, then populate real values in `.env`.

**Add Redis config:**
```bash
echo "REDIS_HOST=localhost" >> .env
echo "REDIS_PORT=6379" >> .env
```

Run `python scripts/check_env.py` to verify required environment variables before starting services.

## 4. ML Model Training (10-15 minutes)

```bash
# Export your Gmail data (2017-2024, 10k emails)
python scripts/export_gmail_data.py

# Label training data (manual or semi-automated)
# Create: data/labeled/training_data.json
# Format: [{"subject": "...", "body": "...", "label": "subscription"}, ...]

# Train model
python scripts/train_model.py
```

**Expected output:**
```
F1 Score (macro): 0.87
✅ Model saved: pipeline_v1.pkl
```

## 5. Start Services (2 minutes)

### Terminal 1 - Celery Worker
```bash
celery -A app.workers.celery_app worker --loglevel=info -Q emails
```

### Terminal 2 - FastAPI Server
```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### Terminal 3 - FX Rate Sync (daily cron)
```bash
python scripts/sync_fx_rates.py
```

## 6. Test the System (5 minutes)

```bash
# Check health
curl http://localhost:8000/health

# Check API docs
open http://localhost:8000/docs

# Test OAuth flow
curl http://localhost:8000/api/v1/gmail/oauth/authorize

# After OAuth, sync emails
curl -X POST http://localhost:8000/api/v1/gmail/sync \
  -H "Authorization: Bearer YOUR_JWT_TOKEN"
```

## 7. Monitor Processing

```bash
# Check job status
curl http://localhost:8000/api/v1/gmail/sync/status/{job_id}

# View charges
curl http://localhost:8000/api/v1/charges \
  -H "Authorization: Bearer YOUR_JWT_TOKEN"

# View analytics
curl http://localhost:8000/api/v1/analytics/monthly-spend/2024/10 \
  -H "Authorization: Bearer YOUR_JWT_TOKEN"
```

## Key Implementation Files (Priority Order)

### Phase 1: Core Infrastructure (Day 1-2)
1. `app/config.py` - Settings
2. `app/main.py` - FastAPI app
3. `app/services/supabase.py` - Database client
4. `app/utils/encryption.py` - Token encryption
5. `app/utils/logger.py` - Logging

### Phase 2: Authentication & Gmail (Day 3-4)
6. `app/api/v1/auth.py` - Auth endpoints
7. `app/api/v1/gmail.py` - OAuth & sync
8. `app/core/gmail_client.py` - Gmail API wrapper
9. `app/db/repositories/user.py` - User operations

### Phase 3: Async Processing (Day 5-6)
10. `app/workers/celery_app.py` - Celery config
11. `app/workers/email_processor.py` - Job pipeline
12. `app/db/repositories/email.py` - Email operations

### Phase 4: ML & Parsing (Day 7-8)
13. `app/ml/train.py` - Model training
14. `app/core/ml_classifier.py` - Inference
15. `app/core/receipt_parser.py` - NLP parser
16. `scripts/train_model.py` - Training script

### Phase 5: Vendor & Charges (Day 9-10)
17. `app/core/vendor_resolver.py` - Fuzzy matching
18. `app/db/repositories/vendor.py` - Vendor operations
19. `app/db/repositories/charge.py` - Charge operations
20. `app/api/v1/charges.py` - Charge endpoints

### Phase 6: Analytics (Day 11-12)
21. `app/api/v1/analytics.py` - Analytics endpoints
22. `app/utils/currency.py` - FX conversion
23. `scripts/sync_fx_rates.py` - Daily FX sync

### Phase 7: Subscriptions & Stripe (Day 13-14)
24. `app/api/v1/subscriptions.py` - Subscription CRUD
25. `app/api/v1/stripe.py` - Webhooks
26. `app/db/repositories/subscription.py` - Subscription ops
27. `app/services/stripe_service.py` - Stripe client

## Production Deployment

```bash
# Build Docker image
docker build -t email-parser:latest .

# Run with docker-compose
docker-compose up -d

# Scale workers
docker-compose up -d --scale celery=3

# Check logs
docker-compose logs -f celery
```

## Performance Targets

- **Email Processing**: 100 emails/minute
- **ML Inference**: <100ms per email
- **API Response Time**: <200ms (p95)
- **Parse Success Rate**: >90%
- **ML Accuracy**: >85% F1 score

## Troubleshooting

### Issue: ML model not loading
```bash
# Check model files exist
ls -la app/ml/models/

# Retrain if needed
python scripts/train_model.py
```

### Issue: Celery not processing
```bash
# Check Redis connection
redis-cli ping

# Check Celery logs
celery -A app.workers.celery_app inspect active
```

### Issue: Parser failing
```bash
# Check dead letter queue
curl http://localhost:8000/api/v1/admin/failed-parses

# View specific failure
curl http://localhost:8000/api/v1/emails/{id}
```

## Next Steps

1. ✅ Complete core MVP (14 days)
2. 🔄 User feedback & iteration
3. 📊 Add more analytics views
4. 🤖 Improve ML model with active learning
5. 🎨 Build frontend UI
6. 🚀 Production deployment
7. 📈 Scale infrastructure

## Support

- **Documentation**: http://localhost:8000/docs
- **Health Check**: http://localhost:8000/health
- **Logs**: Check `logs/` directory

---

**Total Setup Time: ~45 minutes** (excluding ML training)
