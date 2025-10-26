from django.shortcuts import get_object_or_404
from rest_framework import generics, permissions, viewsets, serializers
from .models import User, UserProfile, SellerProfile, SellerReview, Address
from .serializers import (
    UserRegistrationSerializer, 
    UserProfileSerializer, 
    SellerProfileSerializer,
    SellerReviewSerializer,
    AddressSerializer
)
from .permissions import CanReviewSeller
from ..products.permissions import IsSeller, IsOwnerOrReadOnly

class UserRegistrationView(generics.CreateAPIView):
    """API view for user registration."""
    queryset = User.objects.all()
    serializer_class = UserRegistrationSerializer
    permission_classes = [permissions.AllowAny]

class UserProfileView(generics.RetrieveUpdateAPIView):
    """API view for retrieving and updating the logged-in user's profile."""
    serializer_class = UserProfileSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        return self.request.user

class SellerProfileView(generics.RetrieveUpdateAPIView):
    """API view for sellers to manage their store profile."""
    serializer_class = SellerProfileSerializer
    permission_classes = [IsSeller]

    def get_object(self):
        return get_object_or_404(SellerProfile, user=self.request.user)

class SellerViewSet(viewsets.ReadOnlyModelViewSet):
    """A public viewset for listing or retrieving sellers."""
    queryset = User.objects.filter(role=User.Role.SELLER, is_active=True)
    serializer_class = UserProfileSerializer
    permission_classes = [permissions.AllowAny]

class SellerReviewViewSet(viewsets.ModelViewSet):
    """A ViewSet for managing reviews for sellers."""
    serializer_class = SellerReviewSerializer

    def get_queryset(self):
        return SellerReview.objects.filter(seller_id=self.kwargs['seller_pk'])

    def get_permissions(self):
        if self.action == 'create':
            return [CanReviewSeller()]
        if self.action in ['update', 'partial_update', 'destroy']:
            return [IsOwnerOrReadOnly()]
        return [permissions.AllowAny()]

    def perform_create(self, serializer):
        seller = get_object_or_404(User, pk=self.kwargs['seller_pk'], role=User.Role.SELLER)
        self.check_object_permissions(self.request, seller)
        if SellerReview.objects.filter(seller=seller, buyer=self.request.user).exists():
            raise serializers.ValidationError("You have already reviewed this seller.")
        serializer.save(buyer=self.request.user, seller=seller)

class AddressViewSet(viewsets.ModelViewSet):
    """A ViewSet for users to manage their saved shipping addresses."""
    serializer_class = AddressSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        """Users can only see and manage their own addresses."""
        return Address.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        """Automatically assign the address to the logged-in user."""
        serializer.save(user=self.request.user)