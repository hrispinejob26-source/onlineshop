from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.http import HttpResponse
from django.template.loader import render_to_string
from .models import Notification

@login_required
def notification_list_view(request):
    """
    View to display all of the user's notifications.
    """
    notifications = Notification.objects.filter(user=request.user)
    context = {
        'notifications': notifications
    }
    return render(request, 'pages/core/notifications.html', context)

@login_required
def notification_redirect_and_mark_read_view(request, notification_id):
    """
    Marks a single notification as read and then redirects the user
    to the page for the related object (e.g., an order detail page).
    """
    notification = get_object_or_404(Notification, id=notification_id, user=request.user)
    
    # Mark as read if it's not already
    if not notification.is_read:
        notification.is_read = True
        notification.save()
        
    # Redirect to the notification's absolute URL (defined in the model)
    return redirect(notification.get_absolute_url())

@login_required
@require_POST
def htmx_mark_notification_read_view(request):
    """
    HTMX view to mark all unread notifications as read.
    It returns the updated list partial and triggers a navbar update event.
    """
    # Find and update all unread notifications for the user
    notifications = Notification.objects.filter(user=request.user, is_read=False)
    notifications.update(is_read=True)
    
    # After updating, get a fresh list of ALL notifications
    all_notifications = Notification.objects.filter(user=request.user)
    
    # Render the partial template with the fresh data
    html = render_to_string('pages/partials/notification_list.html', {'notifications': all_notifications})
    
    # Create the HTTP response with the new HTML
    response = HttpResponse(html)
    
    # Attach a special header that triggers our 'updateNotificationCount' JavaScript event
    response['HX-Trigger'] = '{"updateNotificationCount": "0"}'
    
    return response

def terms_and_conditions_view(request):
    """
    Renders the static Terms & Conditions page.
    """
    context = {
        'page_title': 'Terms & Conditions'
    }
    return render(request, 'pages/core/terms.html', context)