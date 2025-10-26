from django.db.models.signals import post_save
from django.dispatch import receiver
from .models import Product, ProductVariant, StockNotificationSubscription
from apps.core.models import Notification
from apps.core.notification_service import create_notification

def check_and_send_notifications(instance):
    """
    Checks if an item is back in stock and notifies subscribed users.
    'instance' can be either a Product or a ProductVariant.
    """
    
    # Check if the 'stock_quantity' field was actually changed
    if 'stock_quantity' in instance.get_dirty_fields():
        old_stock = instance.get_dirty_fields()['stock_quantity']
        new_stock = instance.stock_quantity
        
        # Only proceed if the item was out of stock (<= 0) and is now in stock (> 0)
        if old_stock <= 0 and new_stock > 0:
            subscriptions = None
            product_to_link = None
            
            # --- THIS IS THE FIX ---
            if isinstance(instance, Product):
                # Case 1: A simple product was restocked
                subscriptions = StockNotificationSubscription.objects.filter(product=instance, is_active=True)
                product_to_link = instance # The instance IS the product
            
            elif isinstance(instance, ProductVariant): 
                # Case 2: A product variant was restocked
                subscriptions = StockNotificationSubscription.objects.filter(variant=instance, is_active=True)
                product_to_link = instance.product # We link to the parent product
            # --- END FIX ---

            if subscriptions:
                for sub in subscriptions:
                    message = f"Good news! '{instance}' is back in stock."
                    create_notification(
                        user=sub.user,
                        notification_type=Notification.NotificationType.ITEM_BACK_IN_STOCK,
                        message=message,
                        content_object=product_to_link # Use the correctly identified product
                    )
                    # Deactivate the subscription so they don't get spammed
                    sub.is_active = False
                    sub.save()

@receiver(post_save, sender=Product)
def product_stock_update(sender, instance, created, **kwargs):
    """Signal receiver for simple product stock changes."""
    if not created:
        check_and_send_notifications(instance)

@receiver(post_save, sender=ProductVariant)
def variant_stock_update(sender, instance, created, **kwargs):
    """Signal receiver for product variant stock changes."""
    if not created:
        check_and_send_notifications(instance)