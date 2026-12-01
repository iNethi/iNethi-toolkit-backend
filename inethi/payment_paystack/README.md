# Paystack Payment Integration

This Django app provides complete integration with Paystack payment gateway for the iNethi system.

## Features

- **Transaction Management**: Create, verify, and track Paystack transactions
- **Saved Cards**: Support for charging previously saved cards (recurring payments)
- **Webhooks**: Secure webhook handling for payment confirmations
- **Admin Interface**: Full Django admin integration for managing transactions and payment methods
- **API Endpoints**: RESTful API for checkout, verification, refunds, and more
- **Recurring Payments**: Support for subscription billing
- **Refund Management**: Handle full and partial refunds

## Installation

### 1. Add the app to INSTALLED_APPS

In your Django settings file (typically `inethi/settings.py`):

```python
INSTALLED_APPS = [
    # ... other apps
    'payment_paystack',
]
```

### 2. Configure Paystack credentials

Add these settings to your Django settings file:

```python
# Paystack Configuration
PAYSTACK_SECRET_KEY = 'sk_live_your_secret_key_here'  # or sk_test_ for testing
PAYSTACK_PUBLIC_KEY = 'pk_live_your_public_key_here'  # or pk_test_ for testing
PAYSTACK_TEST_MODE = False  # Set to True for test transactions
```

### Environment Variables

You can also configure Paystack using environment variables:

```bash
export PAYSTACK_SECRET_KEY=sk_live_your_secret_key
export PAYSTACK_PUBLIC_KEY=pk_live_your_public_key
export PAYSTACK_TEST_MODE=False
```

### 3. Run migrations

```bash
python manage.py migrate payment_paystack
```

### 4. Include URLs

Add to your main `urls.py`:

```python
from django.urls import path, include

urlpatterns = [
    # ... other paths
    path('api/v1/paystack/', include('payment_paystack.urls')),
]
```

### 5. Configure Webhook

Set up your Paystack webhook URL in the Paystack Dashboard:

- Go to Settings → API Keys & Webhooks
- Add webhook URL: `https://your-domain.com/api/v1/paystack/webhook/`
- Select events: `charge.success`, `charge.failed`

## API Endpoints

### Status

**GET** `/api/v1/paystack/status/`

Check if Paystack is configured and get public key.

```json
{
    "status": "configured",
    "test_mode": false,
    "public_key": "pk_live_xxx"
}
```

### Create Checkout

**POST** `/api/v1/paystack/checkout/`

Create a Paystack checkout session.

**Request:**
```json
{
    "amount_cents": 15000,
    "email": "user@example.com",
    "currency": "ZAR",
    "metadata": {
        "bundle_id": 123,
        "permanent_user_id": 456,
        "title": "Monthly Data Bundle"
    }
}
```

**Response:**
```json
{
    "status": "success",
    "reference": "beu-a1b2c3d4e5f6",
    "authorization_url": "https://checkout.paystack.com/...",
    "access_code": "access_xxx"
}
```

### Verify Transaction

**GET** `/api/v1/paystack/verify/<reference>/`

Verify the status of a transaction.

**Response:**
```json
{
    "status": "success",
    "amount": 15000,
    "currency": "ZAR",
    "reference": "beu-a1b2c3d4e5f6",
    "paid": true
}
```

### Payment Details

**GET** `/api/v1/paystack/details/<permanent_user_id>/`

Returns an HTML page that redirects to the Inethi app via deep link.

### Charge Saved Card

**POST** `/api/v1/paystack/charge-saved/`

Charge a previously saved card (recurring billing).

**Request:**
```json
{
    "authorization_code": "AUTH_xxx",
    "email": "user@example.com",
    "amount_cents": 15000,
    "metadata": {
        "subscription_id": 123
    }
}
```

**Response:**
```json
{
    "status": "success",
    "reference": "beu-recurring-a1b2c3d4e5f6",
    "message": "Transaction successful"
}
```

### Refund Transaction

**POST** `/api/v1/paystack/refund/`

Refund a successful transaction.

**Request:**
```json
{
    "reference": "beu-a1b2c3d4e5f6",
    "amount_cents": 15000  // Optional, for partial refunds
}
```

**Response:**
```json
{
    "status": "success",
    "reference": "beu-a1b2c3d4e5f6",
    "refund_reference": "REF_xxx"
}
```

### Deactivate Card

**POST** `/api/v1/paystack/deactivate-card/`

Deactivate a saved card authorization.

**Request:**
```json
{
    "authorization_code": "AUTH_xxx"
}
```

**Response:**
```json
{
    "status": "success",
    "message": "Card deactivated"
}
```

### Webhook

**POST** `/api/v1/paystack/webhook/` (or `/api/v1/paystack/webhook`)

Paystack sends payment notifications to this endpoint. No request body needed from your side.

## Database Models

### PaystackTransaction

Stores all Paystack transactions with detailed information:

- `reference`: Unique Paystack reference
- `authorization_url`: Checkout URL
- `amount_cents`: Transaction amount
- `currency`: Currency code (default: ZAR)
- `email`: Customer email
- `status`: Transaction status (pending, success, failed, etc.)
- `authorization_code`: Card authorization (for recurring charges)
- `card_brand`: Card type (Visa, Mastercard, etc.)
- `last_four`: Last 4 digits of card
- `metadata`: Additional JSON data
- `created_at`, `updated_at`, `verified_at`: Timestamps

### PaymentMethod

Stores saved card information for recurring payments:

- `authorization_code`: Paystack authorization code
- `customer_code`: Paystack customer code
- `email`: Customer email
- `card_brand`: Card brand
- `card_last_four`: Last 4 digits
- `exp_month`, `exp_year`: Card expiration
- `bank`: Bank name (if applicable)
- `status`: active, inactive, deactivated
- `created_at`, `updated_at`, `deactivated_at`

## Admin Interface

Access the Django admin at `/admin/`:

- View and filter all Paystack transactions
- Search by reference, email, or ID
- View detailed transaction information
- Manage saved payment methods
- Deactivate payment methods in bulk

## Testing

Run tests with:

```bash
python manage.py test payment_paystack
```

## Error Handling

The API returns appropriate HTTP status codes:

- `200`: Success
- `201`: Created (checkout creation)
- `400`: Bad request (validation error)
- `401`: Unauthorized (webhook signature invalid)
- `404`: Not found
- `500`: Server error
- `503`: Service unavailable (Paystack not configured)

## Security

- All Paystack secrets are stored only on the server, never in the database or client apps
- Webhook signatures are verified using HMAC-SHA512
- Authorization codes are masked in logs
- Timing-safe comparison for signature verification
- CSRF protection disabled only for webhooks (necessary)

## Integration with RadiusDesk

When creating a checkout, if `permanent_user_id` is provided in metadata:

1. The system sets 15 minutes of temporary access via RadiusDeskAPI
2. User can browse/test before completing payment
3. Payment completion triggers permanent access provisioning

## Troubleshooting

### "PAYSTACK_SECRET_KEY not configured"

Add the key to Django settings or environment variables.

### Webhook not working

1. Verify webhook URL in Paystack dashboard
2. Check that the URL is publicly accessible
3. Verify PAYSTACK_SECRET_KEY is correct
4. Check server logs for signature validation errors

### Transaction verification fails

The transaction may still be pending. Wait a moment and retry, or rely on webhook notifications.

## License

Part of the iNethi suite
