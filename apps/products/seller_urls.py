from django.urls import path, include
from rest_framework.routers import DefaultRouter
from rest_framework_nested import routers
from .seller_views import (
    SellerProductViewSet, 
    SellerAnswerViewSet,
    SellerQuestionViewSet,
    SellerVariantViewSet
)

# Main router for top-level seller resources
router = DefaultRouter()
router.register(r'products', SellerProductViewSet, basename='seller-product')
router.register(r'questions', SellerQuestionViewSet, basename='seller-question')

# Nested router for variants under a specific product
# Creates URL: /api/seller/products/{product_pk}/variants/
products_router = routers.NestedDefaultRouter(router, r'products', lookup='product')
products_router.register(r'variants', SellerVariantViewSet, basename='product-variants')

# Nested router for answering a specific question
# Creates URL: /api/seller/questions/{question_pk}/answer/
questions_router = routers.NestedDefaultRouter(router, r'questions', lookup='question')
questions_router.register(r'answer', SellerAnswerViewSet, basename='question-answer')

urlpatterns = [
    path('', include(router.urls)),
    path('', include(products_router.urls)),
    path('', include(questions_router.urls)),
]