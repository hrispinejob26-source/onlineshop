from django.shortcuts import get_object_or_404
from rest_framework import viewsets, permissions, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework import serializers
from .models import Product, ProductVariant, ProductQuestion, ProductAnswer
from .serializers import (
    SellerProductSerializer,
    SellerVariantSerializer,
    SellerInventorySerializer,
    ProductAnswerSerializer,
    ProductQuestionSerializer
)
from .permissions import IsSeller, IsProductOwner

class SellerProductViewSet(viewsets.ModelViewSet):
    """
    A ViewSet for sellers to manage their base products and submit for approval.
    - GET, POST: `/api/seller/products/`
    - GET, PATCH, DELETE: `/api/seller/products/{pk}/`
    - GET, PATCH: `/api/seller/products/{pk}/inventory/` (For simple products)
    - POST: `/api/seller/products/{pk}/submit-for-approval/`
    """
    serializer_class = SellerProductSerializer
    permission_classes = [IsSeller, IsProductOwner]
    
    def get_queryset(self):
        """This view should only return products owned by the seller."""
        return Product.objects.filter(seller=self.request.user)

    def get_serializer_context(self):
        """Passes user context to the serializer."""
        return {'user': self.request.user}
    
    @action(
        detail=True, methods=['get', 'patch'], url_path='inventory',
        serializer_class=SellerInventorySerializer,
        permission_classes=[IsSeller, IsProductOwner]
    )
    def manage_inventory(self, request, pk=None):
        """Action for a seller to manage stock for a simple product (that has no variants)."""
        product = self.get_object()
        if product.variants.exists():
            return Response(
                {'error': 'This product has variants. Manage stock on each variant individually.'},
                status=status.HTTP_400_BAD_REQUEST
            )
        if request.method == 'GET':
            return Response({'stock_quantity': product.stock_quantity})
        elif request.method == 'PATCH':
            serializer = self.get_serializer(product, data=request.data, partial=True)
            serializer.is_valid(raise_exception=True)
            serializer.save()
            return Response(serializer.data)

    @action(detail=True, methods=['post'], url_path='submit-for-approval')
    def submit_for_approval(self, request, pk=None):
        """Action for a seller to submit a product for admin approval."""
        product = self.get_object()
        
        try:
            seller_profile = request.user.seller_profile
        except request.user._meta.model.seller_profile.RelatedObjectDoesNotExist:
             return Response(
                {'error': 'Seller profile does not exist for this user.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        if not seller_profile.is_verified:
            return Response(
                {'error': 'Your seller account must be verified before submitting products.'},
                status=status.HTTP_403_FORBIDDEN
            )

        if product.status not in [Product.ProductStatus.DRAFT, Product.ProductStatus.REJECTED]:
            return Response(
                {'error': 'Only draft or rejected products can be submitted for approval.'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        product.status = Product.ProductStatus.PENDING_APPROVAL
        product.save()
        return Response({'status': 'Product submitted for approval.'})

class SellerVariantViewSet(viewsets.ModelViewSet):
    """
    A ViewSet for sellers to manage the variants of their products.
    This is now where inventory for complex products is managed.
    - GET, POST: `/api/seller/products/{product_pk}/variants/`
    - GET, PATCH, DELETE: `/api/seller/products/{product_pk}/variants/{pk}/`
    """
    serializer_class = SellerVariantSerializer
    permission_classes = [IsSeller]

    def get_queryset(self):
        """Returns variants for a specific product owned by the seller."""
        return ProductVariant.objects.filter(
            product_id=self.kwargs['product_pk'],
            product__seller=self.request.user
        )

    def perform_create(self, serializer):
        """Creates a variant and links it to the parent product."""
        product = get_object_or_404(
            Product, 
            pk=self.kwargs['product_pk'], 
            seller=self.request.user
        )
        serializer.save(product=product)

class SellerQuestionViewSet(viewsets.ReadOnlyModelViewSet):
    """
    A ViewSet for a seller to view all questions on their products.
    - GET: `/api/seller/questions/`
    """
    serializer_class = ProductQuestionSerializer
    permission_classes = [IsSeller]

    def get_queryset(self):
        """Returns all questions for products owned by the current seller."""
        return ProductQuestion.objects.filter(product__seller=self.request.user).select_related('answer')

class SellerAnswerViewSet(viewsets.ModelViewSet):
    """
    A ViewSet for sellers to answer questions about their products.
    - POST: `/api/seller/questions/{question_pk}/answer/`
    - PATCH, DELETE: `/api/seller/questions/{question_pk}/answer/{pk}/`
    """
    http_method_names = ['post', 'patch', 'delete', 'head', 'options']
    serializer_class = ProductAnswerSerializer
    permission_classes = [IsSeller]

    def get_queryset(self):
        """Sellers can only manage answers to questions on their own products."""
        return ProductAnswer.objects.filter(question__product__seller=self.request.user)

    def perform_create(self, serializer):
        question_id = self.kwargs.get('question_pk')
        question = get_object_or_404(ProductQuestion, pk=question_id)

        # Ensure the question is for a product owned by this seller
        if question.product.seller != self.request.user:
            raise permissions.PermissionDenied("You cannot answer a question for a product you don't own.")
        
        # Ensure a question isn't answered twice
        if hasattr(question, 'answer'):
            raise serializers.ValidationError("This question has already been answered.")

        serializer.save(user=self.request.user, question=question)