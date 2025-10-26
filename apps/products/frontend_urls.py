from django.urls import path
from . import frontend_views as views

urlpatterns = [
    path('', views.homepage, name='homepage'),
    path('products/', views.product_list, name='product_list'),
    
    # --- THIS IS THE FIX ---
    # The more specific 'compare' URL must come BEFORE the general '<slug:slug>' URL.
    path('products/compare/', views.comparison_view, name='product_comparison'),
    
    # This is a "catch-all" and must come last.
    path('products/<slug:slug>/', views.product_detail, name='product_detail'),
    
    # Review & Question Submission
    path('products/<int:product_id>/add-review/', views.add_review, name='add_review'),
    path('products/<int:product_id>/add-question/', views.add_question, name='add_question'),
]