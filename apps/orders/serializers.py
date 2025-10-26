from django.db import transaction
from django.utils import timezone
from rest_framework import serializers
from decimal import Decimal

from .models import Cart, CartItem, Order, OrderItem, DiscountCoupon, ShippingRate, ReturnRequest, CouponUsage
from apps.products.models import Product, InventoryHistory, ProductVariant
from apps.users.models import Address
from apps.products.serializers import SimpleProductSerializer, ProductVariantSerializer

class CartItemSerializer(serializers.ModelSerializer):
    """Serializer for items within a cart, now showing variant details."""
    product = SimpleProductSerializer(read_only=True)
    variant = ProductVariantSerializer(read_only=True)
    sub_total = serializers.SerializerMethodField()

    class Meta:
        model = CartItem
        fields = ['id', 'product', 'variant', 'quantity', 'sub_total']

    def get_sub_total(self, obj: CartItem) -> Decimal:
        price = obj.variant.final_price if obj.variant else obj.product.price
        return obj.quantity * price

class CartSerializer(serializers.ModelSerializer):
    """Serializer for the user's shopping cart with all cost calculations."""
    items = CartItemSerializer(many=True, read_only=True)
    sub_total = serializers.SerializerMethodField()
    discount_amount = serializers.SerializerMethodField()
    shipping_cost = serializers.SerializerMethodField()
    grand_total = serializers.SerializerMethodField()
    coupon = serializers.StringRelatedField()
    shipping_rate = serializers.PrimaryKeyRelatedField(read_only=True)

    class Meta:
        model = Cart
        fields = ['id', 'items', 'coupon', 'sub_total', 'discount_amount', 'shipping_rate', 'shipping_cost', 'grand_total']

    def to_representation(self, instance):
        # Cache items to avoid multiple queries in get_* methods
        instance._cached_items = list(
            instance.items.select_related('product', 'variant').all()
        )
        return super().to_representation(instance)

    def get_sub_total(self, obj: Cart) -> Decimal:
        # Use cached items if available
        items = getattr(obj, '_cached_items', obj.items.all())
        return sum(item.sub_total for item in items)

    def get_discount_amount(self, obj: Cart) -> Decimal:
        if not obj.coupon: return Decimal('0.00')
        from .coupon_service import CouponService
        service = CouponService(coupon=obj.coupon, cart=obj)
        return service.get_discount_amount()
    
    def get_shipping_cost(self, obj: Cart) -> Decimal:
        return obj.shipping_rate.price if obj.shipping_rate and obj.shipping_rate.is_active else Decimal('0.00')

    def get_grand_total(self, obj: Cart) -> Decimal:
        return (self.get_sub_total(obj) - self.get_discount_amount(obj)) + self.get_shipping_cost(obj)

class AddCartItemSerializer(serializers.ModelSerializer):
    """Serializer for adding items (and their variants) to a cart."""
    product_id = serializers.IntegerField()
    variant_id = serializers.IntegerField(required=False, allow_null=True)

    class Meta:
        model = CartItem
        fields = ['id', 'product_id', 'variant_id', 'quantity']

    def validate(self, data):
        product = Product.objects.filter(pk=data['product_id']).first()
        if not product:
            raise serializers.ValidationError("Product not found.")
        
        variant_id = data.get('variant_id')
        if variant_id:
            variant = ProductVariant.objects.filter(pk=variant_id, product=product).first()
            if not variant:
                raise serializers.ValidationError("Variant not found for this product.")
        elif product.variants.exists():
            raise serializers.ValidationError("This product has variants. Please select one.")
        return data

    def save(self, **kwargs):
        cart_id = self.context['cart_id']
        product_id = self.validated_data['product_id']
        variant_id = self.validated_data.get('variant_id')
        quantity = self.validated_data['quantity']
        
        cart_item, created = CartItem.objects.get_or_create(
            cart_id=cart_id,
            product_id=product_id,
            variant_id=variant_id,
            defaults={'quantity': quantity}
        )
        
        if not created:
            cart_item.quantity += quantity
            cart_item.save()
            
        self.instance = cart_item
        return self.instance

class ApplyCouponSerializer(serializers.Serializer):
    """Serializer for validating a coupon code."""
    code = serializers.CharField(max_length=50)
    
class SelectShippingSerializer(serializers.Serializer):
    """Serializer for validating a shipping_rate_id."""
    shipping_rate_id = serializers.IntegerField()

