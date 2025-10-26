from django.contrib import admin, messages
from .models import (
    Category, Product, ProductReview, Wishlist, ProductRecommendation,
    Attribute, AttributeValue, ProductVariant, InventoryHistory
)

@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'parent', 'slug')
    prepopulated_fields = {'slug': ('name',)}
    # --- ADD THIS LINE ---
    search_fields = ['name', 'slug']

# Register new models for variants
@admin.register(Attribute)
class AttributeAdmin(admin.ModelAdmin):
    search_fields = ['name']

@admin.register(AttributeValue)
class AttributeValueAdmin(admin.ModelAdmin):
    list_display = ['attribute', 'value']
    search_fields = ['value', 'attribute__name']
    autocomplete_fields = ['attribute']

class ProductVariantInline(admin.TabularInline):
    model = ProductVariant
    extra = 1
    autocomplete_fields = ['attributes']

@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ('name', 'seller', 'category', 'price', 'status')
    list_filter = ('status', 'category', 'seller')
    search_fields = ('name', 'description', 'seller__email')
    prepopulated_fields = {'slug': ('name',)}
    inlines = [ProductVariantInline]  # Use the new variant inline
    actions = ['approve_products', 'reject_products']

    def approve_products(self, request, queryset):
        updated = queryset.update(status=Product.ProductStatus.ACTIVE)
        self.message_user(request, f'{updated} products were successfully approved.', messages.SUCCESS)
    approve_products.short_description = "Approve selected products"

    def reject_products(self, request, queryset):
        updated = queryset.update(status=Product.ProductStatus.REJECTED)
        self.message_user(request, f'{updated} products were rejected.', messages.WARNING)
    reject_products.short_description = "Reject selected products"

@admin.register(ProductReview)
class ProductReviewAdmin(admin.ModelAdmin):
    list_display = ('product', 'user', 'rating', 'created_at')
    list_filter = ('rating', 'created_at')
    search_fields = ('product__name', 'user__email', 'comment')

# Register other models for visibility in the admin
admin.site.register(Wishlist)
admin.site.register(ProductRecommendation)
admin.site.register(InventoryHistory)