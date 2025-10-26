from .models import Notification

def notifications_context(request):
    """
    Makes the unread notification count available to all templates
    for authenticated users.
    """
    if request.user.is_authenticated:
        unread_count = Notification.objects.filter(user=request.user, is_read=False).count()
        return {'unread_notifications_count': unread_count}
    return {}