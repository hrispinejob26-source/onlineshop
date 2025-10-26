from django.contrib import admin, messages
from .models import (
    Cart,
    CartItem,
    Order,
    OrderItem,
    DiscountCoupon,
    ShippingRate,
    ReturnRequest
)

@admin.register(ShippingRate)
class ShippingRateAdmin(admin.ModelAdmin):
    list_display = ['zone_name', 'method_name', 'price', 'is_active']
    list_filter = ['is_active']
    search_fields = ['zone_name', 'method_name']

@admin.register(DiscountCoupon)
class DiscountCouponAdmin(admin.ModelAdmin):
    list_display = [
        'code', 'discount_type', 'value', 'seller', 'min_purchase_amount', 
        'valid_to', 'is_active', 'current_usage', 'max_usage'
    ]
    list_filter = ['is_active', 'discount_type', 'seller']
    search_fields = ['code']
    
    # Use searchable dropdowns for easier management of complex coupons
    autocomplete_fields = ['seller', 'applicable_products', 'applicable_categories']
    fieldsets = (
        ('Coupon Details', {
            'fields': ('code', 'discount_type', 'value', 'seller')
        }),
        ('Conditions & Targeting', {
            'fields': ('min_purchase_amount', 'applicable_products', 'applicable_categories')
        }),
        ('Validity & Usage', {
            'fields': ('valid_from', 'valid_to', 'max_usage', 'is_active')
        }),
    )

class OrderItemInline(admin.TabularInline):
    model = OrderItem
    raw_id_fields = ['product', 'variant']
    extra = 0

@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ['order_id', 'user', 'status', 'final_price', 'created_at']
    list_filter = ['status', 'created_at']
    search_fields = ['order_id', 'user__email']
    inlines = [OrderItemInline]

@admin.register(Cart)
class CartAdmin(admin.ModelAdmin):
    list_display = ['id', 'user', 'created_at']

@admin.register(OrderItem)
class OrderItemAdmin(admin.ModelAdmin):
    """Admin registration for OrderItem to enable autocomplete search."""
    list_display = ['id', 'order', 'product', 'variant', 'quantity', 'price_at_purchase']
    search_fields = ['product__name', 'order__order_id', 'variant__sku']
    raw_id_fields = ['order', 'product', 'variant']

@admin.register(ReturnRequest)
class ReturnRequestAdmin(admin.ModelAdmin):
    list_display = ['id', 'order_item', 'user', 'reason', 'status', 'created_at']
    list_filter = ['status', 'reason']
    search_fields = ['user__email', 'order_item__product__name']
    list_editable = ['status']
    actions = ['approve_requests', 'reject_requests']
    autocomplete_fields = ['order_item', 'user']

    def approve_requests(self, request, queryset):
        updated = queryset.update(status=ReturnRequest.ReturnStatus.APPROVED)
        self.message_user(request, f'{updated} return requests were successfully approved.', messages.SUCCESS)
    approve_requests.short_description = "Approve selected return requests"

    def reject_requests(self, request, queryset):
        updated = queryset.update(status=ReturnRequest.ReturnStatus.REJECTED)
        self.message_user(request, f'{updated} return requests were rejected.', messages.WARNING)
    reject_requests.short_description = "Reject selected return requests"