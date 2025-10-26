from django.contrib import admin
from .models import ActivityLog

@admin.register(ActivityLog)
class ActivityLogAdmin(admin.ModelAdmin):
    list_display = ('timestamp', 'actor', 'action_type', 'details')
    list_filter = ('action_type', 'timestamp')
    search_fields = ('actor__email', 'details')
    
    def has_add_permission(self, request):
        # Logs should be immutable
        return False
    def has_change_permission(self, request, obj=None):
        return False
    def has_delete_permission(self, request, obj=None):
        return False