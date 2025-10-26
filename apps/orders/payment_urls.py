from django.urls import path
from .payment_views import (
    create_checkout_session_view,
    initiate_mpesa_payment_view,
    stripe_webhook_view,
    mpesa_webhook_view # <<< ADD THIS IMPORT
)

urlpatterns = [
    path('create-checkout-session/<str:order_id>/', create_checkout_session_view, name='create_checkout_session'),
    path('initiate-mpesa-payment/<str:order_id>/', initiate_mpesa_payment_view, name='initiate_mpesa_payment'),
    
    # --- WEBHOOK URLS ---
    path('payment-webhook/stripe/', stripe_webhook_view, name='stripe_webhook'),
    path('payment-webhook/mpesa/', mpesa_webhook_view, name='mpesa_webhook'), # <<< ADD THIS LINE
]