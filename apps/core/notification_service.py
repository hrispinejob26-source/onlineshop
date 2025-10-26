from .models import Notification
from django.contrib.contenttypes.models import ContentType

def create_notification(user, notification_type, message, content_object=None):
    """
    Helper function to create a new notification, now with a related object.
    """
    notification = Notification(
        user=user,
        notification_type=notification_type,
        message=message
    )
    if content_object:
        notification.content_object = content_object
    notification.save()