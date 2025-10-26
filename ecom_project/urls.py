"""
Main URL configuration for the ecom_project.

This file acts as the central router for the entire application, directing requests
to the appropriate apps and features. It includes routes for:
- Frontend Pages (Homepage, Product Lists, etc.)
- API Documentation (Swagger & ReDoc)
- The custom admin dashboard
- All backend API endpoints
- JWT authentication
"""
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

# Third-party imports for API documentation and authentication
from rest_framework import permissions
from drf_yasg.views import get_schema_view
from drf_yasg import openapi
from rest_framework_simplejwt.views import (
    TokenObtainPairView,
    TokenRefreshView,
)

# Local imports
from apps.core.admin_views import CustomAdminSite
from apps.products import frontend_views as product_frontend_views
from apps.products import seller_frontend_views
from apps.users import frontend_views as user_frontend_views
from apps.orders import seller_frontend_urls as seller_order_urls
from apps.orders import frontend_urls as buyer_order_urls
from apps.core import frontend_urls as core_frontend_urls
from apps.products import frontend_urls as product_frontend_urls
from apps.products import htmx_views as product_htmx_views

# --- API Documentation Setup ---
schema_view = get_schema_view(
   openapi.Info(
      title="Online Shop API",
      default_version='v1',
      description="Comprehensive API documentation for the Online Shop e-commerce platform.",
      terms_of_service="https://www.google.com/policies/terms/",
      contact=openapi.Contact(email="contact@onlineshop.local"),
      license=openapi.License(name="BSD License"),
   ),
   public=True,
   permission_classes=(permissions.AllowAny,),
)

# --- Custom Admin Site Setup ---
custom_admin_site = CustomAdminSite(name='custom_admin')
custom_admin_site._registry = admin.site._registry


