from django.shortcuts import get_object_or_404
from django.db.models import Case, When
from rest_framework import viewsets, permissions, generics, status
from rest_framework.filters import SearchFilter, OrderingFilter
from rest_framework.decorators import action
from rest_framework.response import Response
from django_filters.rest_framework import DjangoFilterBackend
from .models import (
    Category,
    Product,
    ProductReview,
    Wishlist,
    ProductComparison,
    ProductQuestion
)
from .serializers import (
    CategorySerializer,
    ProductSerializer,
    ProductReviewSerializer,
    CreateReviewSerializer,
    WishlistSerializer,
    WishlistItemActionSerializer,
    ProductComparisonSerializer,
    ProductQuestionSerializer,
    SimpleProductSerializer
)
from .permissions import IsOwnerOrReadOnly, IsWishlistOwner
from .filters import ProductFilter

class CategoryViewSet(viewsets.ReadOnlyModelViewSet):
    """
    A viewset for viewing product categories.
    - GET: `/api/categories/`
    """
    queryset = Category.objects.filter(parent__isnull=True)
    serializer_class = CategorySerializer
    permission_classes = [permissions.AllowAny]

class ProductViewSet(viewsets.ReadOnlyModelViewSet):
    """
    A viewset for viewing products with advanced queries and recommendations.
    - GET: `/api/products/` (with filtering, searching, sorting)
    - GET: `/api/products/{pk}/` (logs to recently viewed)
    """
    queryset = Product.objects.filter(status=Product.ProductStatus.ACTIVE).prefetch_related(
        'reviews', 'variants', 'questions__answer',
        'recommendations_from__recommended_product'
    )
    serializer_class = ProductSerializer
    permission_classes = [permissions.AllowAny]
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_class = ProductFilter
    search_fields = ['name', 'description', 'category__name', 'slug']
    ordering_fields = ['price', 'created_at', 'name']

    def retrieve(self, request, *args, **kwargs):
        """
        Overrides the retrieve method to log the product view in the user's session.
        """
        instance = self.get_object()
        
        # Add to Recently Viewed Logic
        recently_viewed = request.session.get('recently_viewed', [])
        if instance.id in recently_viewed:
            recently_viewed.remove(instance.id)
        recently_viewed.insert(0, instance.id)
        request.session['recently_viewed'] = recently_viewed[:5] # Keep last 5
        
        serializer = self.get_serializer(instance)
        return Response(serializer.data)

class ReviewViewSet(viewsets.ModelViewSet):
    """
    A ViewSet for managing product reviews.
    - GET, POST: `/api/products/{product_pk}/reviews/`
    """
    serializer_class = ProductReviewSerializer

    def get_permissions(self):
        if self.action == 'create':
            return [permissions.IsAuthenticated()]
        if self.action in ['update', 'partial_update', 'destroy']:
            return [IsOwnerOrReadOnly()]
        return [permissions.AllowAny()]

    def get_queryset(self):
        return ProductReview.objects.filter(product_id=self.kwargs['product_pk'])

    def get_serializer_class(self):
        if self.action == 'create':
            return CreateReviewSerializer
        return ProductReviewSerializer

    def get_serializer_context(self):
        return {'product_id': self.kwargs['product_pk'], 'user': self.request.user}

class ProductQuestionViewSet(viewsets.ModelViewSet):
    """
    A ViewSet for users to ask and view questions about a product.
    - GET, POST: `/api/products/{product_pk}/questions/`
    """
    http_method_names = ['get', 'post', 'head', 'options']
    serializer_class = ProductQuestionSerializer
    
    def get_queryset(self):
        return ProductQuestion.objects.filter(product_id=self.kwargs['product_pk'])
    
    def get_permissions(self):
        if self.action == 'create':
            return [permissions.IsAuthenticated()]
        return [permissions.AllowAny()]
    
    def perform_create(self, serializer):
        product = get_object_or_404(Product, pk=self.kwargs['product_pk'])
        serializer.save(user=self.request.user, product=product)

class WishlistViewSet(viewsets.ModelViewSet):
    """
    A ViewSet for users to manage their wishlists.
    - GET, POST: `/api/wishlists/`
    - GET, PATCH, DELETE: `/api/wishlists/{pk}/`
    """
    serializer_class = WishlistSerializer
    permission_classes = [permissions.IsAuthenticated, IsWishlistOwner]

    def get_queryset(self):
        return Wishlist.objects.filter(user=self.request.user).prefetch_related('products')

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

    @action(detail=True, methods=['post'], serializer_class=WishlistItemActionSerializer, url_path='manage-item')
    def manage_item(self, request, pk=None):
        """Adds or removes a product from a wishlist."""
        wishlist = self.get_object()
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        product_id = serializer.validated_data['product_id']
        product = get_object_or_404(Product, pk=product_id)

        if wishlist.products.filter(pk=product.pk).exists():
            wishlist.products.remove(product)
            message = 'Product removed from wishlist.'
        else:
            wishlist.products.add(product)
            message = 'Product added to wishlist.'

        return Response({'status': message})

class ProductComparisonView(generics.GenericAPIView):
    """
    A view to manage the user's product comparison list.
    - GET, POST, DELETE, PUT: `/api/compare/`
    """
    serializer_class = ProductComparisonSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        obj, created = ProductComparison.objects.get_or_create(user=self.request.user)
        return obj

    def get(self, request, *args, **kwargs):
        comparison_list = self.get_object()
        serializer = self.get_serializer(comparison_list)
        return Response(serializer.data)

    def post(self, request, *args, **kwargs):
        comparison_list = self.get_object()
        product_id = request.data.get('product_id')

        if not product_id:
            return Response({'error': 'Product ID is required.'}, status=status.HTTP_400_BAD_REQUEST)
        if comparison_list.products.count() >= 4:
            return Response({'error': 'You can only compare up to 4 products.'}, status=status.HTTP_400_BAD_REQUEST)

        product = get_object_or_404(Product, pk=product_id)
        comparison_list.products.add(product)
        serializer = self.get_serializer(comparison_list)
        return Response(serializer.data)

    def delete(self, request, *args, **kwargs):
        comparison_list = self.get_object()
        product_id = request.data.get('product_id')

        if not product_id:
            return Response({'error': 'Product ID is required.'}, status=status.HTTP_400_BAD_REQUEST)

        product = get_object_or_404(Product, pk=product_id)
        comparison_list.products.remove(product)
        serializer = self.get_serializer(comparison_list)
        return Response(serializer.data)

    def put(self, request, *args, **kwargs):
        comparison_list = self.get_object()
        comparison_list.products.clear()
        return Response(status=status.HTTP_204_NO_CONTENT)

class RecentlyViewedProductsView(generics.ListAPIView):
    """
    An API view to retrieve the list of products the user has recently viewed.
    - GET: `/api/products/recently-viewed/`
    """
    serializer_class = SimpleProductSerializer
    permission_classes = [permissions.AllowAny]

    def get_queryset(self):
        """Returns a queryset of products based on the IDs stored in the session."""
        recently_viewed_ids = self.request.session.get('recently_viewed', [])
        if not recently_viewed_ids:
            return Product.objects.none()
            
        preserved_order = Case(*[When(pk=pk, then=pos) for pos, pk in enumerate(recently_viewed_ids)])
        return Product.objects.filter(pk__in=recently_viewed_ids).order_by(preserved_order)