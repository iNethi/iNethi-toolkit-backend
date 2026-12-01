import requests
import json
import logging
import hmac
import hashlib
from datetime import datetime
from typing import Dict, Any, Optional

from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework import status
from django.http import HttpResponse
from django.utils.html import escape
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.conf import settings
from django.utils import timezone
from drf_spectacular.utils import extend_schema, OpenApiParameter, OpenApiResponse

from radiusdesk.models import (
    RadiusDeskInstance,
    Voucher,
    RadiusDeskProfile,
    InternetBundle,
    BundlePurchase,
    RadiusDeskUser
)

from core.models import User
from radiusdesk.serializers import PurchaseBundleSerializer
from utils.radiusdesk_client import RadiusDeskClientManager

from .models import PaystackTransaction, PaymentMethod
from .serializers import (
    CreateCheckoutSerializer,
    VerifyTransactionSerializer,
    RecurringChargeSerializer,
    PaystackTransactionSerializer
)

logger = logging.getLogger(__name__)

# Get Paystack credentials from settings or environment
PAYSTACK_SECRET_KEY = getattr(settings, 'PAYSTACK_SECRET_KEY', None)
PAYSTACK_PUBLIC_KEY = getattr(settings, 'PAYSTACK_PUBLIC_KEY', None)
PAYSTACK_TEST_MODE = getattr(settings, 'PAYSTACK_TEST_MODE', True)

if not PAYSTACK_SECRET_KEY:
    logger.warning("PAYSTACK_SECRET_KEY not configured. Paystack integration will not work.")

PAYSTACK_API_BASE = 'https://api.paystack.co'


class PaystackClient:
    """Client for interacting with Paystack API"""
    
    def __init__(self, secret_key: str):
        self.secret_key = secret_key
        self.base_url = PAYSTACK_API_BASE
        self.headers = {
            'Authorization': f'Bearer {secret_key}',
            'Content-Type': 'application/json'
        }
    
    def _request(self, method: str, endpoint: str, data: Optional[Dict] = None) -> Dict:
        """Make HTTP request to Paystack API"""
        url = f"{self.base_url}{endpoint}"
        
        try:
            if method == 'POST':
                response = requests.post(url, json=data, headers=self.headers, timeout=10)
            else:
                response = requests.get(url, headers=self.headers, timeout=10)
            
            response.raise_for_status()
            result = response.json()
            
            if not result.get('status'):
                logger.error(f"Paystack API error: {result.get('message')}")
                raise Exception(result.get('message', 'Paystack API returned false status'))
            
            return result.get('data', {})
        
        except requests.exceptions.RequestException as e:
            logger.error(f"Paystack request error: {str(e)}")
            raise
    
    def initialize_transaction(self, email: str, amount: int, reference: str, 
                              callback_url: str, metadata: Dict) -> Dict:
        """Initialize a Paystack transaction"""
        payload = {
            'email': email,
            'amount': amount,
            'reference': reference,
            'callback_url': callback_url,
            'metadata': metadata
        }
        return self._request('POST', '/transaction/initialize', payload)
    
    def verify_transaction(self, reference: str) -> Dict:
        """Verify a transaction with Paystack"""
        return self._request('GET', f'/transaction/verify/{reference}')
    
    def charge_authorization(self, email: str, amount: int, authorization_code: str,
                            reference: str, metadata: Dict) -> Dict:
        """Charge a saved card authorization"""
        payload = {
            'email': email,
            'amount': amount,
            'authorization_code': authorization_code,
            'reference': reference,
            'metadata': metadata
        }
        return self._request('POST', '/transaction/charge_authorization', payload)
    
    def refund(self, transaction_id: int, amount: Optional[int] = None) -> Dict:
        """Refund a transaction"""
        payload = {'transaction': transaction_id}
        if amount:
            payload['amount'] = amount
        return self._request('POST', '/refund', payload)
    
    def deactivate_authorization(self, authorization_code: str) -> Dict:
        """Deactivate a card authorization"""
        payload = {'authorization_code': authorization_code}
        return self._request('POST', '/customer/authorization/deactivate', payload)


def verify_paystack_webhook(request) -> bool:
    """Verify Paystack webhook signature"""
    if not PAYSTACK_SECRET_KEY:
        return False
    
    # Get the signature from headers
    signature = request.META.get('HTTP_X_PAYSTACK_SIGNATURE', '')
    
    # Get raw body
    raw_body = request.body
    
    # Calculate expected signature
    expected_signature = hmac.new(
        PAYSTACK_SECRET_KEY.encode(),
        raw_body,
        hashlib.sha512
    ).hexdigest()
    
    # Timing-safe comparison
    return hmac.compare_digest(signature, expected_signature)


