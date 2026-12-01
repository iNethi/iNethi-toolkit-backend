import asyncio
import logging

from django.db import transaction
from rest_framework.decorators import (
    api_view,
    authentication_classes,
    permission_classes,
)

from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from django.conf import settings
from rest_framework.response import Response
from rest_framework import status
from daraja_sdk import MpesaClient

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

logger = logging.getLogger(__name__)

async def _initiate_stk_push(phone, amount):
    async with MpesaClient(
        consumer_key=settings.MPESA_CONSUMER_KEY,
        consumer_secret=settings.MPESA_CONSUMER_SECRET,
        shortcode=settings.MPESA_SHORTCODE,
        passkey=settings.MPESA_PASSKEY,
        callback_url=settings.MPESA_CALLBACK_URL,
        environment=settings.MPESA_ENV,
    ) as client:

        result = await client.stk_push(
            phone=phone,
            amount=amount,
            account_reference="BUNDLE-12345",
            transaction_desc="Internet Bundle Purchase",
        )

        return result


@api_view(['GET', 'POST'])
def hello_world_mpesa(request):

    # GET: Health check
    if request.method == 'GET':
        return Response(
            {
                "message": "Hello World from payment_mpesa!",
                "mpesa": "ready"
            },
            status=status.HTTP_200_OK
        )

    # POST: Initiate payment
    phone = request.data.get('phone')
    amount = request.data.get('amount')

    if not phone:
        return Response(
            {"error": "Phone number is required."},
            status=status.HTTP_400_BAD_REQUEST
        )

    if not amount:
        return Response(
            {"error": "Amount is required."},
            status=status.HTTP_400_BAD_REQUEST
        )

    try:
        amount = int(amount)

        if amount <= 0:
            return Response(
                {"error": "Amount must be greater than zero."},
                status=status.HTTP_400_BAD_REQUEST
            )

    except (ValueError, TypeError):
        return Response(
            {"error": "Amount must be a valid integer."},
            status=status.HTTP_400_BAD_REQUEST
        )

    try:

        result = asyncio.run(
            _initiate_stk_push(
                phone=phone,
                amount=amount
            )
        )

        logger.info(
            "STK Push initiated for phone %s, amount %s",
            phone,
            amount
        )

        return Response(
            {
                "status": "success",
                "message": "STK Push initiated",
                "result": result
            },
            status=status.HTTP_200_OK
        )

    except Exception as e:

        logger.exception("Failed to initiate M-Pesa STK Push")

        return Response(
            {
                "status": "error",
                "message": "Failed to initiate STK Push",
                "detail": str(e)
            },
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )
        
