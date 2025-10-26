from django.db import models
from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.urls import reverse

class Notification(models.Model):
    """
    Model for storing in-app notifications for users, with a generic link
    to the object that triggered the notification (e.g., an Order).
    """
    class NotificationType(models.TextChoices):
        ORDER_PLACED = 'ORDER_PLACED', 'Order Placed'
        ORDER_STATUS_CHANGED = 'ORDER_STATUS_CHANGED', 'Order Status Changed'
        NEW_REVIEW = 'NEW_REVIEW', 'New Review'
        QUESTION_ANSWERED = 'QUESTION_ANSWERED', 'Question Answered'
        NEW_QUESTION = 'NEW_QUESTION', 'New Question Received'
        ITEM_BACK_IN_STOCK = 'ITEM_BACK_IN_STOCK', 'Item Back in Stock'

    # Core Fields
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='notifications')
    notification_type = models.CharField(max_length=50, choices=NotificationType.choices)
    message = models.TextField()
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    # Generic Foreign Key to link to any model (e.g., an Order, a Product)
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE, null=True, blank=True)
    object_id = models.PositiveIntegerField(null=True, blank=True)
    content_object = GenericForeignKey('content_type', 'object_id')

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Notification for {self.user.email}: {self.message[:30]}..."

    def get_absolute_url(self):
        """
        Returns the URL to view the related object, making the notification clickable.
        """
        if self.content_object:
            # Check if the related object is an Order
            if hasattr(self.content_object, 'order_id'):
                return reverse('order_detail', args=[self.content_object.order_id])
            # Check if the related object is a Product
            if hasattr(self.content_object, 'slug'):
                return reverse('product_detail', args=[self.content_object.slug])
        
        # Fallback to the main notification list if there's no specific object link
        return reverse('notification_list')

class ActivityLog(models.Model):
    """
    Model for logging important activities across the platform for auditing.
    """
    class ActionType(models.TextChoices):
        # Admin/Seller Actions
        SELLER_VERIFIED = 'SELLER_VERIFIED', 'Seller Verified'
        PRODUCT_APPROVED = 'PRODUCT_APPROVED', 'Product Approved'
        PRODUCT_REJECTED = 'PRODUCT_REJECTED', 'Product Rejected'
        
        # User Actions
        USER_REGISTERED = 'USER_REGISTERED', 'User Registered'
        USER_LOGGED_IN = 'USER_LOGGED_IN', 'User Logged In'
        USER_LOGIN_FAILED = 'USER_LOGIN_FAILED', 'User Login Failed'
        
        # Transactional Events
        PURCHASE_MADE = 'PURCHASE_MADE', 'Purchase Made'
        ORDER_STATUS_UPDATED = 'ORDER_STATUS_UPDATED', 'Order Status Updated'

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name='activity_logs'
    )
    action_type = models.CharField(max_length=50, choices=ActionType.choices)
    details = models.TextField(blank=True)
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-timestamp']

    def __str__(self):
        actor_email = self.actor.email if self.actor else "System/Anonymous"
        return f"{actor_email} - {self.get_action_type_display()} at {self.timestamp.strftime('%Y-%m-%d %H:%M')}"