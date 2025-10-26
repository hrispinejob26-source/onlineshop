from django.urls import path, include
from rest_framework_nested import routers
from .views import (
    CartViewSet,
    CartItemViewSet,
    OrderViewSet,
    ShippingRateViewSet,
    ReturnRequestViewSet,
    api_update_cart_item # Import the view
)

router = routers.DefaultRouter()
router.register(r'cart', CartViewSet, basename='cart')
router.register(r'orders', OrderViewSet, basename='order')
router.register(r'shipping-rates', ShippingRateViewSet, basename='shipping-rate')
router.register(r'returns', ReturnRequestViewSet, basename='return-request')

cart_router = routers.NestedDefaultRouter(router, r'cart', lookup='cart')
cart_router.register(r'items', CartItemViewSet, basename='cart-items')

urlpatterns = [
    path('', include(router.urls)),
    path('', include(cart_router.urls)),
    # --- PASTE THE URL PATTERN HERE ---
    path('cart/update/<int:item_id>/', api_update_cart_item, name='api_update_cart_item'),
]