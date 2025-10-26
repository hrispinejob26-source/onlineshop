from rest_framework import viewsets, permissions, status
from rest_framework.decorators import action
from rest_framework.response import Response
from .models import Notification, ActivityLog
from .serializers import NotificationSerializer, ActivityLogSerializer

class NotificationViewSet(viewsets.ReadOnlyModelViewSet):
    """
    A ViewSet for users to view and manage their notifications.
    - GET: `/api/notifications/`
    - POST: `/api/notifications/mark-all-as-read/`
    """
    serializer_class = NotificationSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        """Users can only see their own notifications."""
        return Notification.objects.filter(user=self.request.user)
    
    @action(detail=False, methods=['post'], url_path='mark-all-as-read')
    def mark_all_as_read(self, request):
        """Marks all of the user's unread notifications as read."""
        Notification.objects.filter(user=request.user, is_read=False).update(is_read=True)
        return Response(status=status.HTTP_204_NO_CONTENT)

class IsSuperAdmin(permissions.BasePermission):
    """
    Custom permission to only allow access to users with the 'superuser' flag.
    """
    def has_permission(self, request, view):
        return request.user and request.user.is_superuser

class ActivityLogViewSet(viewsets.ReadOnlyModelViewSet):
    """
    A read-only endpoint for superadmins to view the platform's audit trail.
    - GET: `/api/activity-logs/`
    """
    queryset = ActivityLog.objects.select_related('actor').all()
    serializer_class = ActivityLogSerializer
    permission_classes = [IsSuperAdmin] # Only superadmins can view logs