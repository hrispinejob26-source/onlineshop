from rest_framework import permissions

class IsOwnerOrReadOnly(permissions.BasePermission):
    """
    Custom permission to only allow owners of an object to edit it.
    """
    def has_object_permission(self, request, view, obj):
        # Read permissions are allowed to any request,
        # so we'll always allow GET, HEAD or OPTIONS requests.
        if request.method in permissions.SAFE_METHODS:
            return True

        # Write permissions are only allowed to the owner of the review.
        return obj.user == request.user
    
class IsSeller(permissions.BasePermission):
    """
    Custom permission to only allow users with the 'SELLER' role.
    """
    def has_permission(self, request, view):
        # Check if the user is authenticated and has the SELLER role.
        return request.user and request.user.is_authenticated and request.user.role == 'SELLER'

class IsProductOwner(permissions.BasePermission):
    """
    Custom permission to only allow the seller of a product to edit it.
    """
    def has_object_permission(self, request, view, obj):
        # Write permissions are only allowed to the seller of the product.
        return obj.seller == request.user
    
class IsWishlistOwner(permissions.BasePermission):
    """
    Custom permission to only allow owners of a wishlist to view or edit it.
    """
    def has_object_permission(self, request, view, obj):
        # Permissions are only allowed to the owner of the wishlist.
        return obj.user == request.user