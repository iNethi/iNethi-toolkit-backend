# Paystack Integration - Docker Setup Guide

## Overview

The Paystack payment module has been integrated into the Django project. All configuration is complete. This guide walks through completing the setup inside Docker.

## Current Status

✅ **Already Completed:**
- Payment Paystack module created (15 files)
- URLs configured in `inethi/urls.py`
- `payment_paystack` added to `INSTALLED_APPS`
- Paystack configuration added to `settings.py`
- API keys configured in `.env`

⏳ **Remaining (Inside Docker):**
- Run database migrations
- Create database tables
- Verify configuration


## Prerequisites

- Docker and Docker Compose installed
- `.env` file configured with Paystack API keys
- All code changes committed or staged

## Quick Start (Automated)

### Option 1: Run Docker with Automatic Migrations

The `docker-compose-dev.yml` file is configured to automatically run migrations on startup.

```bash
# Start Docker
docker-compose -f docker-compose-dev.yml up

# This will:
# 1. Build the application
# 2. Wait for database
# 3. Run makemigrations
# 4. Run migrate (including payment_paystack)
# 5. Start the development server
```

The Django server will be available at: **http://localhost:8000**

### Option 2: Manual Setup Inside Docker

If the automatic migrations didn't include Paystack:

```bash
# Start Docker containers
docker-compose -f docker-compose-dev.yml up -d

# Run the Paystack setup script
docker-compose -f docker-compose-dev.yml exec app bash run-paystack-setup.sh

# This will:
# 1. Check Django configuration
# 2. Run Paystack migrations
# 3. Verify models
# 4. Test configuration
```

## Detailed Steps

### Step 1: Start Docker

```bash
cd /home/ubuntu/compile/aug-25-inethiorgza/backend-internal

# Development environment
docker-compose -f docker-compose-dev.yml up

# Or run in background
docker-compose -f docker-compose-dev.yml up -d
```

Wait for the application to start. You should see:
```
inethi-backend-dev | INFO: Uvicorn running on http://0.0.0.0:8000
```

### Step 2: Run Migrations (if not automatic)

If migrations didn't run automatically:

```bash
# Access the running container
docker-compose -f docker-compose-dev.yml exec app bash

# Inside container, run:
python manage.py migrate payment_paystack
```

Expected output:
```
Running migrations:
  Applying payment_paystack.0001_initial... OK
```

### Step 3: Verify Setup

```bash
# Still inside container, run Django check
python manage.py check

# Should output:
# System check identified no issues (0 silenced).
```

### Step 4: Test API Endpoint

```bash
# From your host machine
curl http://localhost:8000/api/v1/paystack/status/
```

Expected response:
```json
{
    "status": "configured",
    "test_mode": true,
    "public_key": "pk_live_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"
}
```

### Step 5: Verify Admin Interface

1. Go to http://localhost:8000/admin/
2. Login with your admin credentials
3. You should see "Payment Paystack" section
4. Inside: "Paystack Transactions" and "Payment Methods"

## API Endpoints

All Paystack endpoints are now available:

| Method | Endpoint | Purpose |
|--------|----------|---------|
| GET | `/api/v1/paystack/status/` | Check configuration |
| POST | `/api/v1/paystack/checkout/` | Initiate payment |
| GET | `/api/v1/paystack/verify/<reference>/` | Verify transaction |
| GET | `/api/v1/paystack/details/<id>/` | Get transaction details |
| POST | `/api/v1/paystack/charge-saved/` | Charge saved card |
| POST | `/api/v1/paystack/deactivate-card/` | Deactivate card |
| POST | `/api/v1/paystack/refund/` | Refund payment |
| POST | `/api/v1/paystack/webhook/` | Webhook receiver |
| GET | `/api/v1/paystack/transactions/` | List transactions |
| GET | `/api/v1/paystack/methods/` | List payment methods |

## Configuration Files

### .env
Location: `backend-internal/.env`

Verify these keys are present:
```
PAYSTACK_SECRET_KEY=sk_live_...
PAYSTACK_PUBLIC_KEY=pk_live_...
PAYSTACK_TEST_SECRET_KEY=sk_test_...
PAYSTACK_TEST_PUBLIC_KEY=pk_test_...
```

