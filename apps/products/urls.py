from django.urls import path, include
from rest_framework_nested import routers
from .views import (
    CategoryViewSet,
    ProductViewSet,
    ReviewViewSet,
    WishlistViewSet,
    ProductComparisonView,
    ProductQuestionViewSet,
    RecentlyViewedProductsView
)

router = routers.DefaultRouter()
router.register(r'products', ProductViewSet, basename='product')
router.register(r'categories', CategoryViewSet, basename='category')
router.register(r'wishlists', WishlistViewSet, basename='wishlist')

# Nested router for reviews and questions under each product
products_router = routers.NestedDefaultRouter(router, r'products', lookup='product')
products_router.register(r'reviews', ReviewViewSet, basename='product-reviews')
products_router.register(r'questions', ProductQuestionViewSet, basename='product-questions')

urlpatterns = [
    # Router-generated URLs
    path('', include(router.urls)),
    path('', include(products_router.urls)),
    
    # Standalone View URLs
    path('compare/', ProductComparisonView.as_view(), name='product-comparison'),
    path('products/recently-viewed/', RecentlyViewedProductsView.as_view(), name='recently-viewed-products'),
]