class OrderSerializer(serializers.ModelSerializer):
    """Serializer for creating an order, with hybrid inventory and address book logic."""
    items = serializers.PrimaryKeyRelatedField(many=True, read_only=True)
    address_id = serializers.IntegerField(write_only=True, required=False)

    class Meta:
        model = Order
        fields = [
            'id', 'shipping_address', 'address_id', 'created_at', 'total_price', 
            'discount_applied', 'shipping_cost', 'final_price', 'status', 'items'
        ]
        read_only_fields = ['id', 'created_at', 'total_price', 'discount_applied', 
                            'shipping_cost', 'final_price', 'status', 'items']
        extra_kwargs = {'shipping_address': {'required': False}}

    def validate(self, data):
        if 'address_id' not in data and 'shipping_address' not in data:
            raise serializers.ValidationError("Either a saved address (address_id) or a manual shipping_address must be provided.")
        
        if 'address_id' in data and 'shipping_address' in data:
            raise serializers.ValidationError("Provide either an address_id or a shipping_address, but not both.")
        
        return data

    def create(self, validated_data):
        user = self.context['user']
        cart = Cart.objects.prefetch_related('items__product__variants', 'items__variant').get(user=user)

        if not cart.items.exists():
            raise serializers.ValidationError("Your cart is empty.")

        address_id = validated_data.pop('address_id', None)
        if address_id:
            try:
                address_obj = Address.objects.get(id=address_id, user=user)
                shipping_address_str = (
                    f"{address_obj.address_line_1}, "
                    f"{address_obj.address_line_2 or ''}, "
                    f"{address_obj.city}, {address_obj.postal_code}, "
                    f"{address_obj.country}"
                ).strip(', ')
                validated_data['shipping_address'] = shipping_address_str
            except Address.DoesNotExist:
                raise serializers.ValidationError("The selected address does not exist or does not belong to you.")

        with transaction.atomic():
            cart_serializer = CartSerializer(instance=cart)
            sub_total = cart_serializer.get_sub_total(cart)
            discount = cart_serializer.get_discount_amount(cart)
            shipping_cost = cart_serializer.get_shipping_cost(cart)
            final_price = (sub_total - discount) + shipping_cost
            shipping_method_str = str(cart.shipping_rate) if cart.shipping_rate else None
            
            order = Order.objects.create(
                user=user, total_price=sub_total, discount_applied=discount,
                shipping_cost=shipping_cost, shipping_method=shipping_method_str,
                final_price=final_price, coupon_used=cart.coupon.code if cart.coupon else None,
                **validated_data
            )
            
            order_items_to_create = []
            for item in cart.items.all():
                target_inventory = None
                price_at_purchase = None

                if item.variant:
                    target_inventory = item.variant
                    price_at_purchase = target_inventory.final_price
                elif not item.product.variants.exists():
                    target_inventory = item.product
                    price_at_purchase = target_inventory.price
                else:
                    raise serializers.ValidationError(f"Product '{item.product.name}' requires a variant selection.")

                if target_inventory.stock_quantity < item.quantity:
                    raise serializers.ValidationError(f"Not enough stock for {item.product.name}.")
                
                order_items_to_create.append(
                    OrderItem(
                        order=order, product=item.product, variant=item.variant,
                        quantity=item.quantity, price_at_purchase=price_at_purchase
                    )
                )
                
                target_inventory.stock_quantity -= item.quantity
                target_inventory.save()

                if item.variant:
                    InventoryHistory.objects.create(
                        product_variant=item.variant,
                        quantity_change=-item.quantity,
                        new_quantity=target_inventory.stock_quantity,
                        reason=InventoryHistory.ChangeReason.ORDER_PLACEMENT,
                        notes=f"Order ID: {order.order_id}"
                    )
            
            OrderItem.objects.bulk_create(order_items_to_create)

            # Update coupon usage
            if cart.coupon:
                cart.coupon.current_usage += 1
                cart.coupon.save()
                # Create a record that this specific user has used this coupon
                CouponUsage.objects.create(user=user, coupon=cart.coupon)
            
            # Clear the cart
            cart.items.all().delete()
            cart.coupon = None
            cart.shipping_rate = None
            cart.save()
            
            return order

class ReturnRequestSerializer(serializers.ModelSerializer):
    """Serializer for creating and viewing a return request."""
    order_item_id = serializers.IntegerField(write_only=True)
    user = serializers.StringRelatedField(read_only=True)
    
    class Meta:
        model = ReturnRequest
        fields = ['id', 'order_item_id', 'user', 'reason', 'description', 'status', 'created_at']
        read_only_fields = ['id', 'user', 'status', 'created_at']

    def validate(self, data):
        order_item_id = data.get('order_item_id')
        user = self.context['request'].user
        
        try:
            order_item = OrderItem.objects.get(id=order_item_id, order__user=user)
        except OrderItem.DoesNotExist:
            raise serializers.ValidationError("Order item not found or does not belong to you.")
        
        if order_item.order.status != Order.OrderStatus.DELIVERED:
            raise serializers.ValidationError("You can only request returns for delivered orders.")
            
        if hasattr(order_item, 'return_request'):
             raise serializers.ValidationError("A return request for this item already exists.")

        return data

    def create(self, validated_data):
        order_item_id = validated_data.pop('order_item_id')
        order_item = OrderItem.objects.get(id=order_item_id)
        user = self.context['request'].user
        
        return ReturnRequest.objects.create(
            order_item=order_item, 
            user=user, 
            **validated_data
        )