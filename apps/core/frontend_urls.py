from django.urls import path
from . import frontend_views as views

urlpatterns = [
    path('notifications/', views.notification_list_view, name='notification_list'),
    path('notifications/<int:notification_id>/read/', views.notification_redirect_and_mark_read_view, name='notification_read_and_redirect'),
    path('htmx/mark-notifications-read/', views.htmx_mark_notification_read_view, name='htmx_mark_read'),
    path('terms-and-conditions/', views.terms_and_conditions_view, name='terms_and_conditions'),
]