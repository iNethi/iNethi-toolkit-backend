"""
Paystack Payment Integration Configuration Example

This file shows how to configure Paystack in your Django settings.
"""

import os

# ============================================================================
# Paystack Configuration
# ============================================================================

# Get credentials from environment variables (recommended for production)
PAYSTACK_SECRET_KEY = os.getenv('PAYSTACK_SECRET_KEY', '')
PAYSTACK_PUBLIC_KEY = os.getenv('PAYSTACK_PUBLIC_KEY', '')
PAYSTACK_TEST_MODE = os.getenv('PAYSTACK_TEST_MODE', 'True').lower() == 'true'

# Alternative: hardcode for development (NOT recommended for production)
# PAYSTACK_SECRET_KEY = 'sk_test_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx'
# PAYSTACK_PUBLIC_KEY = 'pk_test_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx'
# PAYSTACK_TEST_MODE = True

# For production, use live keys:
# PAYSTACK_SECRET_KEY = 'sk_live_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx'
# PAYSTACK_PUBLIC_KEY = 'pk_live_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx'
# PAYSTACK_TEST_MODE = False

# ============================================================================
# Logging Configuration (optional but recommended)
# ============================================================================

LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'verbose': {
            'format': '{levelname} {asctime} {module} {process:d} {thread:d} {message}',
            'style': '{',
        },
    },
    'handlers': {
        'file': {
            'level': 'INFO',
            'class': 'logging.handlers.RotatingFileHandler',
            'filename': 'payment_paystack.log',
            'maxBytes': 1024 * 1024 * 15,  # 15MB
            'backupCount': 10,
            'formatter': 'verbose',
        },
    },
    'loggers': {
        'payment_paystack': {
            'handlers': ['file'],
            'level': 'INFO',
            'propagate': False,
        },
    },
}

# ============================================================================
# Database Models (auto-created)
# ============================================================================
# The payment_paystack app will create these tables:
# - payment_paystack_paystacktransaction
# - payment_paystack_paymentmethod

# ============================================================================
# REST Framework Configuration (if using DRF)
# ============================================================================
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'rest_framework.authentication.TokenAuthentication',
        'rest_framework.authentication.SessionAuthentication',
    ],
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.IsAuthenticated',
    ],
}

# ============================================================================
# Webhook Configuration
# ============================================================================
# Paystack webhook URL should be:
# https://your-domain.com/api/v1/paystack/webhook/
#
# In Paystack Dashboard:
# 1. Go to Settings → API Keys & Webhooks
# 2. Click "Add Webhook"
# 3. URL: https://your-domain.com/api/v1/paystack/webhook/
# 4. Select events:
#    - charge.success
#    - charge.failed
#    - customeridentification.success
# 5. Make sure your server is HTTPS and publicly accessible

# ============================================================================
# RadiusDesk Integration (optional)
# ============================================================================
# If you use RadiusDeskAPI, the payment_paystack app will automatically:
# 1. Set 15 minutes of temporary access when checkout is created
# 2. Create payment methods from successful charges with saved cards
#
# Make sure RadiusDeskClientManager is configured in utils.radiusdesk_client
