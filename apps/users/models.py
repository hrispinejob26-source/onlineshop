from django.db import models
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.utils import timezone
from django.core.validators import MinValueValidator, MaxValueValidator
from django.conf import settings
from dirtyfields import DirtyFieldsMixin

class UserManager(BaseUserManager):
    """
    Custom manager for the User model.
    """
    def _create_user(self, email, password, is_staff, is_superuser, **extra_fields):
        if not email:
            raise ValueError('Users must have an email address')
        
        email = self.normalize_email(email)
        user = self.model(
            email=email, is_staff=is_staff, is_active=True,
            is_superuser=is_superuser, last_login=timezone.now(),
            date_joined=timezone.now(), **extra_fields
        )
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password, **extra_fields):
        return self._create_user(email, password, False, False, **extra_fields)

    def create_superuser(self, email, password, **extra_fields):
        extra_fields.setdefault('role', User.Role.SUPERADMIN)
        return self._create_user(email, password, True, True, **extra_fields)

class User(AbstractBaseUser, PermissionsMixin):
    """
    Custom User model with roles for Buyers, Sellers, Admins, and Superadmins.
    """
    class Role(models.TextChoices):
        BUYER = 'BUYER', 'Buyer'
        SELLER = 'SELLER', 'Seller'
        ADMIN = 'ADMIN', 'Admin'
        SUPERADMIN = 'SUPERADMIN', 'Superadmin'

    email = models.EmailField(unique=True, max_length=255)
    first_name = models.CharField(max_length=150, blank=True)
    last_name = models.CharField(max_length=150, blank=True)
    role = models.CharField(max_length=50, choices=Role.choices, default=Role.BUYER)
    is_staff = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    is_superuser = models.BooleanField(default=False)
    date_joined = models.DateTimeField(default=timezone.now)
    last_login = models.DateTimeField(null=True, blank=True)
    mfa_enabled = models.BooleanField(default=False)
    mfa_secret = models.CharField(max_length=100, blank=True, null=True)

    objects = UserManager()

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['first_name', 'last_name']

    def __str__(self):
        return self.email

    @property
    def get_full_name(self):
        return f"{self.first_name} {self.last_name}"

class UserProfile(models.Model):
    """
    Stores additional, non-authentication related information about a user.
    """
    class ContactMethod(models.TextChoices):
        EMAIL = 'EMAIL', 'Email'
        PHONE = 'PHONE', 'Phone Call'
        WHATSAPP = 'WHATSAPP', 'WhatsApp'
        SMS = 'SMS', 'SMS'

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    bio = models.TextField(blank=True)
    phone_number = models.CharField(max_length=20, blank=True, help_text="e.g., 2547... or 07...")
    preferred_contact_method = models.CharField(
        max_length=20, 
        choices=ContactMethod.choices, 
        default=ContactMethod.EMAIL
    )
    profile_picture = models.ImageField(upload_to='profile_pics/', null=True, blank=True)
    
    def __str__(self):
        return f"{self.user.email}'s Profile"

class SellerProfile(DirtyFieldsMixin, models.Model):
    """
    Specific profile for users with the 'SELLER' role, with field change tracking.
    """
    class SellerType(models.TextChoices):
        INDIVIDUAL = 'INDIVIDUAL', 'Individual'
        BUSINESS = 'BUSINESS', 'Registered Business'
        SOLE_PROP = 'SOLE_PROP', 'Sole Proprietorship'
        OTHER = 'OTHER', 'Other'

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='seller_profile')
    store_name = models.CharField(max_length=255, unique=True)
    seller_type = models.CharField(max_length=20, choices=SellerType.choices, default=SellerType.INDIVIDUAL)
    contact_person = models.CharField(max_length=255, blank=True)
    phone_number = models.CharField(max_length=20)
    alternate_phone_number = models.CharField(max_length=20, blank=True)
    city = models.CharField(max_length=100, help_text="e.g., Nairobi, Mombasa")
    business_registration_number = models.CharField(max_length=100, blank=True)
    is_verified = models.BooleanField(default=False)
    preferred_contact_method = models.JSONField(default=list, blank=True)
    accepted_payment_methods = models.JSONField(default=list, blank=True)

    def __str__(self):
        return self.store_name

class SellerReview(models.Model):
    """Allows buyers to review sellers after a completed purchase."""
    seller = models.ForeignKey(
        User, on_delete=models.CASCADE,
        related_name='reviews_received',
        limit_choices_to={'role': User.Role.SELLER}
    )
    buyer = models.ForeignKey(
        User, on_delete=models.CASCADE,
        related_name='reviews_given',
        limit_choices_to={'role': User.Role.BUYER}
    )
    rating = models.IntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    comment = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('seller', 'buyer')
        ordering = ['-created_at']

    def __str__(self):
        return f"Review for {self.seller.get_full_name} by {self.buyer.get_full_name}"

class Address(models.Model):
    """Stores a shipping address for a user. A user can have multiple addresses."""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='addresses')
    address_line_1 = models.CharField(max_length=255)
    address_line_2 = models.CharField(max_length=255, blank=True, null=True)
    city = models.CharField(max_length=100)
    state_province = models.CharField(max_length=100, verbose_name="State/Province")
    postal_code = models.CharField(max_length=20)
    country = models.CharField(max_length=100, default="Kenya")
    is_default = models.BooleanField(default=False)

    class Meta:
        verbose_name_plural = 'Addresses'
        ordering = ['-is_default']

    def __str__(self):
        return f"{self.address_line_1}, {self.city}, {self.country}"