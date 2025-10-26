from django import forms
from .models import User, Address, SellerProfile, UserProfile

class UserRegistrationForm(forms.ModelForm):
    """
    A form for new users to register.
    Crucially, it restricts the 'role' field to only Buyer or Seller.
    """
    password = forms.CharField(widget=forms.PasswordInput(attrs={'class': 'form-control'}))
    password_confirm = forms.CharField(widget=forms.PasswordInput(attrs={'class': 'form-control'}), label="Confirm Password")

    # Define the choices for the public-facing registration form
    ROLE_CHOICES = (
        (User.Role.BUYER, 'Register as a Buyer'),
        (User.Role.SELLER, 'Register as a Seller'),
    )
    # Explicitly define the role field to override the model's default
    role = forms.ChoiceField(
        choices=ROLE_CHOICES,
        widget=forms.Select(attrs={'class': 'form-select'}),
        label="I am a:"
    )

    class Meta:
        model = User
        fields = ['first_name', 'last_name', 'email', 'role']
        widgets = {
            'first_name': forms.TextInput(attrs={'class': 'form-control'}),
            'last_name': forms.TextInput(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
        }

    def clean_password_confirm(self):
        """Check that the two password entries match."""
        password = self.cleaned_data.get("password")
        password_confirm = self.cleaned_data.get("password_confirm")
        if password and password_confirm and password != password_confirm:
            raise forms.ValidationError("Passwords don't match")
        return password_confirm

    def save(self, commit=True):
        """Hash the password when saving the user."""
        user = super().save(commit=False)
        user.set_password(self.cleaned_data["password"])
        if commit:
            user.save()
        return user

class UserLoginForm(forms.Form):
    """A form for user login."""
    email = forms.EmailField(widget=forms.EmailInput(attrs={'class': 'form-control'}))
    password = forms.CharField(widget=forms.PasswordInput(attrs={'class': 'form-control'}))

class UserProfileUpdateForm(forms.ModelForm):
    """Form for updating a user's basic profile information."""
    class Meta:
        model = User
        fields = ['first_name', 'last_name', 'email']
        widgets = {
            'first_name': forms.TextInput(attrs={'class': 'form-control'}),
            'last_name': forms.TextInput(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
        }

class UserExtraProfileForm(forms.ModelForm):
    """Form for updating the extra profile details in UserProfile."""
    class Meta:
        model = UserProfile
        fields = ['phone_number', 'preferred_contact_method', 'profile_picture']
        widgets = {
            'phone_number': forms.TextInput(attrs={'class': 'form-control'}),
            'preferred_contact_method': forms.Select(attrs={'class': 'form-select'}),
            'profile_picture': forms.FileInput(attrs={'class': 'form-control'}),
        }

class AddressForm(forms.ModelForm):
    """Form for creating or updating a user's shipping address."""
    class Meta:
        model = Address
        exclude = ['user']
        widgets = {
            'address_line_1': forms.TextInput(attrs={'class': 'form-control'}),
            'address_line_2': forms.TextInput(attrs={'class': 'form-control'}),
            'city': forms.TextInput(attrs={'class': 'form-control'}),
            'state_province': forms.TextInput(attrs={'class': 'form-control'}),
            'postal_code': forms.TextInput(attrs={'class': 'form-control'}),
            'country': forms.TextInput(attrs={'class': 'form-control'}),
            'is_default': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }

class SellerProfileForm(forms.ModelForm):
    """Form for sellers to complete their detailed profile."""
    
    CONTACT_CHOICES = [
        ('Phone', 'Phone Call'), 
        ('WhatsApp', 'WhatsApp'), 
        ('Email', 'In-platform Email')
    ]
    PAYMENT_CHOICES = [
        ('COD', 'Cash on Delivery'), 
        ('M-PESA', 'M-Pesa'), 
        ('Bank', 'Bank Transfer')
    ]
    
    preferred_contact_method = forms.MultipleChoiceField(
        choices=CONTACT_CHOICES, 
        widget=forms.CheckboxSelectMultiple,
        required=True
    )
    accepted_payment_methods = forms.MultipleChoiceField(
        choices=PAYMENT_CHOICES, 
        widget=forms.CheckboxSelectMultiple,
        required=True
    )

    class Meta:
        model = SellerProfile
        exclude = ['user', 'is_verified']
        widgets = {
            'store_name': forms.TextInput(attrs={'class': 'form-control'}),
            'seller_type': forms.Select(attrs={'class': 'form-select'}),
            'contact_person': forms.TextInput(attrs={'class': 'form-control'}),
            'phone_number': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g., 2547... or 07...'}),
            'alternate_phone_number': forms.TextInput(attrs={'class': 'form-control'}),
            'city': forms.TextInput(attrs={'class': 'form-control'}),
            'business_registration_number': forms.TextInput(attrs={'class': 'form-control'}),
        }