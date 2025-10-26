from rest_framework import serializers
from .models import User, UserProfile, SellerProfile, SellerReview, Address

class UserRegistrationSerializer(serializers.ModelSerializer):
    """Serializer for user registration."""
    password = serializers.CharField(write_only=True, required=True, style={'input_type': 'password'})

    class Meta:
        model = User
        fields = ['email', 'password', 'first_name', 'last_name', 'role']
        extra_kwargs = {'first_name': {'required': True}, 'last_name': {'required': True}}

    def create(self, validated_data):
        user = User.objects.create_user(
            email=validated_data['email'],
            password=validated_data['password'],
            first_name=validated_data['first_name'],
            last_name=validated_data['last_name'],
            role=validated_data['role']
        )
        UserProfile.objects.create(user=user)
        if validated_data['role'] == User.Role.SELLER:
            SellerProfile.objects.create(user=user, store_name=f"{user.first_name}'s Store")
        return user

class UserProfileSerializer(serializers.ModelSerializer):
    """Serializer for displaying user profiles."""
    class Meta:
        model = User
        fields = ['id', 'email', 'first_name', 'last_name', 'role']
        read_only_fields = ['email', 'role', 'id']

class SellerProfileSerializer(serializers.ModelSerializer):
    """Serializer for sellers to manage their store profile."""
    class Meta:
        model = SellerProfile
        fields = ['store_name', 'business_registration_number', 'is_verified']
        read_only_fields = ['is_verified']

class SellerReviewSerializer(serializers.ModelSerializer):
    """Serializer for creating and viewing seller reviews."""
    buyer = serializers.StringRelatedField(read_only=True)

    class Meta:
        model = SellerReview
        fields = ['id', 'buyer', 'rating', 'comment', 'created_at']

class AddressSerializer(serializers.ModelSerializer):
    """Serializer for the user's saved addresses."""
    class Meta:
        model = Address
        fields = [
            'id', 'address_line_1', 'address_line_2', 'city',
            'state_province', 'postal_code', 'country', 'is_default'
        ]