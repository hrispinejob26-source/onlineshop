from django.db.models.signals import post_save
from django.dispatch import receiver
from .models import Order
from apps.core.models import Notification, ActivityLog
from apps.core.notification_service import create_notification

@receiver(post_save, sender=Order)
def order_notifications_and_logs(sender, instance, created, **kwargs):
    """
    Signal to send notifications when an order is created or updated,
    and to log the purchase event.
    """
    if created:
        # This block runs only when a new order is first created.

        # 1. Log the Purchase in the Audit Trail
        ActivityLog.objects.create(
            actor=instance.user,
            action_type=ActivityLog.ActionType.PURCHASE_MADE,
            details=f"Order {instance.order_id} placed with a total of KES {instance.final_price}."
        )

        # 2. Notify all sellers involved in the order
        sellers = set(item.product.seller for item in instance.items.all())
        for seller in sellers:
            message = f"You have a new order! Order ID: {instance.order_id} has been placed."
            # Pass the order instance as the content_object to make the notification clickable
            create_notification(
                user=seller, 
                notification_type=Notification.NotificationType.ORDER_PLACED, 
                message=message, 
                content_object=instance
            )
    else:
        # This block runs every time an existing order is updated (e.g., status change).
        
        # 1. Notify the buyer that the order status has changed
        buyer = instance.user
        message = f"The status of your order {instance.order_id} has been updated to: {instance.get_status_display()}."
        create_notification(
            user=buyer, 
            notification_type=Notification.NotificationType.ORDER_STATUS_CHANGED, 
            message=message, 
            content_object=instance
        )