# ============================================================================
# API Views
# ============================================================================

@extend_schema(
    summary="Check Paystack Integration Status",
    description="Verify if Paystack is configured and get public key",
    responses={
        200: OpenApiResponse(
            description="Paystack configuration status",
            examples={
                "application/json": {
                    "status": "configured",
                    "test_mode": True,
                    "public_key": "pk_live_..."
                }
            }
        )
    }
)
@permission_classes([AllowAny])
@api_view(['GET'])
def paystack_status(request):
    """Check Paystack integration status"""
    configured = bool(PAYSTACK_SECRET_KEY and PAYSTACK_PUBLIC_KEY)
    return Response({
        'status': 'configured' if configured else 'not_configured',
        'test_mode': PAYSTACK_TEST_MODE,
        'public_key': PAYSTACK_PUBLIC_KEY if configured else None
    })


@extend_schema(
    summary="Create Paystack Checkout",
    description="Initialize a new payment session and get checkout URL",
    request=CreateCheckoutSerializer,
    responses={
        200: OpenApiResponse(
            description="Checkout created successfully",
            examples={
                "application/json": {
                    "status": "success",
                    "reference": "pst-abc123",
                    "authorization_url": "https://checkout.paystack.com/...",
                    "access_code": "access_code_123"
                }
            }
        ),
        400: OpenApiResponse(description="Invalid request data")
    }
)
@permission_classes([AllowAny])
@api_view(['POST'])
def create_checkout(request):
    """
    Create a Paystack checkout session
    
    POST body:
    {
        "amount_cents": 15000,
        "email": "user@example.com",
        "currency": "ZAR",
        "metadata": {
            "bundle_id": 123,
            "permanent_user_id": 456
        }
    }
    """
    if not PAYSTACK_SECRET_KEY:
        return Response(
            {"error": "Paystack not configured"},
            status=status.HTTP_503_SERVICE_UNAVAILABLE
        )
    
    serializer = CreateCheckoutSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    amount = serializer.validated_data['amount_cents']
    email = serializer.validated_data['email']
    currency = serializer.validated_data.get('currency', 'ZAR')
    metadata = serializer.validated_data.get('metadata', {})
    
    # Generate reference
    from uuid import uuid4
    reference = f"beu-{uuid4().hex[:12]}"
    
    # Build callback URL
    origin = request.build_absolute_uri('/')[:-1]
    if origin.startswith("http://"):
        origin = "https://" + origin[len("http://"):]
    
    permanent_user_id = metadata.get('permanent_user_id')
    callback_url = f"{origin}/api/v1/paystack/details/{permanent_user_id}/"
    
    try:
        client = PaystackClient(PAYSTACK_SECRET_KEY)
        
        # Prepare metadata for Paystack
        custom_fields = [
            {
                'display_name': 'Purchased',
                'variable_name': 'item',
                'value': metadata.get('title', 'BEU Service')
            },
            {
                'display_name': 'Payment ID',
                'variable_name': 'payment_id',
                'value': reference
            }
        ]
        
        paystack_metadata = {
            'custom_fields': custom_fields,
            **{k: v for k, v in metadata.items() if k not in ['title']}
        }
        
        # Initialize transaction on Paystack
        result = client.initialize_transaction(
            email=email,
            amount=amount,
            reference=reference,
            callback_url=callback_url,
            metadata=paystack_metadata
        )
        
        # Store transaction record
        transaction = PaystackTransaction.objects.create(
            reference=reference,
            authorization_url=result.get('authorization_url', ''),
            amount_cents=amount,
            currency=currency,
            email=email,
            metadata=metadata,
            status='pending'
        )
        
        logger.info(f"Created Paystack checkout: {reference} for {email}")
        
        # Set temporary access for RadiusDesk if user ID provided
        if permanent_user_id:
            try:
                radiusdesk_user = RadiusDeskUser.objects.get(id=permanent_user_id)
                instance = radiusdesk_user.radius_desk_instance
                client_mgr = RadiusDeskClientManager.get_client(instance)
                temp_access_response = client_mgr.users.set_temp_access(
                    user_id=radiusdesk_user.radiusdesk_id,
                    minutes=15
                )
                logger.info(
                    f"Set temporary access for {radiusdesk_user.username}: "
                    f"{temp_access_response}"
                )
            except RadiusDeskUser.DoesNotExist:
                logger.warning(f"RadiusDeskUser not found: {permanent_user_id}")
            except Exception as e:
                logger.error(f"Failed to set temporary access: {str(e)}")
        
        return Response({
            'status': 'success',
            'reference': reference,
            'authorization_url': result.get('authorization_url', ''),
            'access_code': result.get('access_code', '')
        }, status=status.HTTP_201_CREATED)
    
    except Exception as e:
        logger.error(f"Paystack checkout creation failed: {str(e)}")
        return Response(
            {"error": f"Failed to create checkout: {str(e)}"},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@extend_schema(
    summary="Verify Paystack Transaction",
    description="Verify payment status and get transaction details",
    parameters=[
        OpenApiParameter(
            name="reference",
            location=OpenApiParameter.PATH,
            description="Transaction reference",
            required=True,
            type=str
        )
    ],
    responses={
        200: OpenApiResponse(
            description="Transaction verified",
            examples={
                "application/json": {
                    "reference": "pst-abc123",
                    "status": "success",
                    "amount": 500000,
                    "customer_email": "user@example.com",
                    "paid_at": "2026-10-31T23:00:00Z"
                }
            }
        ),
        404: OpenApiResponse(description="Transaction not found")
    }
)
@permission_classes([AllowAny])
@api_view(['GET'])
def verify_transaction(request, reference=None):
    """Verify a Paystack transaction"""
    if not reference:
        return Response(
            {"error": "reference parameter required"},
            status=status.HTTP_400_BAD_REQUEST
        )
    
    if not PAYSTACK_SECRET_KEY:
        return Response(
            {"error": "Paystack not configured"},
            status=status.HTTP_503_SERVICE_UNAVAILABLE
        )
    
    try:
        client = PaystackClient(PAYSTACK_SECRET_KEY)
        result = client.verify_transaction(reference)
        
        # Update our local record
        try:
            transaction = PaystackTransaction.objects.get(reference=reference)
            transaction.status = result.get('status', 'pending')
            transaction.gateway_response = json.dumps(result)
            transaction.verified_at = timezone.now()
            
            # Extract card info if available
            authorization = result.get('authorization', {})
            if authorization:
                transaction.authorization_code = authorization.get('authorization_code', '')
                transaction.card_brand = authorization.get('brand', '')
                transaction.last_four = authorization.get('last4', '')
            
            customer = result.get('customer', {})
            if customer:
                transaction.customer_code = customer.get('customer_code', '')
            
            transaction.save()
        except PaystackTransaction.DoesNotExist:
            pass
        
        return Response({
            'status': result.get('status', 'pending'),
            'amount': result.get('amount'),
            'currency': result.get('currency'),
            'reference': reference,
            'paid': result.get('status') == 'success'
        })
    
    except Exception as e:
        logger.error(f"Transaction verification failed: {str(e)}")
        return Response(
            {"error": f"Verification failed: {str(e)}"},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@extend_schema(
    summary="Get Payment Details",
    description="Get full details of a payment transaction",
    parameters=[
        OpenApiParameter(
            name="pk",
            location=OpenApiParameter.PATH,
            description="Payment ID",
            required=True,
            type=int
        )
    ],
    responses={
        200: OpenApiResponse(description="Payment details")
    }
)
@permission_classes([AllowAny])
@api_view(['GET'])
def paystack_details(request, pk=None):
    """
    Return an HTML page that redirects back to the Inethi app
    """
    if pk is None:
        return Response({"message": "Provide a payment id, e.g. /paystack/details/123/"})
    
    deep_link = f"inethi://paystack-details/{pk}"
    safe_link = escape(deep_link)
    
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Payment Processing</title>
  <style>
    body {{
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      background: #f5f5f7;
      margin: 0;
      display: flex;
      align-items: center;
      justify-content: center;
      min-height: 100vh;
      text-align: center;
    }}
    .card {{
      background: #fff;
      padding: 2rem 1.5rem;
      border-radius: 16px;
      box-shadow: 0 4px 20px rgba(0,0,0,.08);
      max-width: 360px;
      width: 90%;
    }}
    h1 {{ font-size: 1.25rem; margin: 0 0 .5rem; }}
    p  {{ color: #666; margin: 0 0 1.5rem; font-size: .95rem; }}
    a.button {{
      display: inline-block;
      background: #1a73e8;
      color: #fff;
      text-decoration: none;
      padding: .9rem 1.75rem;
      border-radius: 999px;
      font-weight: 600;
      font-size: 1rem;
    }}
    a.button:active {{ background: #1558b0; }}
    .hint {{ margin-top: 1.25rem; font-size: .8rem; color: #999; }}
  </style>
</head>
<body>
  <div class="card">
    <h1>Payment Processing</h1>
    <p>Tap the button below to return to the Inethi app with your payment confirmation.</p>
    <a class="button" href="{safe_link}">Return to Inethi App</a>
    <div class="hint">If nothing happens, make sure the Inethi app is installed.</div>
  </div>
</body>
</html>"""
    
    return HttpResponse(html, content_type="text/html")


@extend_schema(
    summary="Charge Saved Card",
    description="Charge a previously saved/authorized card",
    request=RecurringChargeSerializer,
    responses={
        200: OpenApiResponse(
            description="Card charged successfully",
            examples={
                "application/json": {
                    "status": "success",
                    "reference": "pst-recurring-xyz",
                    "message": "Card charged successfully"
                }
            }
        ),
        400: OpenApiResponse(description="Invalid request data")
    }
)
@permission_classes([AllowAny])
@api_view(['POST'])
def charge_saved_card(request):
    """
    Charge a previously saved card
    
    POST body:
    {
        "authorization_code": "AUTH_xxx",
        "email": "user@example.com",
        "amount_cents": 15000,
        "metadata": {...}
    }
    """
    if not PAYSTACK_SECRET_KEY:
        return Response(
            {"error": "Paystack not configured"},
            status=status.HTTP_503_SERVICE_UNAVAILABLE
        )
    
    serializer = RecurringChargeSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    authorization_code = serializer.validated_data['authorization_code']
    email = serializer.validated_data['email']
    amount = serializer.validated_data['amount_cents']
    metadata = serializer.validated_data.get('metadata', {})
    
    from uuid import uuid4
    reference = f"beu-recurring-{uuid4().hex[:12]}"
    
    try:
        client = PaystackClient(PAYSTACK_SECRET_KEY)
        result = client.charge_authorization(
            email=email,
            amount=amount,
            authorization_code=authorization_code,
            reference=reference,
            metadata=metadata
        )
        
        # Store transaction
        transaction = PaystackTransaction.objects.create(
            reference=reference,
            authorization_url='',
            amount_cents=amount,
            currency='ZAR',
            email=email,
            metadata=metadata,
            authorization_code=authorization_code,
            status=result.get('status', 'pending')
        )
        
        logger.info(f"Charged saved card: {reference}")
        
        return Response({
            'status': 'success' if result.get('status') == 'success' else 'pending',
            'reference': reference,
            'message': result.get('gateway_response', 'Transaction processed')
        })
    
    except Exception as e:
        logger.error(f"Charge saved card failed: {str(e)}")
        return Response(
            {"error": f"Charge failed: {str(e)}"},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@extend_schema(
    summary="Refund Transaction",
    description="Refund a payment transaction (full or partial)",
    responses={
        200: OpenApiResponse(
            description="Refund initiated",
            examples={
                "application/json": {
                    "status": "success",
                    "refund_reference": "ref-xyz",
                    "message": "Refund initiated"
                }
            }
        )
    }
)
@permission_classes([AllowAny])
@api_view(['POST'])
def refund_transaction(request):
    """
    Refund a Paystack transaction
    
    POST body:
    {
        "reference": "beu-xxx",
        "amount_cents": 15000  # optional, for partial refunds
    }
    """
    if not PAYSTACK_SECRET_KEY:
        return Response(
            {"error": "Paystack not configured"},
            status=status.HTTP_503_SERVICE_UNAVAILABLE
        )
    
    reference = request.data.get('reference')
    amount = request.data.get('amount_cents')
    
    if not reference:
        return Response(
            {"error": "reference required"},
            status=status.HTTP_400_BAD_REQUEST
        )
    
    try:
        # Get transaction
        transaction = PaystackTransaction.objects.get(reference=reference)
        
        if transaction.status != 'success':
            return Response(
                {"error": "Only successful transactions can be refunded"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        client = PaystackClient(PAYSTACK_SECRET_KEY)
        
        # Extract transaction ID from gateway response
        gateway_data = json.loads(transaction.gateway_response or '{}')
        transaction_id = gateway_data.get('id')
        
        if not transaction_id:
            return Response(
                {"error": "Transaction ID not found"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        result = client.refund(transaction_id, amount)
        
        transaction.status = 'reversed'
        transaction.save()
        
        logger.info(f"Refunded transaction: {reference}")
        
        return Response({
            'status': 'success',
            'reference': reference,
            'refund_reference': result.get('reference')
        })
    
    except PaystackTransaction.DoesNotExist:
        return Response(
            {"error": "Transaction not found"},
            status=status.HTTP_404_NOT_FOUND
        )
    except Exception as e:
        logger.error(f"Refund failed: {str(e)}")
        return Response(
            {"error": f"Refund failed: {str(e)}"},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@extend_schema(
    summary="Deactivate Saved Card",
    description="Deactivate a saved card authorization to prevent future charges",
    responses={
        200: OpenApiResponse(
            description="Card deactivated",
            examples={
                "application/json": {
                    "status": "success",
                    "message": "Card deactivated successfully"
                }
            }
        )
    }
)
@permission_classes([AllowAny])
@api_view(['POST'])
def deactivate_card(request):
    """
    Deactivate a saved card authorization
    
    POST body:
    {
        "authorization_code": "AUTH_xxx"
    }
    """
    if not PAYSTACK_SECRET_KEY:
        return Response(
            {"error": "Paystack not configured"},
            status=status.HTTP_503_SERVICE_UNAVAILABLE
        )
    
    authorization_code = request.data.get('authorization_code')
    if not authorization_code:
        return Response(
            {"error": "authorization_code required"},
            status=status.HTTP_400_BAD_REQUEST
        )
    
    try:
        client = PaystackClient(PAYSTACK_SECRET_KEY)
        client.deactivate_authorization(authorization_code)
        
        # Mark payment methods as deactivated
        PaymentMethod.objects.filter(
            authorization_code=authorization_code
        ).update(status='deactivated', deactivated_at=timezone.now())
        
        logger.info(f"Deactivated card: {authorization_code}")
        
        return Response({'status': 'success', 'message': 'Card deactivated'})
    
    except Exception as e:
        logger.error(f"Deactivation failed: {str(e)}")
        return Response(
            {"error": f"Deactivation failed: {str(e)}"},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@csrf_exempt
@require_http_methods(["POST"])
def webhook(request):
    """
    Paystack webhook handler for payment notifications
    
    Webhook events: charge.success, charge.failed, etc.
    """
    # Verify webhook signature
    if not verify_paystack_webhook(request):
        logger.warning("Invalid Paystack webhook signature")
        return HttpResponse(status=401)
    
    try:
        data = json.loads(request.body)
        event = data.get('event')
        reference = data.get('data', {}).get('reference')
        
        logger.info(f"Paystack webhook: {event} - {reference}")
        
        if event == 'charge.success':
            transaction_data = data.get('data', {})
            reference = transaction_data.get('reference')
            
            try:
                transaction = PaystackTransaction.objects.get(reference=reference)
                transaction.status = 'success'
                transaction.gateway_response = json.dumps(transaction_data)
                transaction.verified_at = timezone.now()
                
                # Extract card info
                authorization = transaction_data.get('authorization', {})
                if authorization:
                    transaction.authorization_code = authorization.get('authorization_code')
                    transaction.card_brand = authorization.get('brand')
                    transaction.last_four = authorization.get('last4')
                    
                    # Create or update payment method
                    PaymentMethod.objects.update_or_create(
                        authorization_code=authorization.get('authorization_code'),
                        defaults={
                            'customer_code': transaction_data.get('customer', {}).get('customer_code', ''),
                            'email': transaction_data.get('customer', {}).get('email', ''),
                            'card_brand': authorization.get('brand', ''),
                            'card_last_four': authorization.get('last4', ''),
                            'exp_month': authorization.get('exp_month', ''),
                            'exp_year': authorization.get('exp_year', ''),
                            'bank': authorization.get('bank', ''),
                            'signature': authorization.get('signature', ''),
                            'status': 'active'
                        }
                    )
                
                transaction.save()
                logger.info(f"Transaction {reference} marked as success")
            
            except PaystackTransaction.DoesNotExist:
                logger.warning(f"Transaction not found: {reference}")
        
        elif event == 'charge.failed':
            try:
                transaction = PaystackTransaction.objects.get(reference=reference)
                transaction.status = 'failed'
                transaction.gateway_response = json.dumps(data.get('data', {}))
                transaction.save()
                logger.info(f"Transaction {reference} marked as failed")
            except PaystackTransaction.DoesNotExist:
                pass
        
        return HttpResponse(status=200)
    
    except json.JSONDecodeError:
        logger.error("Invalid JSON in webhook request")
        return HttpResponse(status=400)
    except Exception as e:
        logger.error(f"Webhook processing error: {str(e)}")
        return HttpResponse(status=500)
