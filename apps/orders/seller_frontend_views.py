from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.contrib import messages
from .models import Order, DiscountCoupon
from .forms import CouponForm
from apps.users.decorators import seller_profile_required

@login_required
@seller_profile_required
def seller_order_list_view(request):
    """
    View for a seller to see all orders containing their products.
    """
    # Get all orders that contain at least one product sold by the current seller
    orders = Order.objects.filter(
        items__product__seller=request.user
    ).distinct().order_by('-created_at')

    context = {
        'orders': orders,
        'page_title': 'View Orders'
    }
    return render(request, 'pages/seller/order_list.html', context)

@login_required
@seller_profile_required
def seller_coupon_list_view(request):
    """
    View for a seller to see a list of all their created coupons.
    """
    coupons = DiscountCoupon.objects.filter(seller=request.user)
    context = {
        'coupons': coupons, 
        'page_title': 'Manage Coupons'
    }
    return render(request, 'pages/seller/coupon_list.html', context)

@login_required
@seller_profile_required
def seller_add_coupon_view(request):
    """
    View for a seller to add a new coupon for their products.
    """
    if request.method == 'POST':
        form = CouponForm(request.POST, seller=request.user)
        if form.is_valid():
            coupon = form.save(commit=False)
            coupon.seller = request.user
            coupon.save()
            form.save_m2m()  # Saves the ManyToManyFields (e.g., applicable_products)
            messages.success(request, f"Coupon '{coupon.code}' created successfully.")
            return redirect('seller_coupon_list')
    else:
        form = CouponForm(seller=request.user)
    
    context = {
        'form': form, 
        'title': 'Create New Coupon'
    }
    return render(request, 'pages/seller/coupon_form.html', context)

@login_required
@seller_profile_required
def seller_edit_coupon_view(request, coupon_id):
    """
    View for a seller to edit one of their existing coupons.
    """
    coupon = get_object_or_404(DiscountCoupon, id=coupon_id, seller=request.user)
    if request.method == 'POST':
        form = CouponForm(request.POST, instance=coupon, seller=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, f"Coupon '{coupon.code}' updated successfully.")
            return redirect('seller_coupon_list')
    else:
        form = CouponForm(instance=coupon, seller=request.user)
        
    context = {
        'form': form, 
        'title': f'Edit Coupon {coupon.code}'
    }
    return render(request, 'pages/seller/coupon_form.html', context)

@login_required
@require_POST
@seller_profile_required
def seller_delete_coupon_view(request, coupon_id):
    """
    View for a seller to delete one of their coupons.
    """
    coupon = get_object_or_404(DiscountCoupon, id=coupon_id, seller=request.user)
    coupon_code = coupon.code
    coupon.delete()
    messages.info(request, f"Coupon '{coupon_code}' has been deleted.")
    return redirect('seller_coupon_list')