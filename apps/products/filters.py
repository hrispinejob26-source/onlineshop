from django_filters.rest_framework import FilterSet, CharFilter, NumberFilter
from .models import Product

class ProductFilter(FilterSet):
    """
    Custom FilterSet for the Product model.
    Allows filtering by category, price range, and searching by name.
    """
    # Filter by category slug (e.g., /api/products/?category=electronics)
    category = CharFilter(field_name='category__slug', lookup_expr='iexact')
    
    # Filter by a minimum price (e.g., /api/products/?min_price=50)
    min_price = NumberFilter(field_name='price', lookup_expr='gte')
    
    # Filter by a maximum price (e.g., /api/products/?max_price=200)
    max_price = NumberFilter(field_name='price', lookup_expr='lte')

    class Meta:
        model = Product
        fields = ['category', 'min_price', 'max_price']