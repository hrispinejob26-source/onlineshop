from django.urls import path, include
from rest_framework_nested import routers
from .views import (
    UserRegistrationView, 
    UserProfileView, 
    SellerProfileView,
    SellerViewSet,
    SellerReviewViewSet,
    AddressViewSet
)

# Main router for top-level user resources like sellers and addresses
router = routers.DefaultRouter()
router.register(r'sellers', SellerViewSet, basename='seller')
router.register(r'addresses', AddressViewSet, basename='address')

# Nested router for reviews under each seller
# Creates URL: /api/users/sellers/{seller_pk}/reviews/
sellers_router = routers.NestedDefaultRouter(router, r'sellers', lookup='seller')
sellers_router.register(r'reviews', SellerReviewViewSet, basename='seller-reviews')

urlpatterns = [
    # Standalone endpoints for the logged-in user
    path('register/', UserRegistrationView.as_view(), name='user-register'),
    path('me/', UserProfileView.as_view(), name='user-profile'),
    path('seller/profile/', SellerProfileView.as_view(), name='seller-profile'),
    
    # Include router-generated URLs
    path('', include(router.urls)),
    path('', include(sellers_router.urls)),
]