import stripe
import requests
import base64
import json
import logging
from datetime import datetime
from decimal import Decimal

from django.shortcuts import get_object_or_404
from django.conf import settings
from django.http import JsonResponse, HttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.db import transaction

from rest_framework import permissions
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from .models import Order

# Initialize logger
logger = logging.getLogger(__name__)

# --------------------------------------------------------------------------
# STRIPE PAYMENT VIEWS
# --------------------------------------------------------------------------

@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def create_checkout_session_view(request, order_id):
    """
    Creates a Stripe Checkout session for a given order.
    """
    order = get_object_or_404(Order, order_id=order_id, user=request.user, status=Order.OrderStatus.PENDING)
    
    # Validate order amount
    if order.final_price <= 0:
        logger.error(f"Invalid order price for order {order.order_id}: {order.final_price}")
        return Response({'error': 'Invalid order amount.'}, status=400)
    
    stripe.api_key = settings.STRIPE_SECRET_KEY
    
    try:
        checkout_session = stripe.checkout.Session.create(
            payment_method_types=['card'],
            line_items=[{
                'price_data': {
                    'currency': 'kes',
                    'product_data': {
                        'name': f'Order {order.order_id}',
                    },
                    'unit_amount': int(order.final_price * 100),  # Stripe expects amount in cents
                },
                'quantity': 1,
            }],
            mode='payment',
            success_url=settings.FRONTEND_URL + '/payment/success/',
            cancel_url=settings.FRONTEND_URL + '/payment/cancelled/',
            client_reference_id=order.order_id
        )
        
        # Save the session ID to the order
        order.stripe_checkout_session_id = checkout_session.id
        order.save(update_fields=['stripe_checkout_session_id'])
        
        logger.info(f"Created Stripe session for order {order.order_id}")
        return Response({'sessionId': checkout_session.id})
    except stripe.error.StripeError as e:
        logger.error(f"Stripe error creating session for order {order.order_id}: {e}")
        return Response({'error': 'Payment system error. Please try again.'}, status=400)
    except Exception as e:
        logger.exception(f"Unexpected error in create_checkout_session for order {order.order_id}")
        return Response({'error': 'An unexpected error occurred.'}, status=500)

@csrf_exempt
def stripe_webhook_view(request):
    """
    Stripe webhook view to handle payment confirmation events.
    This view is called by Stripe's servers, not by the user.
    """
    payload = request.body
    sig_header = request.META.get('HTTP_STRIPE_SIGNATURE')
    endpoint_secret = settings.STRIPE_WEBHOOK_SECRET
    
    # CRITICAL: Reject requests without signature header
    if not sig_header:
        logger.warning(
            "Stripe webhook called without signature header", 
            extra={'ip': request.META.get('REMOTE_ADDR')}
        )
        return HttpResponse(status=403)
    
    try:
        event = stripe.Webhook.construct_event(
            payload, sig_header, endpoint_secret
        )
    except ValueError as e:
        # Invalid payload
        logger.error(
            f"Invalid Stripe payload: {e}", 
            extra={'ip': request.META.get('REMOTE_ADDR')}
        )
        return HttpResponse(status=400)
    except stripe.error.SignatureVerificationError as e:
        # Invalid signature
        logger.warning(
            f"Invalid Stripe signature: {e}",
            extra={'ip': request.META.get('REMOTE_ADDR')}
        )
        return HttpResponse(status=403)

    # Handle the event
    if event['type'] == 'checkout.session.completed':
        session = event['data']['object']
        
        try:
            # Use select_for_update to prevent race conditions
            with transaction.atomic():
                order = Order.objects.select_for_update().get(
                    stripe_checkout_session_id=session.id
                )
                
                # Prevent double-processing (idempotency)
                if order.status != Order.OrderStatus.PENDING:
                    logger.info(f"Order {order.order_id} already processed, skipping webhook")
                    return HttpResponse(status=200)
                    
                order.status = Order.OrderStatus.PROCESSING
                order.payment_method = Order.PaymentMethod.STRIPE
                order.save(update_fields=['status', 'payment_method'])
                
                logger.info(f"Successfully processed Stripe payment for order {order.order_id}")
                
        except Order.DoesNotExist:
            logger.error(f"Order not found for Stripe session {session.id}")
            return HttpResponse(status=404)
        except Exception as e:
            logger.exception(f"Error processing Stripe webhook: {e}")
            return HttpResponse(status=500)

    return HttpResponse(status=200)

