from django.db.models.signals import post_save
from django.dispatch import receiver
from .models import ActivityLog
from apps.users.models import SellerProfile
from apps.products.models import Product

@receiver(post_save, sender=SellerProfile)
def log_seller_verification(sender, instance, created, **kwargs):
    """
    Log when a seller's 'is_verified' status is changed to True.
    """
    # We only care about updates, not new profile creations.
    if not created and instance.is_verified:
        # Check if 'is_verified' was one of the fields that actually changed.
        if 'is_verified' in instance.get_dirty_fields():
            ActivityLog.objects.create(
                # Actor is None because this is triggered by an admin action
                # where the request object isn't easily available.
                actor=None, 
                action_type=ActivityLog.ActionType.SELLER_VERIFIED,
                details=f"Seller '{instance.user.email}' was verified."
            )

@receiver(post_save, sender=Product)
def log_product_status_change(sender, instance, created, **kwargs):
    """
    Log when a product's status is changed to Approved or Rejected.
    """
    if not created:
        # Check if 'status' was one of the fields that actually changed.
        if 'status' in instance.get_dirty_fields():
            if instance.status == Product.ProductStatus.ACTIVE:
                ActivityLog.objects.create(
                    action_type=ActivityLog.ActionType.PRODUCT_APPROVED,
                    details=f"Product '{instance.name}' (ID: {instance.id}) was approved."
                )
            elif instance.status == Product.ProductStatus.REJECTED:
                ActivityLog.objects.create(
                    action_type=ActivityLog.ActionType.PRODUCT_REJECTED,
                    details=f"Product '{instance.name}' (ID: {instance.id}) was rejected."
                )