# Paystack Payment Integration - Installation & Setup Guide

Complete guide to integrate Paystack payment functionality into the aug-25-inethiorgza project.

## Quick Start

### Step 1: Add to INSTALLED_APPS

Edit your Django settings file (usually `inethi/settings.py`):

```python
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    
    # Your other apps...
    'rest_framework',
    'radiusdesk',
    'wallet',
    'payment_yoco',
    
    # Add this line:
    'payment_paystack',  # ← NEW
]
```

### Step 2: Configure Paystack Credentials

**Option A: Environment Variables (Recommended for Production)**

```bash
export PAYSTACK_SECRET_KEY='sk_test_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx'
export PAYSTACK_PUBLIC_KEY='pk_test_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx'
export PAYSTACK_TEST_MODE='True'
```

**Option B: Django Settings (Development)**

Add to your Django settings file:

```python
# settings.py

# Paystack Configuration
PAYSTACK_SECRET_KEY = os.getenv(
    'PAYSTACK_SECRET_KEY',
    'sk_test_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx'
)
PAYSTACK_PUBLIC_KEY = os.getenv(
    'PAYSTACK_PUBLIC_KEY',
    'pk_test_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx'
)
PAYSTACK_TEST_MODE = os.getenv('PAYSTACK_TEST_MODE', 'True').lower() == 'true'
```

For production, use live keys from Paystack dashboard:
- Secret: `sk_live_...`
- Public: `pk_live_...`

### Step 3: Update URL Configuration

Edit your main `urls.py`:

```python
from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/v1/yoco/', include('payment_yoco.urls')),
    
    # Add this line:
    path('api/v1/paystack/', include('payment_paystack.urls')),  # ← NEW
    
    # Your other URLs...
]
```

### Step 4: Run Migrations

```bash
# Navigate to backend directory
cd /home/ubuntu/compile/aug-25-inethiorgza/backend-internal/inethi

# Create migrations
python manage.py makemigrations payment_paystack

# Apply migrations
python manage.py migrate payment_paystack
```

Output should show:
```
Running migrations:
  Applying payment_paystack.0001_initial... OK
```

### Step 5: Verify Installation

Check if the app is properly installed:

```bash
python manage.py shell
>>> from payment_paystack.models import PaystackTransaction, PaymentMethod
>>> PaystackTransaction.objects.count()
0
>>> print("Paystack app installed successfully!")
```

Or check the admin:

```bash
# Start development server
python manage.py runserver

# Visit http://localhost:8000/admin/
# You should see "Payment Paystack" section with:
#   - Paystack Transactions
#   - Payment Methods
```

### Step 6: Configure Webhook (Production)

