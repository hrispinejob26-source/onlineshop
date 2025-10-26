import uuid
from decimal import Decimal
from django.db import models
from django.conf import settings
from django.core.validators import MinValueValidator
from apps.products.models import Product, ProductVariant, Category

class ShippingRate(models.Model):
    """
    Model for defining shipping rates based on zones.
    """
    zone_name = models.CharField(max_length=100, unique=True, help_text="e.g., Nairobi, Rest of Kenya")
    method_name = models.CharField(max_length=100, default="Standard Delivery")
    price = models.DecimalField(max_digits=10, decimal_places=2, help_text="Flat rate shipping cost")
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.zone_name} ({self.method_name}) - {self.price}"

class DiscountCoupon(models.Model):
    """
    An advanced model for storing discount coupons with complex rules.
    """
    class DiscountType(models.TextChoices):
        PERCENTAGE = 'PERCENTAGE', 'Percentage'
        FIXED = 'FIXED', 'Fixed Amount'
        FREE_SHIPPING = 'FREE_SHIPPING', 'Free Shipping'

    # Core Details
    code = models.CharField(max_length=50, unique=True)
    discount_type = models.CharField(max_length=20, choices=DiscountType.choices)
    value = models.DecimalField(max_digits=10, decimal_places=2, default=0.00, help_text="Percentage or fixed amount. Not used for free shipping.")
    
    # Ownership (NULL for admin coupons)
    seller = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, null=True, blank=True, limit_choices_to={'role': 'SELLER'})

    # Conditions
    min_purchase_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    
    # Targeting (what the coupon applies to)
    applicable_products = models.ManyToManyField(Product, blank=True)
    applicable_categories = models.ManyToManyField(Category, blank=True)

    # Usage Limits & Validity
    valid_from = models.DateTimeField()
    valid_to = models.DateTimeField()
    max_usage = models.PositiveIntegerField(default=1, help_text="Total number of times the coupon can be used.")
    current_usage = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.code

