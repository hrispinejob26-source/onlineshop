from django import forms
from apps.users.models import Address
from apps.products.models import Product, Category
from .models import Order, DiscountCoupon
from .models import ReturnRequest
from .models import Order, DiscountCoupon, ReturnRequest

class ReturnRequestForm(forms.ModelForm):
    """A form for users to submit a return request for an order item."""
    class Meta:
        model = ReturnRequest
        fields = ['reason', 'description']
        widgets = {
            'reason': forms.Select(attrs={'class': 'form-select'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Please provide details about the issue.'}),
        }

class CheckoutForm(forms.Form):
    """Form for handling the checkout process."""
    saved_address = forms.ModelChoiceField(
        queryset=Address.objects.none(),
        widget=forms.RadioSelect,
        required=False,
        empty_label=None,
        label="Select a saved address"
    )

    address_line_1 = forms.CharField(required=False)
    address_line_2 = forms.CharField(required=False)
    city = forms.CharField(required=False)
    state_province = forms.CharField(required=False, label="State/Province")
    postal_code = forms.CharField(required=False)

    def __init__(self, *args, **kwargs):
        user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)
        if user:
            self.fields['saved_address'].queryset = Address.objects.filter(user=user)

    def clean(self):
        cleaned_data = super().clean()
        saved_address = cleaned_data.get("saved_address")
        address_line_1 = cleaned_data.get("address_line_1")

        if not saved_address and not address_line_1:
            raise forms.ValidationError("You must select a saved address or enter a new one.")
        
        return cleaned_data

class OrderStatusUpdateForm(forms.ModelForm):
    """A simple form for sellers to update an order's status."""
    class Meta:
        model = Order
        fields = ['status']
        widgets = {
            'status': forms.Select(attrs={'class': 'form-select'}),
        }

class CouponForm(forms.ModelForm):
    """A form for sellers to create and edit their own coupons."""
    class Meta:
        model = DiscountCoupon
        exclude = ['seller', 'current_usage']
        widgets = {
            'code': forms.TextInput(attrs={'class': 'form-control'}),
            'discount_type': forms.Select(attrs={'class': 'form-select'}),
            'value': forms.NumberInput(attrs={'class': 'form-control'}),
            'min_purchase_amount': forms.NumberInput(attrs={'class': 'form-control'}),
            'applicable_products': forms.SelectMultiple(attrs={'class': 'form-select', 'size': '8'}),
            'applicable_categories': forms.SelectMultiple(attrs={'class': 'form-select', 'size': '5'}),
            'valid_from': forms.DateTimeInput(attrs={'class': 'form-control', 'type': 'datetime-local'}),
            'valid_to': forms.DateTimeInput(attrs={'class': 'form-control', 'type': 'datetime-local'}),
            'max_usage': forms.NumberInput(attrs={'class': 'form-control'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }

    def __init__(self, *args, **kwargs):
        seller = kwargs.pop('seller', None)
        super().__init__(*args, **kwargs)
        if seller:
            # Sellers can only apply coupons to their own products and categories
            self.fields['applicable_products'].queryset = Product.objects.filter(seller=seller)
            self.fields['applicable_categories'].queryset = Category.objects.filter(products__seller=seller).distinct()