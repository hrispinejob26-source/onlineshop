from django.db import models
from django.utils import timezone
from django.shortcuts import get_object_or_404
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.http import JsonResponse
from rest_framework import viewsets, permissions, status, mixins, serializers
from rest_framework.decorators import action
from rest_framework.response import Response
from .models import Cart, CartItem, Order, DiscountCoupon, ShippingRate, ReturnRequest
from .serializers import (
    CartSerializer, 
    AddCartItemSerializer, 
    OrderSerializer,
    ApplyCouponSerializer,
    SelectShippingSerializer,
    CartItemSerializer,
    ReturnRequestSerializer
)

class ShippingRateViewSet(viewsets.ReadOnlyModelViewSet):
    """
    An API viewset for listing available shipping rates.
    - GET: `/api/shipping-rates/`
    """
    queryset = ShippingRate.objects.filter(is_active=True)
    serializer_class = type('ShippingRateSerializer', (serializers.ModelSerializer,), {
        'Meta': type('Meta', (), {'model': ShippingRate, 'fields': '__all__'})
    })
    permission_classes = [permissions.AllowAny]

class CartViewSet(viewsets.GenericViewSet):
    """
    A unified API ViewSet for cart operations.
    - GET, POST: `/api/cart/`
    - POST: `/api/cart/apply_coupon/`
    - POST: `/api/cart/select_shipping/`
    """
    permission_classes = [permissions.IsAuthenticated]

    def list(self, request):
        """Retrieves or creates a cart for the user and returns its details."""
        cart, created = Cart.objects.get_or_create(user=request.user)
        serializer = CartSerializer(cart)
        return Response(serializer.data)

    def create(self, request):
        """Adds an item to the user's cart via the API."""
        cart, _ = Cart.objects.get_or_create(user=request.user)
        serializer = AddCartItemSerializer(data=request.data, context={'cart_id': cart.id})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=['post'], serializer_class=ApplyCouponSerializer)
    def apply_coupon(self, request):
        """Applies a discount coupon to the cart."""
        cart, _ = Cart.objects.get_or_create(user=request.user)
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        code = serializer.validated_data['code']

        try:
            now = timezone.now()
            coupon = DiscountCoupon.objects.get(
                code__iexact=code, is_active=True, valid_from__lte=now, valid_to__gte=now,
                current_usage__lt=models.F('max_usage')
            )
            cart.coupon = coupon
            cart.save()
            return Response(CartSerializer(cart).data)
        except DiscountCoupon.DoesNotExist:
            cart.coupon = None
            cart.save()
            return Response({'error': 'Invalid or expired coupon code.'}, status=status.HTTP_400_BAD_REQUEST)
        
    @action(detail=False, methods=['post'], serializer_class=SelectShippingSerializer)
    def select_shipping(self, request):
        """Selects a shipping rate for the cart."""
        cart, _ = Cart.objects.get_or_create(user=request.user)
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        shipping_rate_id = serializer.validated_data['shipping_rate_id']
        try:
            shipping_rate = ShippingRate.objects.get(pk=shipping_rate_id, is_active=True)
            cart.shipping_rate = shipping_rate
            cart.save()
            return Response(CartSerializer(cart).data)
        except ShippingRate.DoesNotExist:
            return Response({'error': 'Invalid shipping option.'}, status=status.HTTP_400_BAD_REQUEST)

class CartItemViewSet(mixins.UpdateModelMixin, mixins.DestroyModelMixin, viewsets.GenericViewSet):
    """
    API ViewSet for updating and deleting items in a cart.
    - PATCH, DELETE: `/api/cart/items/{pk}/`
    """
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = CartItemSerializer
    
    def get_queryset(self):
        return CartItem.objects.filter(cart__user=self.request.user)

class OrderViewSet(viewsets.ModelViewSet):
    """
    API ViewSet for creating and viewing orders.
    - GET, POST: `/api/orders/`
    """
    http_method_names = ['get', 'post', 'head', 'options']
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = OrderSerializer

    def get_queryset(self):
        return Order.objects.filter(user=self.request.user).order_by('-created_at')

    def get_serializer_context(self):
        return {'user': self.request.user}

class ReturnRequestViewSet(viewsets.ModelViewSet):
    """
    An API ViewSet for users to request and view returns for their order items.
    - GET, POST: `/api/returns/`
    """
    serializer_class = ReturnRequestSerializer
    permission_classes = [permissions.IsAuthenticated]
    http_method_names = ['get', 'post', 'head', 'options']

    def get_queryset(self):
        """Users can only see their own return requests."""
        return ReturnRequest.objects.filter(user=self.request.user)
    
    def get_serializer_context(self):
        """Pass request to serializer for validation."""
        return {'request': self.request}

@login_required
@require_POST
def api_update_cart_item(request, item_id):
    """
    An API-style view that updates a cart item quantity and returns JSON data
    for the frontend JavaScript to process.
    - POST: `/api/cart/update/{item_id}/`
    """
    cart_item = get_object_or_404(CartItem, id=item_id, cart__user=request.user)
    action = request.POST.get('action')
    item_removed = False

    if action == 'increase':
        cart_item.quantity += 1
        cart_item.save()
    elif action == 'decrease':
        cart_item.quantity -= 1
        if cart_item.quantity <= 0:
            cart_item.delete()
            item_removed = True
        else:
            cart_item.save()

    cart = Cart.objects.get(user=request.user)
    
    data = {
        'quantity': 0 if item_removed else cart_item.quantity,
        'item_subtotal': 0 if item_removed else cart_item.sub_total,
        'cart_subtotal': cart.sub_total,
        'cart_grand_total': cart.grand_total,
        'removed': item_removed,
    }
    return JsonResponse(data)