@api_view(['GET', 'POST'])
def create_stk_push(request):

    # GET: Health check
    if request.method == 'GET':
        return Response(
            {
                "message": "STK Push for M-Pesa",
                "mpesa": "ready"
            },
            status=status.HTTP_200_OK
        )

    # POST: Initiate payment
    phone  = request.data.get('phone')
    amount = request.data.get('amount')
    metadata = request.data.get('metadata',{})
    

    if not phone:
        return Response(
            {"error": "Phone number is required."},
            status=status.HTTP_400_BAD_REQUEST
        )

    if not amount:
        return Response(
            {"error": "Amount is required."},
            status=status.HTTP_400_BAD_REQUEST
        )

    try:
        amount = int(amount)

        if amount <= 0:
            return Response(
                {"error": "Amount must be greater than zero."},
                status=status.HTTP_400_BAD_REQUEST
            )

    except (ValueError, TypeError):
        return Response(
            {"error": "Amount must be a valid integer."},
            status=status.HTTP_400_BAD_REQUEST
        )

    try:

        result = asyncio.run(
            _initiate_stk_push(
                phone=phone,
                amount=amount
            )
        )

        logger.info(
            "STK Push initiated for phone %s, amount %s",
            phone,
            amount
        )
        
        #================
        bundle_id   = metadata.get("bundle_id")
        permanent_user_id = metadata.get("permanent_user_id")
        
        logger.info("== Bundle ID is %s", bundle_id)
        logger.info("== Permanent User ID IS %s", permanent_user_id)
        fail_flag   = False
        try:                                                           
            radiusdesk_user = RadiusDeskUser.objects.get(id=permanent_user_id)                                                   
        except RadiusDeskUser.DoesNotExist: 
            logger.error("You do not have a permanent account for this RadiusDesk instance.")
            fail_flag = True
       
        # Retrieve the DataBundle    
        try:
            bundle = InternetBundle.objects.get(pk=bundle_id, is_active=True)
        except DataBundle.DoesNotExist:
            logger.error("Bundle not found or is not active.")
            fail_flag = True
            
        # Retrieve the User
        try:
            user = User.objects.get(pk=radiusdesk_user.user_id)
        except User.DoesNotExist:
            logger.error("There is no core user found")
            fail_flag = True    
      
        if not fail_flag:
            try:    
                # Create successful purchase record
                BundlePurchase.objects.create(
                    user=user,
                    bundle=bundle,
                    radiusdesk_user=radiusdesk_user,
                    payment_method='m-pesa',
                    amount_paid=float(bundle.price),
                    status='pending',
                    payment_reference=result.get('CheckoutRequestID'),
                    payment_metadata=result,                 
                )
                
            except Exception as e:
                logger.error("Could not create bundle purchase")           
            
        #==================
        return Response(
            {
                "status": "success",
                "message": "STK Push initiated",
                "metadata" : metadata,
                "result": result
            },
            status=status.HTTP_200_OK
        )

    except Exception as e:

        logger.exception("Failed to initiate M-Pesa STK Push")

        return Response(
            {
                "status": "error",
                "message": "Failed to initiate STK Push",
                "detail": str(e)
            },
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )

        
@api_view(["POST"])
@authentication_classes([])  # Disables Session/JWT auth (also bypasses DRF CSRF checks)
@permission_classes([AllowAny])  # Overrides global IsAuthenticated settings
def mpesa_callback(request):

    try:
        callback_data = request.data

        logger.info("M-Pesa callback received")
        
        stk_callback = (
            callback_data
            .get("Body", {})
            .get("stkCallback", {})
        )
        
        try:
            handle_mpesa_callback(stk_callback)
        except Exception:
            # Log but DO NOT re-raise / return non-200 — Daraja will retry
            logger.exception("Error handling M-Pesa callback: %r", callback)

        checkout_request_id = stk_callback.get(
            "CheckoutRequestID"
        )

        merchant_request_id = stk_callback.get(
            "MerchantRequestID"
        )

        result_code = stk_callback.get(
            "ResultCode"
        )

        result_description = stk_callback.get(
            "ResultDesc"
        )

        logger.info(
            "M-Pesa callback: CheckoutRequestID=%s, "
            "MerchantRequestID=%s, ResultCode=%s, ResultDesc=%s",
            checkout_request_id,
            merchant_request_id,
            result_code,
            result_description
        )
        
        #Try to get the BundlePurchase - And update it
        purchase = BundlePurchase.objects.get(
            payment_method="m-pesa",
            payment_reference=checkout_request_id,
        )

        # Extract metadata when payment succeeds
        metadata = {}

        if result_code == 0:

            items = (
                stk_callback
                .get("CallbackMetadata", {})
                .get("Item", [])
            )

            for item in items:
                metadata[item.get("Name")] = item.get("Value")

            logger.info(
                "M-Pesa payment successful: %s",
                metadata
            )

        else:

            logger.warning(
                "M-Pesa payment failed: %s",
                result_description
            )

        # Respond to Safaricom
        return Response(
            {
                "ResultCode": 0,
                "ResultDesc": "Callback received successfully"
            },
            status=status.HTTP_200_OK
        )

    except Exception:
    
        logger.exception("Error processing M-Pesa callback")

        # Still return ResultCode 0 so Safaricom does not infinitely retry broken payloads
        return Response(
            {"ResultCode": 0, "ResultDesc": "Accepted"},
            status=status.HTTP_200_OK,
        )
        
def handle_mpesa_callback(callback: dict):
    checkout_id = callback["CheckoutRequestID"]
    result_code = callback["ResultCode"]  # 0 = success

    with transaction.atomic():
        try:
            purchase = (
                BundlePurchase.objects
                .select_for_update()                     # row lock
                .get(payment_method="m-pesa", payment_reference=checkout_id)
            )
        except BundlePurchase.DoesNotExist:
            # log and return 200 anyway — M-Pesa will retry otherwise
            logger.error("Unknown CheckoutRequestID: %s", checkout_id)
            return

        # Idempotency guard — already processed
        if purchase.status == "success":
            return

        if result_code == 0:
            purchase.status = "success"
            purchase.payment_metadata = {
                **(purchase.payment_metadata or {}),
                "mpesa_receipt": callback.get("MpesaReceiptNumber"),
                "phone": callback.get("PhoneNumber"),
                "result_desc": callback.get("ResultDesc"),
            }
            
            radiusdesk_user = purchase.radiusdesk_user            
            bundle = purchase.bundle       
            instance = bundle.radius_desk_instance
            client = RadiusDeskClientManager.get_client(instance)

            if bundle.is_data_bundle:
                # Apply data top-up
                top_up_response = client.users.add_data(
                    user_id=radiusdesk_user.radiusdesk_id,
                    amount=int(bundle.data_gb),
                    unit='gb',
                    comment=f"M-Pesa Bundle purchase: {bundle.name}"
                )
                logger.debug(
                    f"Applied data top-up for user {radiusdesk_user.username}: "
                    f"{top_up_response}"
                )
            else:
                # Apply time top-up
                top_up_response = client.users.add_time(
                    user_id=radiusdesk_user.radiusdesk_id,
                    amount=bundle.time_minutes,
                    unit='minutes',
                    comment=f"M-Pesa Bundle purchase: {bundle.name}"
                )
                logger.debug(
                    f"Applied time top-up for user {radiusdesk_user.username}: "
                    f"{top_up_response}"
                )           
            
        else:
            purchase.status = "failed"
            purchase.payment_metadata = {
                **purchase.payment_metadata,
                "result_code": result_code,
                "result_desc": callback.get("ResultDesc"),
            }

        purchase.save(update_fields=["status", "payment_metadata"])