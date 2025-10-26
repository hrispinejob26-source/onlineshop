from rest_framework import serializers
from .models import Notification, ActivityLog

class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = ['id', 'notification_type', 'message', 'is_read', 'created_at']
        read_only_fields = fields

# --- ADD THIS NEW CLASS ---
class ActivityLogSerializer(serializers.ModelSerializer):
    """Serializer for viewing the audit trail."""
    actor = serializers.StringRelatedField(read_only=True)
    
    class Meta:
        model = ActivityLog
        fields = ['id', 'actor', 'action_type', 'details', 'timestamp']
        read_only_fields = fields