class Cart(models.Model):
    """
    Shopping cart, associated with a user, coupon, and shipping rate.
    Each user can only have one cart.
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='cart')
    coupon = models.ForeignKey(DiscountCoupon, on_delete=models.SET_NULL, null=True, blank=True)
    shipping_rate = models.ForeignKey(ShippingRate, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Cart for {self.user.email}"
    
    @property
    def sub_total(self):
        return sum(item.sub_total for item in self.items.all())

    @property
    def discount_amount(self):
        # Import locally to prevent circular import error
        from .coupon_service import CouponService
        if not self.coupon:
            return Decimal('0.00')
        service = CouponService(coupon=self.coupon, cart=self)
        return service.get_discount_amount()

    @property
    def shipping_cost(self):
        return self.shipping_rate.price if self.shipping_rate and self.shipping_rate.is_active else Decimal('0.00')

    @property
    def grand_total(self):
        return (self.sub_total - self.discount_amount) + self.shipping_cost

class CartItem(models.Model):
    """
    An item within a shopping cart, linked to a product and optional variant.
    """
    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    variant = models.ForeignKey(ProductVariant, on_delete=models.CASCADE, null=True, blank=True)
    quantity = models.PositiveIntegerField(default=1)

    @property
    def sub_total(self):
        price = self.variant.final_price if self.variant else self.product.price
        return self.quantity * price

    def __str__(self):
        return f"{self.quantity} of {self.product.name}"

class Order(models.Model):
    """
    Represents a completed customer order with all costs and payment method recorded.
    """
    class OrderStatus(models.TextChoices):
        PENDING = 'PENDING', 'Pending'
        PROCESSING = 'PROCESSING', 'Processing'
        SHIPPED = 'SHIPPED', 'Shipped'
        DELIVERED = 'DELIVERED', 'Delivered'
        CANCELLED = 'CANCELLED', 'Cancelled'
    
    class PaymentMethod(models.TextChoices):
        STRIPE = 'STRIPE', 'Stripe'
        MPESA = 'MPESA', 'M-Pesa'
        PAY_ON_DELIVERY = 'PAY_ON_DELIVERY', 'Pay on Delivery'
        
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='orders')
    order_id = models.CharField(max_length=120, unique=True, editable=False, db_index=True)
    status = models.CharField(max_length=20, choices=OrderStatus.choices, default=OrderStatus.PENDING, db_index=True)
    total_price = models.DecimalField(max_digits=10, decimal_places=2) # Price of items only
    discount_applied = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    shipping_method = models.CharField(max_length=200, blank=True, null=True)
    shipping_cost = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    final_price = models.DecimalField(max_digits=10, decimal_places=2, default=0) # Grand total
    coupon_used = models.CharField(max_length=50, blank=True, null=True)
    payment_method = models.CharField(max_length=20, choices=PaymentMethod.choices, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)
    shipping_address = models.TextField()
    
    stripe_checkout_session_id = models.CharField(max_length=255, blank=True, db_index=True)
    mpesa_checkout_request_id = models.CharField(max_length=100, blank=True, db_index=True)
    mpesa_receipt_number = models.CharField(max_length=50, blank=True)

    class Meta:
        indexes = [
            models.Index(fields=['user', 'status']),
            models.Index(fields=['user', '-created_at']),
            models.Index(fields=['-created_at']),
        ]
        ordering = ['-created_at']

    def __str__(self):
        return self.order_id

    def save(self, *args, **kwargs):
        if not self.order_id:
            self.order_id = f"ORD-{uuid.uuid4().hex[:10].upper()}"
        super().save(*args, **kwargs)

class OrderItem(models.Model):
    """
    Represents a single item within an order, linked to a specific variant.
    """
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey(Product, on_delete=models.PROTECT)
    variant = models.ForeignKey(ProductVariant, on_delete=models.PROTECT, null=True, blank=True)
    quantity = models.PositiveIntegerField()
    price_at_purchase = models.DecimalField(max_digits=10, decimal_places=2)

    def __str__(self):
        if self.variant:
            return f"{self.quantity} of {self.product.name} ({self.variant.id}) in Order {self.order.order_id}"
        return f"{self.quantity} of {self.product.name} in Order {self.order.order_id}"

class ReturnRequest(models.Model):
    """
    Model to handle a return request for a specific order item.
    """
    class ReturnStatus(models.TextChoices):
        PENDING = 'PENDING', 'Pending Approval'
        APPROVED = 'APPROVED', 'Approved'
        REJECTED = 'REJECTED', 'Rejected'
        PROCESSING = 'PROCESSING', 'Processing Return'
        COMPLETED = 'COMPLETED', 'Completed'

    class ReturnReason(models.TextChoices):
        DAMAGED = 'DAMAGED', 'Item was damaged'
        WRONG_ITEM = 'WRONG_ITEM', 'Received wrong item'
        NOT_AS_DESCRIBED = 'NOT_AS_DESCRIBED', 'Not as described'
        CHANGED_MIND = 'CHANGED_MIND', 'Changed my mind'
        OTHER = 'OTHER', 'Other'

    order_item = models.OneToOneField(OrderItem, on_delete=models.CASCADE, related_name='return_request')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='return_requests')
    reason = models.CharField(max_length=50, choices=ReturnReason.choices)
    description = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=ReturnStatus.choices, default=ReturnStatus.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Return request for OrderItem #{self.order_item.id}"

class CouponUsage(models.Model):
    """
    Tracks which user has used a specific coupon to enforce one-time use.
    """
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='coupon_usages')
    coupon = models.ForeignKey(DiscountCoupon, on_delete=models.CASCADE, related_name='usages')
    used_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        # This constraint is the core of the feature.
        unique_together = ('user', 'coupon')

    def __str__(self):
        return f"{self.user.email} used {self.coupon.code}"