# --------------------------------------------------------------------------
# M-PESA PAYMENT VIEWS
# --------------------------------------------------------------------------

def get_mpesa_access_token():
    """
    Get an M-Pesa access token from the Safaricom API.
    """
    consumer_key = settings.MPESA_CONSUMER_KEY
    consumer_secret = settings.MPESA_CONSUMER_SECRET
    api_url = f"{settings.MPESA_API_URL}/oauth/v1/generate?grant_type=client_credentials"
    
    auth_string = f"{consumer_key}:{consumer_secret}"
    auth_bytes = auth_string.encode('ascii')
    auth_base64 = base64.b64encode(auth_bytes).decode('ascii')
    
    headers = {"Authorization": f"Basic {auth_base64}"}
    
    try:
        response = requests.get(api_url, headers=headers, timeout=10)
        response.raise_for_status()
        result = response.json()
        return result.get('access_token')
    except requests.exceptions.RequestException as e:
        logger.error(f"Error getting M-Pesa token: {e}", exc_info=True)
        return None

@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def initiate_mpesa_payment_view(request, order_id):
    """
    Initiates an M-Pesa STK push for a given order.
    """
    order = get_object_or_404(Order, order_id=order_id, user=request.user, status=Order.OrderStatus.PENDING)
    phone_number = request.data.get('phone_number')

    if not phone_number:
        return JsonResponse({'error': 'Phone number is required.'}, status=400)
    
    # Validate order amount
    if order.final_price <= 0:
        logger.error(f"Invalid order price for M-Pesa payment: order {order.order_id}, amount {order.final_price}")
        return JsonResponse({'error': 'Invalid order amount.'}, status=400)

    # Normalize phone number
    if phone_number.startswith('0'):
        phone_number = '254' + phone_number[1:]
    elif not phone_number.startswith('254'):
        return JsonResponse({'error': 'Invalid phone number format. Must be 07... or 254...'}, status=400)

    access_token = get_mpesa_access_token()
    if not access_token:
        return JsonResponse({'error': 'Could not authenticate with M-Pesa. Please try again later.'}, status=503)

    api_url = f"{settings.MPESA_API_URL}/mpesa/stkpush/v1/processrequest"
    headers = {"Authorization": f"Bearer {access_token}"}
    
    timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
    password_string = f"{settings.MPESA_BUSINESS_SHORTCODE}{settings.MPESA_PASSKEY}{timestamp}"
    password_bytes = password_string.encode('ascii')
    password_base64 = base64.b64encode(password_bytes).decode('ascii')

    payload = {
        "BusinessShortCode": settings.MPESA_BUSINESS_SHORTCODE,
        "Password": password_base64,
        "Timestamp": timestamp,
        "TransactionType": "CustomerPayBillOnline",
        "Amount": int(Decimal(order.final_price).quantize(Decimal('1.00'))),
        "PartyA": phone_number,
        "PartyB": settings.MPESA_BUSINESS_SHORTCODE,
        "PhoneNumber": phone_number,
        "CallBackURL": settings.MPESA_CALLBACK_URL,  # Use settings instead of hardcoded
        "AccountReference": order.order_id,
        "TransactionDesc": f"Payment for Order {order.order_id}"
    }

    try:
        response = requests.post(api_url, json=payload, headers=headers, timeout=10)
        response.raise_for_status()
        result = response.json()

        if result.get('ResponseCode') == '0':
            order.mpesa_checkout_request_id = result['CheckoutRequestID']
            order.save(update_fields=['mpesa_checkout_request_id'])
            logger.info(f"Initiated M-Pesa payment for order {order.order_id}")
        
        return JsonResponse(result)
    except requests.exceptions.RequestException as e:
        logger.error(f"Error initiating M-Pesa payment for order {order.order_id}: {e}", exc_info=True)
        return JsonResponse({'error': 'Error initiating payment. Please try again.'}, status=500)

