from django.db import models
from django.conf import settings
from django.core.validators import MinValueValidator, MaxValueValidator
from django.utils.text import slugify
from dirtyfields import DirtyFieldsMixin

class Category(models.Model):
    """
    Model for product categories, supporting nested structures.
    """
    name = models.CharField(max_length=200)
    slug = models.SlugField(max_length=200, unique=True)
    parent = models.ForeignKey('self', on_delete=models.CASCADE, null=True, blank=True, related_name='children')
    
    class Meta:
        verbose_name_plural = 'Categories'
        unique_together = ('slug', 'parent',)

    def __str__(self):
        return self.name

class Product(DirtyFieldsMixin, models.Model):
    """
    Represents a base product with field change tracking for auditing.
    Manages stock for simple products (those without variants).
    """
    class ProductStatus(models.TextChoices):
        DRAFT = 'DRAFT', 'Draft'
        PENDING_APPROVAL = 'PENDING_APPROVAL', 'Pending Approval'
        ACTIVE = 'ACTIVE', 'Active'
        REJECTED = 'REJECTED', 'Rejected'
    
    class ProductCondition(models.TextChoices):
        NEW = 'NEW', 'Brand New'
        REFURBISHED = 'REFURBISHED', 'Refurbished'
        USED_LIKE_NEW = 'USED_LIKE_NEW', 'Used - Like New'
        USED_GOOD = 'USED_GOOD', 'Used - Good'
        USED_FAIR = 'USED_FAIR', 'Used - Fair'

    seller = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='products')
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, blank=True, related_name='products', db_index=True)
    name = models.CharField(max_length=255, db_index=True)
    slug = models.SlugField(max_length=255, unique=True, blank=True)
    description = models.TextField()
    price = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(0.01)], help_text="Base price of the product.", db_index=True)
    image = models.ImageField(upload_to='products/%Y/%m/%d/', blank=True)
    status = models.CharField(max_length=20, choices=ProductStatus.choices, default=ProductStatus.DRAFT, db_index=True)
    stock_quantity = models.PositiveIntegerField(default=0, help_text="Used for products without variants.")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    # New fields for detailed listings
    condition = models.CharField(max_length=20, choices=ProductCondition.choices, default=ProductCondition.NEW)
    is_negotiable = models.BooleanField(default=False)
    county = models.CharField(max_length=100)
    town = models.CharField(max_length=100)
    delivery_details = models.TextField(blank=True, help_text="Describe your delivery options, e.g., 'Meet-up in CBD', 'Nationwide courier'")
    
    class Meta:
        indexes = [
            models.Index(fields=['seller', 'status']),
            models.Index(fields=['status', '-created_at']),
            models.Index(fields=['category', 'status']),
        ]
        ordering = ['-created_at']

    def save(self, *args, **kwargs):
        """
        Generates a unique slug if it doesn't exist or if the product name changes.
        """
        is_new = self._state.adding
        original_name = self.name
        if not is_new:
            try:
                original_name = Product.objects.get(pk=self.pk).name
            except Product.DoesNotExist:
                pass 

        if not self.slug or self.name != original_name:
            original_slug = slugify(self.name)
            new_slug = original_slug
            counter = 1
            
            while Product.objects.filter(slug=new_slug).exclude(pk=self.pk).exists():
                new_slug = f"{original_slug}-{counter}"
                counter += 1
            self.slug = new_slug
            
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name

class ProductImage(models.Model):
    """
    A separate model to handle multiple images for a single product.
    """
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='images')
    image = models.ImageField(upload_to='products/%Y/%m/%d/')

    def __str__(self):
        return f"Image for {self.product.name}"

class Attribute(models.Model):
    """e.g., Color, Size, Material"""
    name = models.CharField(max_length=100, unique=True)
    def __str__(self): return self.name

class AttributeValue(models.Model):
    """e.g., Red, Blue, Medium, Large, Cotton"""
    attribute = models.ForeignKey(Attribute, on_delete=models.CASCADE, related_name='values')
    value = models.CharField(max_length=100)
    class Meta: unique_together = ('attribute', 'value')
    def __str__(self): return f"{self.attribute.name}: {self.value}"

class ProductVariant(DirtyFieldsMixin, models.Model):
    """Represents a specific variant of a product, holding its own inventory and price."""
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='variants')
    attributes = models.ManyToManyField(AttributeValue)
    sku = models.CharField(max_length=100, unique=True, blank=True, null=True)
    price_modifier = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    stock_quantity = models.PositiveIntegerField(default=0)
    class Meta: ordering = ['id']
    def __str__(self):
        attributes_str = ', '.join([str(a.value) for a in self.attributes.all()])
        return f"{self.product.name} ({attributes_str})"
    @property
    def final_price(self): return self.product.price + self.price_modifier

class InventoryHistory(models.Model):
    """Logs every change to a product's inventory for auditing."""
    class ChangeReason(models.TextChoices):
        MANUAL_UPDATE = 'MANUAL_UPDATE', 'Manual Update by Seller'
        ORDER_PLACEMENT = 'ORDER_PLACEMENT', 'Order Placement by Customer'
        RETURN_RESTOCK = 'RETURN_RESTOCK', 'Product Return and Restock'
        INITIAL_STOCK = 'INITIAL_STOCK', 'Initial Stock Entry'

    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='history_logs', null=True, blank=True)
    product_variant = models.ForeignKey(ProductVariant, on_delete=models.CASCADE, related_name='history_logs', null=True, blank=True)
    quantity_change = models.IntegerField()
    new_quantity = models.PositiveIntegerField()
    reason = models.CharField(max_length=50, choices=ChangeReason.choices)
    notes = models.CharField(max_length=255, blank=True, null=True)
    timestamp = models.DateTimeField(auto_now_add=True)
    class Meta:
        verbose_name_plural = 'Inventory Histories'
        ordering = ['-timestamp']
    def __str__(self): 
        item = self.product_variant or self.product
        return f"Change for {item} at {self.timestamp}"

class ProductReview(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='reviews')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='reviews')
    rating = models.IntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    comment = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta: unique_together = ('product', 'user',)

class Wishlist(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='wishlists')
    products = models.ManyToManyField(Product, blank=True)
    name = models.CharField(max_length=255, default='My Wishlist')
    class Meta: unique_together = ('user', 'name')

class ProductComparison(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='product_comparison')
    products = models.ManyToManyField(Product, blank=True)

class ProductRecommendation(models.Model):
    source_product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='recommendations_from')
    recommended_product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='recommendations_to')
    score = models.FloatField(default=0.0)
    class Meta: unique_together = ('source_product', 'recommended_product')

class ProductQuestion(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='questions')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='questions_asked')
    text = models.TextField(max_length=1000)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta: ordering = ['-created_at']

class ProductAnswer(models.Model):
    question = models.OneToOneField(ProductQuestion, on_delete=models.CASCADE, related_name='answer')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='answers_given')
    text = models.TextField(max_length=1000)
    created_at = models.DateTimeField(auto_now_add=True)

class StockNotificationSubscription(models.Model):
    """
    Tracks a user's request to be notified when a product is back in stock.
    """
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='stock_subscriptions')
    product = models.ForeignKey(Product, on_delete=models.CASCADE, null=True, blank=True)
    variant = models.ForeignKey(ProductVariant, on_delete=models.CASCADE, null=True, blank=True)
    is_active = models.BooleanField(default=True, help_text="Set to False after notification is sent.")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('user', 'product', 'variant')

    def __str__(self):
        item = self.variant or self.product
        return f"{self.user.email} -> {item.name}"