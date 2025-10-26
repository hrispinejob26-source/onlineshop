import base64
import requests
from datetime import datetime
from django.conf import settings

def get_mpesa_access_token():
    """
    Helper function to get an access token from the Daraja API.
    """
    url = f"{settings.MPESA_API_URL}/oauth/v1/generate?grant_type=client_credentials"
    response = requests.get(url, auth=(settings.MPESA_CONSUMER_KEY, settings.MPESA_CONSUMER_SECRET))
    response.raise_for_status() # Raise an exception for bad status codes
    return response.json()['access_token']

def initiate_stk_push(phone_number: str, amount: int, order_id: str) -> dict:
    """
    Main function to initiate an M-Pesa STK Push.
    
    Time Complexity: O(1) - single external API call.
    Space Complexity: O(1).
    """
    access_token = get_mpesa_access_token()
    
    url = f"{settings.MPESA_API_URL}/mpesa/stkpush/v1/processrequest"
    timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
    
    # Generate the password as per Safaricom's instructions
    password_str = f"{settings.MPESA_BUSINESS_SHORTCODE}{settings.MPESA_PASSKEY}{timestamp}"
    password = base64.b64encode(password_str.encode()).decode()
    
    # The callback URL must be a publicly accessible URL (use ngrok for local dev)
    callback_url = "https://your-public-domain.com/api/callbacks/mpesa/"

    payload = {
        "BusinessShortCode": settings.MPESA_BUSINESS_SHORTCODE,
        "Password": password,
        "Timestamp": timestamp,
        "TransactionType": "CustomerPayBillOnline",
        "Amount": amount,
        "PartyA": phone_number,
        "PartyB": settings.MPESA_BUSINESS_SHORTCODE,
        "PhoneNumber": phone_number,
        "CallBackURL": callback_url,
        "AccountReference": order_id,
        "TransactionDesc": f"Payment for Order {order_id}"
    }

    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json"
    }

    response = requests.post(url, json=payload, headers=headers)
    response.raise_for_status()
    return response.json()