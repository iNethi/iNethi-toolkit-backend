# Paystack Integration Usage Examples

This document provides practical examples of how to use the Paystack payment integration in your Django application.

## Frontend Integration (React/Expo)

### Basic Checkout Flow

```javascript
import React, { useState } from 'react';
import axios from 'axios';

function PaymentCheckout() {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const handleCreateCheckout = async () => {
    setLoading(true);
    setError(null);

    try {
      // Step 1: Create checkout on backend
      const response = await axios.post('/api/v1/paystack/checkout/', {
        amount_cents: 15000, // ZAR 150.00
        email: 'user@example.com',
        currency: 'ZAR',
        metadata: {
          bundle_id: 123,
          permanent_user_id: 456,
          title: 'Monthly Data Bundle'
        }
      });

      // Step 2: Redirect to Paystack checkout
      window.location.href = response.data.authorization_url;
    } catch (err) {
      setError(err.response?.data?.error || 'Checkout failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div>
      <h2>Complete Payment</h2>
      {error && <p style={{ color: 'red' }}>{error}</p>}
      <button onClick={handleCreateCheckout} disabled={loading}>
        {loading ? 'Processing...' : 'Pay with Paystack'}
      </button>
    </div>
  );
}
```

### Verify Transaction After Callback

```javascript
// After user returns from Paystack
import { useEffect } from 'react';
import { useSearchParams } from 'react-router-dom';

function PaymentCallback() {
  const [searchParams] = useSearchParams();
  const reference = searchParams.get('reference');

  useEffect(() => {
    const verifyPayment = async () => {
      try {
        const response = await axios.get(
          `/api/v1/paystack/verify/${reference}/`
        );

        if (response.data.paid) {
          // Payment successful!
          alert('Payment successful');
          // Redirect to success page or app
        } else if (response.data.status === 'pending') {
          // Wait for webhook confirmation
          alert('Payment pending, checking status...');
        } else {
          // Payment failed
          alert('Payment failed');
        }
      } catch (err) {
        alert('Verification failed: ' + err.message);
      }
    };

    if (reference) {
      verifyPayment();
    }
  }, [reference]);

  return <div>Processing payment...</div>;
}
```

## Backend Integration (Django/Python)

### Manual Checkout Creation

```python
from payment_paystack.views import PaystackClient
from django.conf import settings

def create_payment_programmatically():
    """Example of creating a payment programmatically"""
    
    client = PaystackClient(settings.PAYSTACK_SECRET_KEY)
    
    result = client.initialize_transaction(
        email='user@example.com',
        amount=15000,
        reference='order-12345',
        callback_url='https://example.com/callback',
        metadata={
            'order_id': '12345',
            'user_id': '456'
        }
    )
    
    print(f"Checkout URL: {result['authorization_url']}")
    return result['authorization_url']
```

### Query Transactions

```python
from payment_paystack.models import PaystackTransaction
from payment_paystack.utils import get_transaction_statistics

# Get a specific transaction
transaction = PaystackTransaction.objects.get(reference='beu-xxx')
print(f"Status: {transaction.status}")
print(f"Amount: {transaction.amount_cents} cents")
print(f"Paid: {transaction.is_paid}")

# Get all transactions for a user
user_transactions = PaystackTransaction.objects.filter(
    email='user@example.com'
).order_by('-created_at')

# Get statistics
stats = get_transaction_statistics('user@example.com')
print(f"Total transactions: {stats['total_transactions']}")
print(f"Total amount paid: ZAR {stats['total_amount_cents'] / 100}")
```

### Handle Recurring Payments

```python
from payment_paystack.views import PaystackClient
from payment_paystack.models import PaymentMethod

def charge_recurring_payment(authorization_code, email, amount_cents):
    """Charge a saved card"""
    
    client = PaystackClient(settings.PAYSTACK_SECRET_KEY)
    
    result = client.charge_authorization(
        email=email,
        amount=amount_cents,
        authorization_code=authorization_code,
        reference=f'renewal-{datetime.now().isoformat()}',
        metadata={
            'type': 'renewal',
            'renewal_date': str(datetime.now().date())
        }
    )
    
    if result.get('status') == 'success':
        print(f"Charged {email} successfully")
        return True
    else:
        print(f"Charge failed: {result.get('gateway_response')}")
        return False

# Example: Charge all active subscriptions
def charge_subscriptions():
    from datetime import datetime, timedelta
    
    # Get payment methods for active subscriptions
    active_methods = PaymentMethod.objects.filter(status='active')
    
    for method in active_methods:
        try:
            charge_recurring_payment(
                authorization_code=method.authorization_code,
                email=method.email,
                amount_cents=15000  # Your subscription amount
            )
        except Exception as e:
            print(f"Error charging {method.email}: {e}")
```

### Process Refunds

```python
from payment_paystack.models import PaystackTransaction

def refund_transaction(reference):
    """Refund a transaction"""
    
    import requests
    import json
    
    transaction = PaystackTransaction.objects.get(reference=reference)
    
    if transaction.status != 'success':
        raise ValueError("Only successful transactions can be refunded")
    
    # Extract transaction ID from gateway response
    gateway_data = json.loads(transaction.gateway_response or '{}')
    transaction_id = gateway_data.get('id')
    
    # Call Paystack API
    url = 'https://api.paystack.co/refund'
    headers = {
        'Authorization': f'Bearer {settings.PAYSTACK_SECRET_KEY}',
        'Content-Type': 'application/json'
    }
    payload = {
        'transaction': transaction_id,
        'amount': transaction.amount_cents  # Full refund
    }
    
    response = requests.post(url, json=payload, headers=headers)
    
    if response.status_code == 200:
        transaction.status = 'reversed'
        transaction.save()
        return True
    else:
        raise Exception(f"Refund failed: {response.text}")
```

