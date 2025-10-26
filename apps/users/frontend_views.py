from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login, logout
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST

from .forms import (
    UserRegistrationForm, 
    UserLoginForm, 
    UserProfileUpdateForm, 
    AddressForm,
    UserExtraProfileForm,
    SellerProfileForm
)
from .models import User, Address, UserProfile, SellerProfile, SellerReview
from apps.orders.models import Order
from apps.products.models import Product

# --------------------------------------------------------------------------
# AUTHENTICATION VIEWS
# --------------------------------------------------------------------------

def register_view(request):
    """
    Handles the user registration page and form submission.
    Pre-selects the 'Seller' role if ?role=SELLER is in the URL.
    """
    if request.user.is_authenticated:
        return redirect('homepage')
        
    if request.method == 'POST':
        form = UserRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            # Log the user in immediately after registration
            login(request, user)
            messages.success(request, 'Registration successful. Welcome!')
            
            if user.role == 'SELLER':
                # Use the user's email prefix for a more unique default name.
                email_prefix = user.email.split('@')[0]
                store_name = f"{email_prefix}'s Store"
                SellerProfile.objects.create(user=user, store_name=store_name)
                return redirect('seller_profile_setup')
            return redirect('homepage')
    else:
        # Check if a role was passed in the URL (e.g., ?role=SELLER)
        initial_data = {}
        if request.GET.get('role') == 'SELLER':
            initial_data['role'] = User.Role.SELLER
        
        form = UserRegistrationForm(initial=initial_data)
        
    return render(request, 'pages/auth/register.html', {'form': form})

def login_view(request):
    """
    Handles the user login page and form submission.
    """
    if request.user.is_authenticated:
        return redirect('homepage')

    if request.method == 'POST':
        form = UserLoginForm(request.POST)
        if form.is_valid():
            email = form.cleaned_data.get('email')
            password = form.cleaned_data.get('password')
            user = authenticate(request, email=email, password=password)
            if user is not None:
                login(request, user)
                # Redirect to the page the user was trying to access, or homepage
                next_page = request.GET.get('next')
                return redirect(next_page) if next_page else redirect('homepage')
            else:
                messages.error(request, 'Invalid email or password.')
    else:
        form = UserLoginForm()
    return render(request, 'pages/auth/login.html', {'form': form})

def logout_view(request):
    """
    Logs the user out and redirects to the homepage.
    """
    logout(request)
    messages.info(request, 'You have been logged out.')
    return redirect('homepage')

# --------------------------------------------------------------------------
# BUYER ACCOUNT MANAGEMENT VIEWS
# --------------------------------------------------------------------------

@login_required
def account_dashboard_view(request):
    """
    View for the main user account dashboard, showing order history.
    """
    orders = Order.objects.filter(user=request.user).order_by('-created_at')
    context = {
        'orders': orders,
        'page_title': 'Order History'
    }
    return render(request, 'pages/account/dashboard.html', context)

@login_required
def account_addresses_view(request):
    """
    View for listing and managing saved shipping addresses.
    """
    addresses = Address.objects.filter(user=request.user)
    context = {
        'addresses': addresses,
        'page_title': 'My Addresses'
    }
    return render(request, 'pages/account/addresses.html', context)

@login_required
def add_address_view(request):
    """
    View for adding a new address to the user's account.
    """
    if request.method == 'POST':
        form = AddressForm(request.POST)
        if form.is_valid():
            address = form.save(commit=False)
            address.user = request.user
            address.save()
            messages.success(request, "Address added successfully.")
            return redirect('account_addresses')
    else:
        form = AddressForm()
    context = {'form': form, 'title': 'Add New Address'}
    return render(request, 'pages/account/address_form.html', context)

@login_required
def edit_address_view(request, address_id):
    """
    View for editing an existing shipping address.
    """
    address = get_object_or_404(Address, id=address_id, user=request.user)
    if request.method == 'POST':
        form = AddressForm(request.POST, instance=address)
        if form.is_valid():
            form.save()
            messages.success(request, "Address updated successfully.")
            return redirect('account_addresses')
    else:
        form = AddressForm(instance=address)
    context = {'form': form, 'title': 'Edit Address'}
    return render(request, 'pages/account/address_form.html', context)

