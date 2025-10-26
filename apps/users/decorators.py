from django.shortcuts import redirect
from django.contrib import messages
from .models import SellerProfile

def seller_profile_required(view_func):
    """
    Decorator that checks if a user is a seller AND has completed their profile.
    If not, it redirects them to the profile setup page.
    """
    def _wrapped_view(request, *args, **kwargs):
        # 1. Check if user is authenticated and is a seller
        if not request.user.is_authenticated or request.user.role != 'SELLER':
            messages.error(request, "You do not have permission to access this page.")
            return redirect('homepage') 

        try:
            # 2. Check if their profile exists and is "complete"
            # We define "complete" as having a phone number.
            profile = request.user.seller_profile
            if not profile.phone_number:
                messages.warning(request, "Please complete your seller profile to access this page.")
                return redirect('seller_profile_setup')
        except SellerProfile.DoesNotExist:
            # 3. Handle rare case where profile object doesn't exist
            messages.error(request, "Please create your seller profile to continue.")
            return redirect('seller_profile_setup')
        
        # If all checks pass, show the view
        return view_func(request, *args, **kwargs)
    return _wrapped_view