from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .seller_views import SellerOrdersViewSet, SellerDashboardView # Import the new view

router = DefaultRouter()
router.register(r'orders', SellerOrdersViewSet, basename='seller-order')

urlpatterns = [
    # Add the new dashboard URL at the top
    path('dashboard/', SellerDashboardView.as_view(), name='seller-dashboard'),
    path('', include(router.urls)),
]