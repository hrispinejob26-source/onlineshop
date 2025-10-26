from django.utils import timezone
from decimal import Decimal
from .models import CouponUsage

class CouponService:
    """
    A service to encapsulate all coupon validation and calculation logic.
    """

    def __init__(self, coupon, cart):
        self.coupon = coupon
        self.cart = cart
        self.user = cart.user

    def is_valid(self):
        """
        Runs all validation checks to determine if a coupon is valid for the current cart and user.
        """
        return (
            self.coupon and
            self.coupon.is_active and
            not self._is_expired() and
            not self._is_used_up() and
            not self._has_user_already_used() and # The new check
            self._meets_min_purchase() and
            self._applies_to_cart_contents()
        )

    def _is_expired(self):
        """Checks if the coupon is within its valid date range."""
        now = timezone.now()
        return not (self.coupon.valid_from <= now <= self.coupon.valid_to)

    def _is_used_up(self):
        """Checks if the coupon's global usage limit has been reached."""
        return self.coupon.current_usage >= self.coupon.max_usage

    def _has_user_already_used(self):
        """Checks if the current user has already redeemed this specific coupon."""
        if not self.user or not self.user.is_authenticated:
            return False # Cannot check for anonymous users
        return CouponUsage.objects.filter(user=self.user, coupon=self.coupon).exists()

    def _meets_min_purchase(self):
        """Checks if the cart subtotal meets the coupon's minimum spend requirement."""
        return self.cart.sub_total >= self.coupon.min_purchase_amount

    def _applies_to_cart_contents(self):
        """Checks if the coupon is applicable to any items currently in the cart."""
        # If the coupon is not targeted, it applies to everything.
        if not self.coupon.applicable_products.exists() and not self.coupon.applicable_categories.exists():
            return True

        # Check if any item in the cart matches the coupon's targets.
        for item in self.cart.items.all():
            if self.coupon.applicable_products.filter(id=item.product.id).exists():
                return True
            if item.product.category and self.coupon.applicable_categories.filter(id=item.product.category.id).exists():
                return True
        return False

    def get_discount_amount(self):
        """
        Calculates the final discount amount after validation.
        """
        if not self.is_valid():
            return Decimal('0.00')

        if self.coupon.discount_type == self.coupon.DiscountType.FREE_SHIPPING:
            return self.cart.shipping_cost

        # Calculate the subtotal of ONLY the items the coupon applies to
        applicable_subtotal = self._get_applicable_subtotal()

        if self.coupon.discount_type == self.coupon.DiscountType.PERCENTAGE:
            discount = (applicable_subtotal * self.coupon.value) / Decimal('100')
            return discount.quantize(Decimal('0.01'))
        elif self.coupon.discount_type == self.coupon.DiscountType.FIXED:
            return min(self.coupon.value, applicable_subtotal)
        
        return Decimal('0.00')

    def _get_applicable_subtotal(self):
        """Helper to get the subtotal of only the items the coupon can be applied to."""
        # If not targeted, the subtotal is the entire cart's subtotal.
        if not self.coupon.applicable_products.exists() and not self.coupon.applicable_categories.exists():
            return self.cart.sub_total

        applicable_total = Decimal('0.00')
        for item in self.cart.items.all():
            if (self.coupon.applicable_products.filter(id=item.product.id).exists() or
                (item.product.category and self.coupon.applicable_categories.filter(id=item.product.category.id).exists())):
                applicable_total += item.sub_total
        return applicable_total