@csrf_exempt
def mpesa_webhook_view(request):
    """
    M-Pesa webhook view to handle the STK push callback.
    This view is called by Safaricom's servers.
    """
    # SECURITY: Verify request comes from M-Pesa
    # M-Pesa doesn't provide HMAC signatures like Stripe, so we use a secret token
    mpesa_secret = request.META.get('HTTP_X_MPESA_SECRET')
    expected_secret = getattr(settings, 'MPESA_WEBHOOK_SECRET', None)
    
    # Enforce secret validation if configured
    if expected_secret:
        if not mpesa_secret or mpesa_secret != expected_secret:
            logger.warning(
                "Unauthorized M-Pesa webhook attempt - invalid or missing secret",
                extra={'ip': request.META.get('REMOTE_ADDR'), 'has_secret': bool(mpesa_secret)}
            )
            return HttpResponse(status=403)
    else:
        # Log warning if webhook secret is not configured (development only)
        logger.warning("MPESA_WEBHOOK_SECRET not configured - webhook is unsecured!")
    
    try:
        data = json.loads(request.body)
    except json.JSONDecodeError as e:
        logger.error(f"Invalid JSON in M-Pesa webhook: {e}")
        return HttpResponse(status=400)

    stk_callback = data.get('Body', {}).get('stkCallback', {})
    if not stk_callback:
        logger.error("M-Pesa webhook missing stkCallback data")
        return HttpResponse(status=400)

    result_code = stk_callback.get('ResultCode')
    checkout_request_id = stk_callback.get('CheckoutRequestID')
    
    if not checkout_request_id:
        logger.error("M-Pesa webhook missing CheckoutRequestID")
        return HttpResponse(status=400)

    if result_code == 0:
        # --- Payment was successful ---
        try:
            with transaction.atomic():
                order = Order.objects.select_for_update().get(
                    mpesa_checkout_request_id=checkout_request_id
                )
                
                # IDEMPOTENCY: Prevent double-processing
                if order.status != Order.OrderStatus.PENDING:
                    logger.info(
                        f"Order {order.order_id} already processed (status: {order.status}), "
                        f"skipping M-Pesa webhook (idempotency check)"
                    )
                    response_data = {"ResultCode": 0, "ResultDesc": "Accepted"}
                    return JsonResponse(response_data)
                
                # Extract payment details from callback
                callback_metadata = stk_callback.get('CallbackMetadata', {}).get('Item', [])
                mpesa_receipt = None
                amount_paid = None
                
                for item in callback_metadata:
                    name = item.get('Name')
                    if name == 'MpesaReceiptNumber':
                        mpesa_receipt = item.get('Value')
                    elif name == 'Amount':
                        amount_paid = item.get('Value')
                
                # VALIDATION: Verify payment amount matches order total
                if amount_paid is not None:
                    try:
                        amount_paid_decimal = Decimal(str(amount_paid))
                        # Allow small rounding differences (1 KES tolerance)
                        amount_difference = abs(amount_paid_decimal - order.final_price)
                        if amount_difference > Decimal('1.00'):
                            logger.error(
                                f"M-Pesa payment amount mismatch for order {order.order_id}: "
                                f"expected {order.final_price}, received {amount_paid_decimal}"
                            )
                            # Don't process the payment
                            response_data = {"ResultCode": 1, "ResultDesc": "Amount mismatch"}
                            return JsonResponse(response_data)
                    except (ValueError, TypeError) as e:
                        logger.error(f"Invalid amount in M-Pesa callback: {amount_paid}, error: {e}")

                order.status = Order.OrderStatus.PROCESSING
                order.payment_method = Order.PaymentMethod.MPESA
                order.mpesa_receipt_number = mpesa_receipt
                order.save(update_fields=['status', 'payment_method', 'mpesa_receipt_number'])
                
                logger.info(
                    f"Successfully processed M-Pesa payment for order {order.order_id}, "
                    f"receipt: {mpesa_receipt}, amount: {amount_paid}"
                )
                
        except Order.DoesNotExist:
            logger.error(f"Order not found for M-Pesa checkout request {checkout_request_id}")
            return HttpResponse(status=404)
        except Exception as e:
            logger.exception(f"Error processing M-Pesa webhook: {e}")
            return HttpResponse(status=500)

    else:
        # --- Payment failed or was cancelled ---
        try:
            order = Order.objects.get(mpesa_checkout_request_id=checkout_request_id)
            logger.warning(
                f"M-Pesa payment failed for Order {order.order_id} "
                f"with code: {result_code}, request: {checkout_request_id}"
            )
        except Order.DoesNotExist:
            logger.error(f"Order not found for failed M-Pesa payment: {checkout_request_id}")

    # Respond to Safaricom
    response_data = {"ResultCode": 0, "ResultDesc": "Accepted"}
    return JsonResponse(response_data)
