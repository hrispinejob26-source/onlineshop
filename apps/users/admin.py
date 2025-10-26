from django.contrib import admin, messages
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.db.models import Sum
from .models import User, UserProfile, SellerProfile, SellerReview
from apps.orders.models import Order

class UserProfileInline(admin.StackedInline):
    model = UserProfile
    can_delete = False
    verbose_name_plural = 'User Profiles'

class SellerProfileInline(admin.StackedInline):
    model = SellerProfile
    can_delete = False
    verbose_name_plural = 'Seller Profiles'

@admin.register(User)
class UserAdmin(BaseUserAdmin):
    """
    Custom User admin to manage users, roles, profiles, seller verification,
    and display a Customer 360° dashboard.
    """
    # Use our custom template for the user edit page
    change_form_template = 'admin/users/user/change_form.html'

    ordering = ['email']
    list_display = ['email', 'first_name', 'last_name', 'role', 'is_staff', 'is_active']
    list_filter = ['role', 'is_staff', 'is_superuser', 'is_active', 'groups']
    search_fields = ['email', 'first_name', 'last_name']
    
    fieldsets = (
        (None, {'fields': ('email', 'password')}),
        ('Personal info', {'fields': ('first_name', 'last_name')}),
        ('Permissions', {'fields': ('is_active', 'is_staff', 'is_superuser', 'role', 'groups', 'user_permissions')}),
        ('Important dates', {'fields': ('last_login', 'date_joined')}),
    )
    
    inlines = (UserProfileInline, SellerProfileInline)
    actions = ['verify_sellers']

    def verify_sellers(self, request, queryset):
        """Action to verify selected seller accounts."""
        sellers_to_verify = queryset.filter(role=User.Role.SELLER, seller_profile__isnull=False)
        updated_count = 0
        for seller in sellers_to_verify:
            seller.seller_profile.is_verified = True
            seller.seller_profile.save()
            updated_count += 1
        
        if updated_count > 0:
            self.message_user(request, f'{updated_count} seller accounts were successfully verified.', messages.SUCCESS)
        else:
            self.message_user(request, 'No sellers were selected or they were already verified.', messages.WARNING)
    verify_sellers.short_description = "Verify selected seller accounts"

    def change_view(self, request, object_id, form_url='', extra_context=None):
        """
        Override the default change view to add customer analytics.
        """
        user = self.get_object(request, object_id)
        extra_context = extra_context or {}
        
        # Calculate analytics only for users with the 'BUYER' role
        if user and user.role == User.Role.BUYER:
            orders = Order.objects.filter(user=user)
            total_spent = orders.aggregate(total=Sum('final_price'))['total'] or 0
            total_orders = orders.count()
            last_order = orders.order_by('-created_at').first()
            recent_orders = orders.order_by('-created_at')[:5]
            
            extra_context['customer_analytics'] = {
                'total_spent': total_spent,
                'total_orders': total_orders,
                'last_order_date': last_order.created_at if last_order else None,
                'recent_orders': recent_orders,
            }

        return super().change_view(
            request, object_id, form_url, extra_context=extra_context,
        )

    def get_queryset(self, request):
        """Filters the queryset so Admins cannot see/edit Superadmins."""
        qs = super().get_queryset(request)
        if request.user.is_superuser or request.user.role == User.Role.SUPERADMIN:
            return qs
        if request.user.role == User.Role.ADMIN:
            return qs.exclude(is_superuser=True).exclude(role=User.Role.SUPERADMIN)
        return qs.none()
    
    def has_change_permission(self, request, obj=None):
        """Prevents Admins from editing Superadmins."""
        if not obj:
            return True # Allow access to the list view
        if request.user.role == User.Role.ADMIN and (obj.is_superuser or obj.role == User.Role.SUPERADMIN):
            return False
        return super().has_change_permission(request, obj)
    
    def get_form(self, request, obj=None, **kwargs):
        """Customizes the admin form to restrict Admins from promoting users to Superadmin."""
        form = super().get_form(request, obj, **kwargs)
        if not (request.user.is_superuser or request.user.role == User.Role.SUPERADMIN):
            if 'role' in form.base_fields:
                choices = [choice for choice in User.Role.choices if choice[0] != User.Role.SUPERADMIN]
                form.base_fields['role'].choices = choices
        return form

# Register the SellerReview model so it can be managed in the admin
@admin.register(SellerReview)
class SellerReviewAdmin(admin.ModelAdmin):
    list_display = ('seller', 'buyer', 'rating', 'created_at')
    search_fields = ('seller__email', 'buyer__email')
    autocomplete_fields = ('seller', 'buyer')