### settings.py
Location: `inethi/inethi/settings.py`

Verified additions:
- Line 68: `'payment_paystack'` in INSTALLED_APPS
- Lines 327-334: Paystack configuration block

### urls.py
Location: `inethi/inethi/urls.py`

Verified addition:
- Line 44: `path('api/v1/', include('payment_paystack.urls', namespace='paystack'))`

## Database Schema

### PaystackTransaction Table
Stores all Paystack payment transactions:
- `id` - Primary key
- `reference` - Paystack transaction reference
- `authorization_url` - Payment authorization URL
- `access_code` - Paystack access code
- `amount` - Transaction amount
- `currency` - Currency code
- `status` - Transaction status
- `customer_email` - Customer email
- `authorization_code` - For recurring charges
- `plan_code` - For subscription plans
- `created_at` - Transaction created timestamp
- `updated_at` - Last update timestamp

### PaymentMethod Table
Stores saved payment methods for recurring charges:
- `id` - Primary key
- `transaction` - Foreign key to PaystackTransaction
- `authorization_code` - Authorization code for charging
- `card_type` - Card type (visa, mastercard, etc.)
- `last4` - Last 4 digits of card
- `exp_month` - Card expiration month
- `exp_year` - Card expiration year
- `bank` - Bank name
- `is_active` - Whether method is active
- `created_at` - Created timestamp
- `updated_at` - Last update timestamp

## Troubleshooting

### Issue: Docker containers won't start
```bash
# Check logs
docker-compose -f docker-compose-dev.yml logs app

# Rebuild containers
docker-compose -f docker-compose-dev.yml down
docker-compose -f docker-compose-dev.yml up --build
```

### Issue: Migrations not running automatically
```bash
# Manually run migrations inside container
docker-compose -f docker-compose-dev.yml exec app python manage.py migrate payment_paystack

# Verify
docker-compose -f docker-compose-dev.yml exec app python manage.py showmigrations payment_paystack
```

### Issue: API returns 404
```bash
# Verify URL configuration
docker-compose -f docker-compose-dev.yml exec app python manage.py show_urls | grep paystack

# Check if app is in INSTALLED_APPS
docker-compose -f docker-compose-dev.yml exec app python manage.py shell -c "from django.conf import settings; print('payment_paystack' in settings.INSTALLED_APPS)"
```

### Issue: "Not configured" error from status endpoint
```bash
# Check if API keys are loaded
docker-compose -f docker-compose-dev.yml exec app python manage.py shell -c "from django.conf import settings; print('Public key:', settings.PAYSTACK_PUBLIC_KEY)"
```

## Testing in Docker

### Test 1: Status Endpoint
```bash
curl http://localhost:8000/api/v1/paystack/status/
```

### Test 2: List Transactions
```bash
curl http://localhost:8000/api/v1/paystack/transactions/
```

### Test 3: Django Shell
```bash
docker-compose -f docker-compose-dev.yml exec app python manage.py shell

# Inside shell:
from payment_paystack.models import PaystackTransaction
PaystackTransaction.objects.all().count()  # Should return 0
```

## Production Deployment

For production (`docker-compose-prod.yml`):

1. Update `.env` with production keys
2. Ensure `PAYSTACK_SECRET_KEY` uses live keys (`sk_live_`)
3. Configure webhook URL in Paystack dashboard
4. Run migrations same way as development
5. Configure HTTPS for webhook receiver

```bash
# Production startup
docker-compose -f docker-compose-prod.yml up
```

## Support & Documentation

- Paystack module: `inethi/payment_paystack/README.md`
- Installation guide: `inethi/payment_paystack/INSTALLATION.md`
- API examples: `inethi/payment_paystack/USAGE_EXAMPLES.md`

## Summary

The Paystack integration is complete and ready to use in Docker:

✅ Module created with 10 API endpoints
✅ Configuration added to Django settings
✅ Environment variables set
✅ URL routes configured
✅ Database migrations ready

Simply start Docker and the migrations will run automatically!