### Webhook Handling

```python
from payment_paystack.models import PaystackTransaction, PaymentMethod
from django.views.decorators.csrf import csrf_exempt
from django.http import HttpResponse
import json
import logging

logger = logging.getLogger(__name__)

@csrf_exempt
def custom_webhook_handler(request):
    """Custom webhook handler for payment events"""
    
    import hmac
    import hashlib
    from django.conf import settings
    
    # Verify signature
    signature = request.META.get('HTTP_X_PAYSTACK_SIGNATURE', '')
    expected = hmac.new(
        settings.PAYSTACK_SECRET_KEY.encode(),
        request.body,
        hashlib.sha512
    ).hexdigest()
    
    if not hmac.compare_digest(signature, expected):
        return HttpResponse(status=401)
    
    data = json.loads(request.body)
    event = data.get('event')
    
    if event == 'charge.success':
        transaction_data = data.get('data', {})
        reference = transaction_data.get('reference')
        
        # Process successful payment
        try:
            transaction = PaystackTransaction.objects.get(reference=reference)
            
            # Update transaction
            transaction.status = 'success'
            transaction.save()
            
            # Process fulfillment (e.g., activate bundle, send email)
            metadata = transaction.metadata
            bundle_id = metadata.get('bundle_id')
            user_id = metadata.get('permanent_user_id')
            
            # Your fulfillment logic here
            logger.info(f"Payment completed: {reference} for bundle {bundle_id}")
            
            # Send confirmation email
            send_payment_confirmation_email(
                email=transaction.email,
                amount=transaction.amount_cents,
                reference=reference
            )
            
        except PaystackTransaction.DoesNotExist:
            logger.warning(f"Transaction not found: {reference}")
    
    elif event == 'charge.failed':
        transaction_data = data.get('data', {})
        reference = transaction_data.get('reference')
        
        try:
            transaction = PaystackTransaction.objects.get(reference=reference)
            transaction.status = 'failed'
            transaction.gateway_response = json.dumps(transaction_data)
            transaction.save()
            
            logger.warning(f"Payment failed: {reference}")
            
            # Send failure notification
            send_payment_failure_email(
                email=transaction.email,
                reference=reference
            )
        except PaystackTransaction.DoesNotExist:
            pass
    
    return HttpResponse(status=200)
```

## Admin Interface Usage

### View Transactions

1. Go to Django Admin
2. Navigate to "Payment Paystack" → "Paystack Transactions"
3. View transaction details, filter by status, search by email or reference

### Manage Payment Methods

1. Navigate to "Payment Paystack" → "Payment Methods"
2. View saved cards for each user
3. Bulk deactivate payment methods if needed
4. Filter by status, brand, or email

## Error Handling

```python
from rest_framework.response import Response
from rest_framework import status as http_status

def handle_payment_error(error):
    """Standard error handler"""
    
    error_code = getattr(error, 'code', 'unknown_error')
    
    if error_code == '503':
        return Response(
            {'error': 'Payment service unavailable'},
            status=http_status.HTTP_503_SERVICE_UNAVAILABLE
        )
    elif error_code == '400':
        return Response(
            {'error': 'Invalid request'},
            status=http_status.HTTP_400_BAD_REQUEST
        )
    else:
        return Response(
            {'error': 'Payment processing failed'},
            status=http_status.HTTP_500_INTERNAL_SERVER_ERROR
        )
```

## Testing

### Unit Tests

```python
from django.test import TestCase
from payment_paystack.models import PaystackTransaction

class PaymentTestCase(TestCase):
    def test_create_transaction(self):
        transaction = PaystackTransaction.objects.create(
            reference='test-123',
            authorization_url='https://checkout.paystack.com/test',
            amount_cents=15000,
            currency='ZAR',
            email='test@example.com',
            status='pending'
        )
        
        self.assertTrue(transaction.is_pending)
        self.assertEqual(transaction.amount_cents, 15000)
```

### API Tests

```python
from django.test import Client
import json

def test_checkout_api():
    client = Client()
    
    response = client.post(
        '/api/v1/paystack/checkout/',
        data=json.dumps({
            'amount_cents': 15000,
            'email': 'test@example.com',
            'currency': 'ZAR'
        }),
        content_type='application/json'
    )
    
    assert response.status_code in [201, 503]  # 503 if not configured
    data = json.loads(response.content)
    assert 'reference' in data or 'error' in data
```

## Performance Tips

1. **Use Indexes**: The app creates indexes on frequently queried fields
2. **Cache Public Key**: Store PAYSTACK_PUBLIC_KEY in cache if accessed frequently
3. **Batch Refunds**: Process refunds in batches during off-peak hours
4. **Webhook Timeouts**: Set reasonable timeouts (10-15 seconds)
5. **Log Rotation**: Configure log rotation for payment logs

## Security Checklist

- [ ] PAYSTACK_SECRET_KEY only in environment/settings
- [ ] PAYSTACK_PUBLIC_KEY never logged
- [ ] HTTPS enabled on webhook URL
- [ ] Webhook signatures verified in all handlers
- [ ] Authorization codes masked in logs
- [ ] Rate limiting on payment endpoints
- [ ] PCI compliance: never store full card numbers
- [ ] Regular security audits of payment flows
