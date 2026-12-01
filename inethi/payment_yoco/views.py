import requests
import json
import logging

from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status
from django.http import HttpResponse
from django.utils.html import escape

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


#---YOCO BLACK EQ--
#YOCO_SECRET_KEY = "sk_live_01bc69f4q9ayb1nb3624bb5a6f23" 
#YOCO_SECRET_KEY = "sk_test_d1db45f4q9ayb1n5bb04161a38d6" 


#---YOCO RADIUSDESK---

YOCO_SECRET_KEY = "sk_live_25e670a98mlLJBm7b0e49138fbd3"
#YOCO_SECRET_KEY = "sk_test_6ba76b2b8mlLJBm53ba4247a0e35" 

@api_view(['GET', 'POST'])
def hello_world_yoco(request):
    # Handle the existing GET request
    if request.method == 'GET':
        return Response({"message": "Hello World from payment_yoco!"})
    
    # Handle the new POST request
    elif request.method == 'POST':
        # Extract the 'message' out of the JSON that was sent
        user_message = request.data.get('message', None)
        
        # If the user forgot to include message we return an error
        if user_message is None:
            return Response(
                {"error": "The 'message' field is compulsory."}, 
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Echo back the message
        return Response(
            {
                "status": "success",
                "echo": f"You submitted: {user_message}"
            },
            status=status.HTTP_200_OK
        )
        
@api_view(['GET'])
def yoco_details(request, pk=None):
    logger.info("===== YOCO DETAILS pk=%s =====", pk)

    if pk is None:
        return Response({"message": "Provide a payment id, e.g. /yoco/details/113/"})

    deep_link = f"inethi://yoco-details/{pk}"
    logger.info("Deep link: %s", deep_link)

    # Escape just in case pk ever comes from a non-int converter in future
    safe_link = escape(deep_link)

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Return to Inethi</title>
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
    <h1>Payment complete</h1>
    <p>Tap the button below to return to the Inethi app.</p>
    <a class="button" href="{safe_link}">Return to Inethi App</a>
    <div class="hint">If nothing happens, make sure the Inethi app is installed.</div>
  </div>
</body>
</html>"""

    return HttpResponse(html, content_type="text/html")
        
@api_view(['GET'])
def yoco_detailsZZ(request, pk=None):
    # Handle the existing GET request
    if request.method == 'GET':
        logger.info("===== YOCO DETAILS =====")
        origin = request.build_absolute_uri('/')[:-1]   # "https://example.com"
        if pk is None:
            # list / summary view
            return Response({"message": "Provide a payment id, e.g. /yoco/details/113/"})
        deep_link = f"inethi://yoco-details/{pk}"
        logger.info("Deep link: %s", deep_link)
        
        # Create a 302 response and manually set the Location header
        response = HttpResponse(status=302)
        response['Location'] = deep_link
        return response         
        #return Response({"message": f"Work in progess for internal redirect {origin} {pk}"})
        
    
@api_view(['POST'])
def create_yoco_checkout(request):
    """
    Recieves 'amount_in_cents' and 'currency' from Expo,
    and create an official Yoco Checkout Session.
    """
    amount = request.data.get('amount_in_cents') # e.g R150.00 is 15000 cent
    currency = request.data.get('currency', 'ZAR')
    metadata = request.data.get('metadata', {})  # Capture metadata from frontend
    
    if not amount:
        return Response({"error": "amount_in_cents is compulsory."}, status=status.HTTP_400_BAD_REQUEST)

    # Validate metadata is a dict (optional but good practice)
    if not isinstance(metadata, dict):
        return Response(
            {"error": "metadata must be a JSON object"}, 
            status=status.HTTP_400_BAD_REQUEST
        )

    # Yoco API configuration
    url = "https://payments.yoco.com/api/checkouts"
    headers = {
        "Authorization": f"Bearer {YOCO_SECRET_KEY}",
        "Content-Type": "application/json"
    }
    
    if metadata:
        # We need permanent_user_id to be present    
        permanent_user_id = metadata.get("permanent_user_id")
        
    origin = request.build_absolute_uri('/')[:-1]   # "https://example.com"
    if origin.startswith("http://"): #If this is behind a Reverse Proxy (like Traefik) we have to force it to https://
        origin = "https://" + origin[len("http://"):]

    payload = {
        "amount": int(amount),
        "currency": currency,
        # Where the client is directed on success / cancel
        "successUrl": f"{origin}/api/v1/yoco/details/{permanent_user_id}/",
        "cancelUrl": f"{origin}/api/v1/yoco/details/{permanent_user_id}/"
        #"successUrl": f"inethi://yoco-details/{permanent_user_id}",
        #"cancelUrl": f"inethi://yoco-details/{permanent_user_id}" 
    }
    
    # Add metadata to payload if provided
    if metadata:
        payload["metadata"] = metadata
        
    logger.info(f"Yoco POST: {payload}")
    
    if permanent_user_id is None:
        return Response(
            {"error": "permanent_user_id is required in metadata"}, 
            status=status.HTTP_400_BAD_REQUEST
        )

    try:
        response = requests.post(url, json=payload, headers=headers, timeout=10)
        yoco_data = response.json()
        logger.info(f"Yoco RESPONSE: {yoco_data}")        
        if response.status_code == 200:
            #Set temp access via RADIUSdesk (21-aug-26)
            logger.info("== Checkout - Permanent User ID IS %s", permanent_user_id)
            fail_flag   = False
            try:                                                           
                radiusdesk_user = RadiusDeskUser.objects.get(id=permanent_user_id)                                                   
            except RadiusDeskUser.DoesNotExist: 
                logger.error("You do not have a permanent account for this RadiusDesk instance.")
                fail_flag = True
                
            if not fail_flag:
                instance = radiusdesk_user.radius_desk_instance
                client = RadiusDeskClientManager.get_client(instance)
                temp_access_response = client.users.set_temp_access(
                    user_id=radiusdesk_user.radiusdesk_id,
                    minutes=15
                )
                logger.info(
                    f"Set Temp Access for user {radiusdesk_user.username}: "
                    f"{temp_access_response}"
                )
             
                   
            # Send the official Yoco-payment link back to Expo
            return Response({
                "status": "success",
                "redirectUrl": yoco_data.get("redirectUrl"),
                "id": yoco_data.get("id")
            }, status=status.HTTP_201_CREATED)
        else:
            return Response({"error": yoco_data}, status=response.status_code)
            
    except requests.exceptions.RequestException as e:
        return Response({"error": f"Error with Yoco-API: {str(e)}"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['POST'])
def yoco_webhook(request):
  
    if request.method != "POST":
        return HttpResponse(status=405)

    # Raw body (needed for signature verification)
    raw_body = request.body
    
    
    logger.info("===== YOCO WEBHOOK =====")
    logger.info("IP: %s", request.META.get("REMOTE_ADDR"))
    logger.info("Method: %s", request.method)

    logger.info("Headers:")
    for key, value in request.headers.items():
        logger.info("  %s: %s", key, value)

    # Headers
    signature = request.headers.get("Webhook-Signature")
    webhook_id = request.headers.get("Webhook-Id")
    timestamp = request.headers.get("Webhook-Timestamp")

    # Verify with Svix here...

    # JSON payload
    data = request.data

    event_type = data.get("type")
    
    logging.warning("Event: %s", event_type)


    if event_type == "payment.succeeded":
        payment     = data["payload"]

        amount      = payment["amount"]
        metadata    = payment.get("metadata", {})
        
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
                    payment_method='yoco',
                    amount_paid=float(bundle.price),
                    status='success'
                )
                
                instance = bundle.radius_desk_instance
                client = RadiusDeskClientManager.get_client(instance)

                if bundle.is_data_bundle:
                    # Apply data top-up
                    top_up_response = client.users.add_data(
                        user_id=radiusdesk_user.radiusdesk_id,
                        amount=int(bundle.data_gb),
                        unit='gb',
                        comment=f"Yoco Bundle purchase: {bundle.name}"
                    )
                    logger.debug(
                        f"Applied data top-up for user {user.username}: "
                        f"{top_up_response}"
                    )
                else:
                    # Apply time top-up
                    top_up_response = client.users.add_time(
                        user_id=radiusdesk_user.radiusdesk_id,
                        amount=bundle.time_minutes,
                        unit='minutes',
                        comment=f"Yoco Bundle purchase: {bundle.name}"
                    )
                    logger.debug(
                        f"Applied time top-up for user {user.username}: "
                        f"{top_up_response}"
                    )

                # Prepare response with change voucher info if present
                response_data = {
                    "success": True,
                    "message": f"Successfully purchased {bundle.name} using Yoco payment",
                    "bundle": {
                        "name": bundle.name,
                        "data_mb": bundle.data_gb,
                        "unit": "MB"
                    },
                    "payment_method": "yoco",
                    "amount_paid": bundle.price
                }
                return Response(response_data, status=status.HTTP_200_OK)
                
            except Exception as e:
                logger.error("Could not create bundle purchase")           
                                                                          
    return Response(status=status.HTTP_200_OK)
    
