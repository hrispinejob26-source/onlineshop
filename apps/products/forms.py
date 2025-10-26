from django import forms
from .models import Product, ProductImage, ProductReview, ProductQuestion, Wishlist

class ProductForm(forms.ModelForm):
    """
    A form for sellers to create and edit their products.
    """
    class Meta:
        model = Product
        fields = [
            'name', 'category', 'description', 'price', 'image', 'stock_quantity',
            'condition', 'is_negotiable', 'county', 'town', 'delivery_details'
        ]
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'category': forms.Select(attrs={'class': 'form-select'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 5}),
            'price': forms.NumberInput(attrs={'class': 'form-control'}),
            'image': forms.FileInput(attrs={'class': 'form-control'}),
            'stock_quantity': forms.NumberInput(attrs={'class': 'form-control'}),
            'condition': forms.Select(attrs={'class': 'form-select'}),
            'is_negotiable': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'county': forms.TextInput(attrs={'class': 'form-control'}),
            'town': forms.TextInput(attrs={'class': 'form-control'}),
            'delivery_details': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }
        help_texts = {
            'stock_quantity': "Only for products without variants (e.g., a book). Manage variant stock in the 'Manage Product' section."
        }

# Formset for handling multiple image uploads
ProductImageFormSet = forms.inlineformset_factory(
    Product,          # Parent model
    ProductImage,     # Child model
    fields=('image',),
    widgets={'image': forms.FileInput(attrs={'class': 'form-control mb-2'})},
    extra=3,          # Show 3 empty forms
    max_num=8,        # Allow max 8 images
    can_delete=True
)

class ProductReviewForm(forms.ModelForm):
    """A form for users to submit a product review."""
    class Meta:
        model = ProductReview
        fields = ['rating', 'comment']
        widgets = {
            'rating': forms.Select(attrs={'class': 'form-select'}),
            'comment': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }

class ProductQuestionForm(forms.ModelForm):
    """A form for users to ask a question about a product."""
    class Meta:
        model = ProductQuestion
        fields = ['text']
        widgets = {
            'text': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Ask your question here...'}),
        }
        labels = {
            'text': 'Your Question'
        }

class WishlistForm(forms.ModelForm):
    """A simple form for creating a new wishlist."""
    class Meta:
        model = Wishlist
        fields = ['name']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'New wishlist name...'})
        }