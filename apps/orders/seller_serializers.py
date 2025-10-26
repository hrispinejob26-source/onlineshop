from rest_framework import serializers
from .models import Order, OrderItem
from apps.products.serializers import SimpleProductSerializer
from apps.users.serializers import UserProfileSerializer

class SellerOrderItemSerializer(serializers.ModelSerializer):
    """
    Serializer for sellers to view the items from orders
    that contain their products.
    """
    product = SimpleProductSerializer(read_only=True)
    
    class Meta:
        model = OrderItem
        fields = ['id', 'product', 'quantity', 'price_at_purchase']

class SellerOrderSerializer(serializers.ModelSerializer):
    """
    Serializer for sellers to view the parent order details.
    Crucially, it only exposes the necessary shipping info and hides
    sensitive buyer details.
    """
    # Nested serializer to show the specific items from this order that belong to the seller
    items = SellerOrderItemSerializer(many=True, read_only=True)
    
    class Meta:
        model = Order
        fields = ['order_id', 'status', 'total_price', 'created_at', 'shipping_address', 'items']
        read_only_fields = ['order_id', 'total_price', 'created_at', 'shipping_address', 'items']