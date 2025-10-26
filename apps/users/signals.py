from django.contrib.auth.signals import user_logged_in, user_login_failed
from django.dispatch import receiver
from apps.core.models import ActivityLog

@receiver(user_logged_in)
def log_user_login(sender, request, user, **kwargs):
    """
    Signal receiver to log a successful user login.
    """
    # Try to get the IP address from the request headers
    ip_address = request.META.get('HTTP_X_FORWARDED_FOR') or request.META.get('REMOTE_ADDR')
    
    ActivityLog.objects.create(
        actor=user,
        action_type=ActivityLog.ActionType.USER_LOGGED_IN,
        details=f"User logged in from IP: {ip_address}"
    )

@receiver(user_login_failed)
def log_user_login_failure(sender, credentials, request, **kwargs):
    """
    Signal receiver to log a failed login attempt.
    """
    ip_address = request.META.get('HTTP_X_FORWARDED_FOR') or request.META.get('REMOTE_ADDR')
    details = (
        f"Failed login attempt for email '{credentials.get('email')}' "
        f"from IP: {ip_address}"
    )
    ActivityLog.objects.create(
        actor=None, # No user is authenticated yet
        action_type=ActivityLog.ActionType.USER_LOGIN_FAILED,
        details=details
    )