1. Get your Paystack API keys from [dashboard.paystack.com](https://dashboard.paystack.com)
2. Go to Settings → API Keys & Webhooks
3. Click "Add Webhook"
4. Enter URL: `https://your-domain.com/api/v1/paystack/webhook/`
5. Select events:
   - `charge.success`
   - `charge.failed`
6. Click "Add Webhook"

**Important**: Your server must be:
- Publicly accessible (HTTPS)
- Not behind a firewall that blocks webhooks
- Responding to HTTPS requests

## File Structure

```
payment_paystack/
├── __init__.py                 # App initialization
├── apps.py                     # App configuration
├── models.py                   # Database models
├── views.py                    # API endpoints
├── urls.py                     # URL routing
├── admin.py                    # Admin interface
├── serializers.py              # DRF serializers
├── utils.py                    # Utility functions
├── tests.py                    # Unit tests
├── settings_example.py         # Configuration example
├── README.md                   # Full documentation
├── USAGE_EXAMPLES.md          # Code examples
├── INSTALLATION.md            # This file
└── migrations/
    ├── __init__.py
    └── 0001_initial.py        # Database schema
```

## What Was Added

### Models (Database)

Two new Django models are created:

1. **PaystackTransaction** - Stores all payment transactions
   - Transaction reference, amount, status
   - Customer email and metadata
   - Card authorization info for recurring payments
   - Gateway responses and verification timestamps

2. **PaymentMethod** - Stores saved payment methods
   - Paystack authorization codes
   - Card details (brand, last 4 digits, expiry)
   - Status tracking (active/inactive/deactivated)

### API Endpoints

New REST endpoints for payment operations:

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/paystack/status/` | GET | Check if Paystack is configured |
| `/paystack/checkout/` | POST | Create a checkout session |
| `/paystack/verify/<ref>/` | GET | Verify transaction status |
| `/paystack/details/<pk>/` | GET | Redirect page after payment |
| `/paystack/charge-saved/` | POST | Charge saved card |
| `/paystack/refund/` | POST | Refund a transaction |
| `/paystack/deactivate-card/` | POST | Deactivate saved card |
| `/paystack/webhook/` | POST | Webhook for notifications |

### Admin Interface

- View and manage all Paystack transactions
- Search by reference, email, or amount
- Filter by status and date
- Manage saved payment methods
- Bulk actions for deactivation

### Utilities

Helper functions in `utils.py` for:
- Getting transactions by reference
- Creating payment methods from transactions
- Querying transaction statistics
- Marking transactions as refunded

## Testing

Run the test suite:

```bash
python manage.py test payment_paystack
```

Expected output:
```
test_checkout_validation (payment_paystack.tests.PaystackCheckoutViewTest) ... ok
test_payment_method_creation (payment_paystack.tests.PaymentMethodModelTest) ... ok
test_payment_method_deactivation (payment_paystack.tests.PaymentMethodModelTest) ... ok
test_payment_method_string_representation (payment_paystack.tests.PaymentMethodModelTest) ... ok
test_status_endpoint (payment_paystack.tests.PaystackStatusViewTest) ... ok
test_transaction_creation (payment_paystack.tests.PaystackTransactionModelTest) ... ok
test_transaction_status_transitions (payment_paystack.tests.PaystackTransactionModelTest) ... ok
test_transaction_string_representation (payment_paystack.tests.PaystackTransactionModelTest) ... ok

----------------------------------------------------------------------
Ran 8 tests in 0.00s

OK
```

## Integration with Existing Code

### With payment_yoco

Both payment modules coexist peacefully:

```python
# In your settings
INSTALLED_APPS = [
    'payment_yoco',    # Existing
    'payment_paystack', # New
]

# In your URLs
urlpatterns = [
    path('api/v1/yoco/', include('payment_yoco.urls')),
    path('api/v1/paystack/', include('payment_paystack.urls')),
]
```

### With RadiusDeskAPI

The payment module automatically integrates with RadiusDeskAPI when available:

```python
# When creating a checkout with permanent_user_id in metadata:
{
    "amount_cents": 15000,
    "email": "user@example.com",
    "metadata": {
        "permanent_user_id": 456  # ← Triggers temp access
    }
}

# This automatically:
# 1. Sets 15 minutes temporary access via RadiusDeskAPI
# 2. Allows user to test before payment
# 3. Can be extended to permanent after payment confirmation
```

## Environment Setup for Different Environments

### Development

```bash
# .env
PAYSTACK_SECRET_KEY=sk_test_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
PAYSTACK_PUBLIC_KEY=pk_test_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
PAYSTACK_TEST_MODE=True
DEBUG=True
```

### Staging

```bash
# .env.staging
PAYSTACK_SECRET_KEY=sk_live_xxxxx  # Your actual live key
PAYSTACK_PUBLIC_KEY=pk_live_xxxxx
PAYSTACK_TEST_MODE=False
DEBUG=False
```

### Production

```bash
# Use environment variables only, never commit credentials
# Set via your hosting platform's environment variable interface
export PAYSTACK_SECRET_KEY='sk_live_xxxxx'
export PAYSTACK_PUBLIC_KEY='pk_live_xxxxx'
export PAYSTACK_TEST_MODE='False'
```

## Docker Setup (Optional)

If using Docker, add to your Dockerfile:

```dockerfile
# Install payment_paystack dependencies
RUN pip install requests djangorestframework

# Migrations are run in docker-compose or deployment script
RUN python manage.py migrate payment_paystack
```

In `docker-compose.yml`:

```yaml
services:
  web:
    environment:
      - PAYSTACK_SECRET_KEY=${PAYSTACK_SECRET_KEY}
      - PAYSTACK_PUBLIC_KEY=${PAYSTACK_PUBLIC_KEY}
      - PAYSTACK_TEST_MODE=${PAYSTACK_TEST_MODE}
```

## Troubleshooting

### Module Not Found Error

```
ModuleNotFoundError: No module named 'payment_paystack'
```

**Solution**: 
1. Ensure `payment_paystack` is in `INSTALLED_APPS`
2. Check the app is in the correct directory
3. Run `python manage.py collectstatic`

### Migration Issues

```
No changes detected in app 'payment_paystack'
```

**Solution**:
```bash
# Delete cached migrations
python manage.py migrate payment_paystack zero

# Recreate
python manage.py makemigrations payment_paystack
python manage.py migrate payment_paystack
```

### Admin Not Showing Models

**Solution**:
1. Ensure `admin.py` is importing and registering models
2. Restart Django development server
3. Clear browser cache

### Paystack API Errors

Check:
1. `PAYSTACK_SECRET_KEY` is correct
2. API key is active in Paystack dashboard
3. Using correct test/live keys for environment
4. Server can reach `api.paystack.co`

## Next Steps

1. **Test the API**: See `USAGE_EXAMPLES.md` for code examples
2. **Configure Frontend**: Implement checkout UI in your React/Expo app
3. **Set Up Webhooks**: Configure webhook URL in Paystack dashboard
4. **Monitor Transactions**: Use Django admin to track payments
5. **Implement Business Logic**: Add your fulfillment logic to webhook handler

## Support

For issues or questions:
- Check `README.md` for full API documentation
- See `USAGE_EXAMPLES.md` for implementation examples
- Review `payment_paystack/views.py` for endpoint details
- Check logs at `payment_paystack.log`

## References

- Paystack Documentation: https://paystack.com/docs
- Paystack API Reference: https://paystack.com/docs/api/
- Django Documentation: https://docs.djangoproject.com/
- Django REST Framework: https://www.django-rest-framework.org/