urlpatterns = [
    
    # --------------------------------------------------------------------------
    # ADMIN & DOCUMENTATION
    # --------------------------------------------------------------------------
    path('superadmin/', custom_admin_site.urls),
    path('swagger/', schema_view.with_ui('swagger', cache_timeout=0), name='schema-swagger-ui'),
    path('redoc/', schema_view.with_ui('redoc', cache_timeout=0), name='schema-redoc'),

    # --------------------------------------------------------------------------
    # FRONTEND PAGES (Rendered by Django)
    # --------------------------------------------------------------------------
    
    # --- ADD CORE FRONTEND URLS ---
    path('', include(core_frontend_urls)),
    path('', include(product_frontend_urls)),
    # This URL now gets the list of wishlists to show in a modal/popover
    path('htmx/get-wishlist-options/<int:product_id>/', product_htmx_views.htmx_get_wishlist_options, name='htmx_get_wishlist_options'),
    
    # This URL adds a specific product to a specific list
    path('htmx/add-to-wishlist/<int:product_id>/<int:wishlist_id>/', product_htmx_views.htmx_add_to_wishlist, name='htmx_add_to_wishlist'),
    
    path('htmx/wishlist/create/', product_htmx_views.htmx_create_wishlist, name='htmx_create_wishlist'),
    path('htmx/wishlist/<int:wishlist_id>/remove/<int:product_id>/', product_htmx_views.htmx_delete_wishlist_item, name='htmx_delete_wishlist_item'),
    path('htmx/wishlist/create/modal/', product_htmx_views.htmx_create_wishlist_from_modal, name='htmx_create_wishlist_from_modal'),

    # Public Pages
    path('', product_frontend_views.homepage, name='homepage'),
    path('products/', product_frontend_views.product_list, name='product_list'),
    path('products/<slug:slug>/', product_frontend_views.product_detail, name='product_detail'),
    path('', include(product_frontend_urls)),

    # Authentication
    path('register/', user_frontend_views.register_view, name='register'),
    path('login/', user_frontend_views.login_view, name='login'),
    path('logout/', user_frontend_views.logout_view, name='logout'),

    # Buyer Account Management
    path('account/', user_frontend_views.account_dashboard_view, name='account_dashboard'),
    path('account/addresses/', user_frontend_views.account_addresses_view, name='account_addresses'),
    path('account/addresses/add/', user_frontend_views.add_address_view, name='add_address'),
    path('account/addresses/edit/<int:address_id>/', user_frontend_views.edit_address_view, name='edit_address'),
    path('account/addresses/delete/<int:address_id>/', user_frontend_views.delete_address_view, name='delete_address'),
    path('account/profile/', user_frontend_views.profile_settings_view, name='profile_settings'),

    # Seller Dashboard
    path('seller/dashboard/', seller_frontend_views.seller_dashboard_view, name='seller_dashboard'),
    path('seller/products/', seller_frontend_views.seller_product_list_view, name='seller_product_list'),
    path('seller/products/add/', seller_frontend_views.seller_add_product_view, name='seller_add_product'),
    path('seller/products/edit/<int:product_id>/', seller_frontend_views.seller_edit_product_view, name='seller_edit_product'),
    path('seller/products/delete/<int:product_id>/', seller_frontend_views.seller_delete_product_view, name='seller_delete_product'),
    path('seller/', include(seller_order_urls)), # Includes seller order and coupon management

    # Buyer Cart & Checkout Flow
    path('', include(buyer_order_urls)),

    # --------------------------------------------------------------------------
    # BACKEND API ENDPOINTS
    # --------------------------------------------------------------------------
    path('api/', include('apps.products.urls')),
    path('api/seller/', include('apps.products.seller_urls')),
    path('api/seller/', include('apps.orders.seller_urls')),
    path('api/users/', include('apps.users.urls')),
    path('api/users/password_reset/', include('django_rest_passwordreset.urls', namespace='password_reset')),
    path('api/', include('apps.orders.urls')),
    path('api/', include('apps.orders.payment_urls')),
    path('api/', include('apps.core.urls')),
    
    # --------------------------------------------------------------------------
    # AUTHENTICATION API
    # --------------------------------------------------------------------------
    path('api/token/', TokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('api/token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),


    path('seller/questions/', seller_frontend_views.seller_question_list_view, name='seller_question_list'),
    path('seller/questions/<int:question_id>/answer/', seller_frontend_views.seller_answer_question_view, name='seller_answer_question'),
    path('seller/profile/setup/', user_frontend_views.seller_profile_setup_view, name='seller_profile_setup'),

    path('account/wishlist/', product_frontend_views.wishlist_view, name='wishlist'),

    # --- ADD HTMX URLS ---
    path('htmx/add-to-wishlist/', product_htmx_views.htmx_add_to_wishlist, name='htmx_add_to_wishlist'),
    path('htmx/wishlist/create/', product_htmx_views.htmx_create_wishlist, name='htmx_create_wishlist'),
    path('htmx/wishlist/<int:wishlist_id>/remove/<int:product_id>/', product_htmx_views.htmx_delete_wishlist_item, name='htmx_delete_wishlist_item'),


    # --- ADD HTMX COMPARE URLS ---
    path('htmx/add-to-compare/', product_htmx_views.htmx_add_to_compare, name='htmx_add_to_compare'),
    path('htmx/get-compare-link/', product_htmx_views.htmx_get_compare_link, name='htmx_get_compare_link'),
    path('htmx/compare/remove/<int:product_id>/', product_htmx_views.htmx_remove_from_compare, name='htmx_remove_from_compare'),
    path('htmx/compare/clear/', product_htmx_views.htmx_clear_compare, name='htmx_clear_compare'),

    path('htmx/subscribe-stock/', product_htmx_views.htmx_subscribe_stock, name='htmx_subscribe_stock'),
    path('htmx/search-products/', product_htmx_views.htmx_search_products, name='htmx_search_products'),
    path('seller/<int:user_id>/', user_frontend_views.seller_public_profile_view, name='seller_public_profile'),

    path('account/become-a-seller/', user_frontend_views.become_a_seller_view, name='become_a_seller'),
    path('htmx/products-for-category/<slug:slug>/', product_htmx_views.htmx_get_products_by_category, name='htmx_get_products_by_category'),
]

# ------------------------------------------------------------------------------
# DEVELOPMENT SETTINGS
# ------------------------------------------------------------------------------
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)