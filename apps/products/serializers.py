from rest_framework import serializers
from django.db import transaction
from django.core.validators import MinValueValidator
from .models import (
    Category, Product, ProductReview, Wishlist, ProductComparison,
    ProductRecommendation, InventoryHistory, ProductQuestion, ProductAnswer,
    ProductVariant
)

class SimpleProductSerializer(serializers.ModelSerializer):
    """A lightweight serializer for displaying product info inside other models."""
    class Meta:
        model = Product
        fields = ['id', 'name', 'price', 'image', 'slug']

class CategorySerializer(serializers.ModelSerializer):
    """Serializer for the Category model."""
    class Meta:
        model = Category
        fields = ['id', 'name', 'slug', 'parent']

class ProductReviewSerializer(serializers.ModelSerializer):
    """Serializer for reading ProductReview models."""
    user = serializers.StringRelatedField(read_only=True)
    class Meta:
        model = ProductReview
        fields = ['id', 'user', 'rating', 'comment', 'created_at']

class RecommendedProductSerializer(serializers.ModelSerializer):
    """Serializer for recommended product details."""
    class Meta:
        model = Product
        fields = ['id', 'name', 'price', 'image', 'slug']

class ProductAnswerSerializer(serializers.ModelSerializer):
    """Serializer for answers to product questions."""
    user = serializers.StringRelatedField(read_only=True)
    class Meta:
        model = ProductAnswer
        fields = ['id', 'user', 'text', 'created_at']

class ProductQuestionSerializer(serializers.ModelSerializer):
    """Serializer for questions about a product."""
    user = serializers.StringRelatedField(read_only=True)
    answer = ProductAnswerSerializer(read_only=True)
    class Meta:
        model = ProductQuestion
        fields = ['id', 'user', 'text', 'created_at', 'answer']

class ProductVariantSerializer(serializers.ModelSerializer):
    """Serializer for product variants."""
    attributes = serializers.StringRelatedField(many=True)
    final_price = serializers.ReadOnlyField()
    class Meta:
        model = ProductVariant
        fields = ['id', 'sku', 'attributes', 'final_price', 'stock_quantity']

class ProductSerializer(serializers.ModelSerializer):
    """Comprehensive serializer for the public Product model view."""
    category = serializers.StringRelatedField()
    seller = serializers.StringRelatedField()
    reviews = ProductReviewSerializer(many=True, read_only=True)
    questions = ProductQuestionSerializer(many=True, read_only=True)
    variants = ProductVariantSerializer(many=True, read_only=True)
    average_rating = serializers.SerializerMethodField()
    recommendations = serializers.SerializerMethodField()
    class Meta:
        model = Product
        fields = [
            'id', 'name', 'slug', 'description', 'price', 'image',
            'category', 'seller', 'stock_quantity', 'average_rating', 'reviews',
            'questions', 'recommendations', 'variants'
        ]

    def get_average_rating(self, obj: Product) -> float:
        reviews = obj.reviews.all()
        return sum(r.rating for r in reviews) / len(reviews) if reviews.exists() else 0.0

    def get_recommendations(self, obj: Product):
        recommendations = ProductRecommendation.objects.filter(source_product=obj)
        recommended_products = [rec.recommended_product for rec in recommendations]
        return RecommendedProductSerializer(recommended_products, many=True).data

class CreateReviewSerializer(serializers.ModelSerializer):
    """Serializer for creating a product review."""
    class Meta:
        model = ProductReview
        fields = ['rating', 'comment']

    def validate(self, data):
        product_id = self.context['product_id']
        user = self.context['user']
        if ProductReview.objects.filter(product_id=product_id, user=user).exists():
            raise serializers.ValidationError("You have already reviewed this product.")
        return data

    def create(self, validated_data):
        product_id = self.context['product_id']
        user = self.context['user']
        return ProductReview.objects.create(
            product_id=product_id, user=user, **validated_data
        )

class SellerProductSerializer(serializers.ModelSerializer):
    """Serializer for sellers to create and manage their base products."""
    class Meta:
        model = Product
        fields = ['id', 'name', 'slug', 'description', 'price', 'image', 'category', 'stock_quantity']
    
    def create(self, validated_data):
        user = self.context['user']
        return Product.objects.create(seller=user, **validated_data)

class SellerVariantSerializer(serializers.ModelSerializer):
    """Serializer for a seller to create and update their product variants."""
    class Meta:
        model = ProductVariant
        fields = ['id', 'attributes', 'sku', 'price_modifier', 'stock_quantity']

class SellerInventorySerializer(serializers.ModelSerializer):
    """Serializer for sellers to update stock for a simple product."""
    class Meta:
        model = Product
        fields = ['stock_quantity']
        extra_kwargs = {
            'stock_quantity': {'validators': [MinValueValidator(0)]}
        }

class WishlistSerializer(serializers.ModelSerializer):
    """Serializer for the Wishlist model."""
    products = SimpleProductSerializer(many=True, read_only=True)
    class Meta:
        model = Wishlist
        fields = ['id', 'name', 'products', 'created_at']

class WishlistItemActionSerializer(serializers.Serializer):
    """Serializer for validating product_id for add/remove actions."""
    product_id = serializers.IntegerField()

    def validate_product_id(self, value):
        if not Product.objects.filter(pk=value).exists():
            raise serializers.ValidationError("Product not found.")
        return value

class ProductComparisonSerializer(serializers.ModelSerializer):
    """Serializer for the ProductComparison model."""
    products = ProductSerializer(many=True, read_only=True)
    class Meta:
        model = ProductComparison
        fields = ['id', 'products']