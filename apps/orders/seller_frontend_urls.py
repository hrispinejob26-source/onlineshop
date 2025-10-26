from django.urls import path
from . import seller_frontend_views as views

urlpatterns = [
    path('orders/', views.seller_order_list_view, name='seller_order_list'),

        
    path('orders/', views.seller_order_list_view, name='seller_order_list'),
    path('coupons/', views.seller_coupon_list_view, name='seller_coupon_list'),
    path('coupons/add/', views.seller_add_coupon_view, name='seller_add_coupon'),
    path('coupons/edit/<int:coupon_id>/', views.seller_edit_coupon_view, name='seller_edit_coupon'),
    path('coupons/delete/<int:coupon_id>/', views.seller_delete_coupon_view, name='seller_delete_coupon'),
]