@login_required
@require_POST # Ensure deletion can only happen via POST
def delete_address_view(request, address_id):
    """
    View to delete a shipping address.
    """
    address = get_object_or_404(Address, id=address_id, user=request.user)
    address.delete()
    messages.info(request, "Address deleted.")
    return redirect('account_addresses')

@login_required
def profile_settings_view(request):
    """
    View for updating the user's core info (User model) and extra
    profile info (UserProfile model).
    """
    profile, created = UserProfile.objects.get_or_create(user=request.user)
    
    if request.method == 'POST':
        user_form = UserProfileUpdateForm(request.POST, instance=request.user)
        profile_form = UserExtraProfileForm(request.POST, request.FILES, instance=profile)
        
        if user_form.is_valid() and profile_form.is_valid():
            user_form.save()
            profile_form.save()
            messages.success(request, 'Your profile has been updated successfully.')
            return redirect('profile_settings')
    else:
        user_form = UserProfileUpdateForm(instance=request.user)
        profile_form = UserExtraProfileForm(instance=profile)
    
    context = {
        'user_form': user_form,
        'profile_form': profile_form,
        'page_title': 'Profile Settings'
    }
    return render(request, 'pages/account/profile_settings.html', context)

# --------------------------------------------------------------------------
# SELLER-RELATED VIEWS
# --------------------------------------------------------------------------

@login_required
def seller_profile_setup_view(request):
    """View for new sellers to complete their profile."""
    if request.user.role != 'SELLER':
        return render(request, 'pages/misc/unauthorized.html')

    try:
        profile = request.user.seller_profile
    except SellerProfile.DoesNotExist:
        # Create a basic profile if it somehow wasn't created on registration
        email_prefix = request.user.email.split('@')[0]
        store_name = f"{email_prefix}'s Store"
        profile = SellerProfile.objects.create(user=request.user, store_name=store_name)
    
    if request.method == 'POST':
        form = SellerProfileForm(request.POST, instance=profile)
        if form.is_valid():
            form.save()
            messages.success(request, "Your profile has been saved. You can now add products.")
            return redirect('seller_dashboard')
    else:
        form = SellerProfileForm(instance=profile)
        
    return render(request, 'pages/seller/profile_setup.html', {'form': form})

@login_required
def become_a_seller_view(request):
    """
    Converts a 'BUYER' account to a 'SELLER' account
    and redirects to the seller profile setup.
    """
    user = request.user
    
    if user.role == 'SELLER':
        return redirect('seller_dashboard')

    if user.role == 'BUYER':
        user.role = User.Role.SELLER
        user.save()
        
        user_profile, _ = UserProfile.objects.get_or_create(user=user)
        
        email_prefix = user.email.split('@')[0]
        store_name = f"{email_prefix}'s Store"
        
        SellerProfile.objects.get_or_create(
            user=user, 
            defaults={
                'store_name': store_name,
                'phone_number': user_profile.phone_number 
            }
        )
        
        messages.success(request, "Your account has been converted to a Seller Account! Please complete your profile.")
        return redirect('seller_profile_setup')

    return redirect('homepage')

def seller_public_profile_view(request, user_id):
    """
    Displays a seller's public profile, including their active listings
    and reviews they have received.
    """
    seller = get_object_or_404(User, id=user_id, role=User.Role.SELLER)
    
    try:
        seller_profile = seller.seller_profile
    except SellerProfile.DoesNotExist:
        return redirect('homepage') 

    products = Product.objects.filter(seller=seller, status=Product.ProductStatus.ACTIVE)
    reviews = SellerReview.objects.filter(seller=seller).order_by('-created_at')

    context = {
        'seller': seller,
        'profile': seller_profile,
        'products': products,
        'reviews': reviews,
    }
    return render(request, 'pages/seller/public_profile.html', context)