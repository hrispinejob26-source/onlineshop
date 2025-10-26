from django.urls import path
from . import frontend_views as views

urlpatterns = [
    # Cart Management
    path('cart/', views.cart_detail, name='cart_detail'),
    # Note: The old 'remove_from_cart' is also gone, as this is now handled by the JS/API view.
    
    # Checkout Flow
    path('checkout/', views.checkout_view, name='checkout'),
    path('checkout/select-shipping/', views.select_shipping_view, name='select_shipping'),

    # Order Management
    path('orders/<str:order_id>/', views.order_detail_view, name='order_detail'),
    path('orders/<str:order_id>/update_status/', views.update_order_status_view, name='update_order_status'),

    # Payment Flow
    path('orders/<str:order_id>/pay/', views.order_confirmation_view, name='order_confirmation'),
    path('orders/<str:order_id>/confirm-pod/', views.confirm_pay_on_delivery_view, name='confirm_pay_on_delivery'),
    path('payment/success/', views.payment_success_view, name='payment_success'),
    path('payment/cancelled/', views.payment_cancelled_view, name='payment_cancelled'),

    # --------------------------------------------------------------------------
    # HTMX-SPECIFIC URLS
    # --------------------------------------------------------------------------
    path('htmx/add-to-cart/', views.htmx_add_to_cart_view, name='htmx_add_to_cart'),
    path('htmx/apply-coupon/', views.htmx_apply_coupon_view, name='htmx_apply_coupon'),

    # --------------------------------------------------------------------------
    # API URL FOR JAVASCRIPT
    # --------------------------------------------------------------------------
    # This is the new endpoint for the JavaScript-powered quantity updates.
    path('api/cart/update/<int:item_id>/', views.api_update_cart_item, name='api_update_cart_item'),

    path('orders/item/<int:item_id>/request-return/', views.request_return_view, name='request_return'),
]