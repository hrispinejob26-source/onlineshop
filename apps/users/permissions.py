from rest_framework import permissions
from apps.orders.models import Order

class CanReviewSeller(permissions.BasePermission):
    """
    Permission to check if a buyer has a completed purchase from a seller.
    """

    def has_permission(self, request, view):
        # The user must be an authenticated buyer to post a review.
        if request.method != 'POST':
            return True # Allow GET requests for anyone
        
        return request.user and request.user.is_authenticated and request.user.role == 'BUYER'

    def has_object_permission(self, request, view, obj):
        # obj here is the seller being reviewed.
        # This permission is checked when creating a review.
        # Check if the buyer has a delivered order containing a product from this seller.
        return Order.objects.filter(
            user=request.user,
            status=Order.OrderStatus.DELIVERED,
            items__product__seller=obj
        ).exists()