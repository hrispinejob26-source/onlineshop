from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.contrib import messages
from django.utils import timezone
from django.core.exceptions import PermissionDenied
from django.db.models import F
from django.http import HttpResponse, JsonResponse
from django.template.loader import render_to_string
from django.conf import settings

from .models import Cart, CartItem, ShippingRate, DiscountCoupon, Order, OrderItem
from .forms import CheckoutForm, OrderStatusUpdateForm, ReturnRequestForm
from .serializers import OrderSerializer
from .coupon_service import CouponService
from apps.products.models import Product, ProductVariant
from apps.core.models import Notification
from apps.users.models import UserProfile # <<< ADD THIS IMPORT

# --------------------------------------------------------------------------
# STANDARD DJANGO VIEWS (PAGE LOADS & REDIRECTS)
# --------------------------------------------------------------------------

@login_required
def cart_detail(request):
    """
    Displays the contents of the user's shopping cart.
    """
    cart, _ = Cart.objects.get_or_create(user=request.user)
    return render(request, 'pages/cart/detail.html', {'cart': cart})

@login_required
def checkout_view(request):
    """
    Handles the multi-step checkout process.
    First, it validates that the user's profile is complete.
    """
    cart, _ = Cart.objects.get_or_create(user=request.user)
    if not cart.items.exists():
        messages.warning(request, "Your cart is empty. Please add items before checking out.")
        return redirect('cart_detail')

    # --- THIS IS THE FIX ---
    # 1. Get the user's profile
    profile, created = UserProfile.objects.get_or_create(user=request.user)
    
    # 2. Check if the phone number is missing
    if not profile.phone_number:
        messages.error(request, "Please complete your profile (including your phone number) before you can check out.")
        return redirect('profile_settings')
    # --- END FIX ---

    shipping_rates = ShippingRate.objects.filter(is_active=True)
    
    if request.method == 'POST':
        form = CheckoutForm(request.POST, user=request.user)
        if form.is_valid():
            order_data = {}
            if form.cleaned_data.get('saved_address'):
                order_data['address_id'] = form.cleaned_data['saved_address'].id
            else:
                order_data['shipping_address'] = (
                    f"{form.cleaned_data['address_line_1']}, "
                    f"{form.cleaned_data.get('address_line_2', '')}, "
                    f"{form.cleaned_data['city']}, {form.cleaned_data['postal_code']}"
                )
            
            serializer = OrderSerializer(data=order_data, context={'user': request.user})
            if serializer.is_valid():
                order = serializer.save()
                return redirect('order_confirmation', order_id=order.order_id)
            else:
                error_message = next(iter(serializer.errors.values()))[0]
                messages.error(request, f"Could not place order: {error_message}")
    else:
        form = CheckoutForm(user=request.user)

    context = { 'cart': cart, 'form': form, 'shipping_rates': shipping_rates }
    return render(request, 'pages/checkout/checkout.html', context)

@login_required
@require_POST
def select_shipping_view(request):
    """
    Handles the form submission for selecting a shipping rate on the checkout page.
    """
    cart, _ = Cart.objects.get_or_create(user=request.user)
    shipping_id = request.POST.get('shipping_rate')
    try:
        rate = ShippingRate.objects.get(id=shipping_id, is_active=True)
        cart.shipping_rate = rate
        cart.save()
    except ShippingRate.DoesNotExist:
        messages.error(request, "Invalid shipping option selected.")
    return redirect('checkout')

@login_required
def order_detail_view(request, order_id):
    """
    Displays the details of a single order for both the buyer and any relevant sellers.
    Also provides the form for return requests.
    """
    order = get_object_or_404(Order, order_id=order_id)
    
    is_buyer = (request.user == order.user)
    is_seller = order.items.filter(product__seller=request.user).exists()
    
    if not is_buyer and not is_seller:
        raise PermissionDenied("You do not have permission to view this order.")

    status_update_form, seller_items = None, None
    if is_seller:
        seller_items = order.items.filter(product__seller=request.user)
        status_update_form = OrderStatusUpdateForm(instance=order)
    
    return_form = ReturnRequestForm()
    
    context = {
        'order': order, 
        'seller_items': seller_items, 
        'status_update_form': status_update_form,
        'return_form': return_form,
    }
    return render(request, 'pages/orders/detail.html', context)

@login_required
@require_POST
def update_order_status_view(request, order_id):
    """
    Handles the POST request from a seller to update an order's status,
    enforcing a logical state machine for transitions.
    """
    order = get_object_or_404(Order, order_id=order_id)
    
    if not order.items.filter(product__seller=request.user).exists():
        raise PermissionDenied("You do not have permission to update this order.")

    form = OrderStatusUpdateForm(request.POST, instance=order)
    if form.is_valid():
        new_status = form.cleaned_data['status']
        current_status = order.status
        allowed_transitions = {'PROCESSING': ['SHIPPED'], 'SHIPPED': ['DELIVERED']}
        if current_status in allowed_transitions and new_status not in allowed_transitions[current_status]:
            messages.error(request, f"Invalid status change from '{order.get_status_display()}' to '{dict(Order.OrderStatus.choices)[new_status]}'.")
        else:
            form.save()
            messages.success(request, f"Order #{order.order_id} status updated.")
    else:
        messages.error(request, "There was an error updating the status.")
        
    return redirect('order_detail', order_id=order.order_id)

@login_required
@require_POST
def request_return_view(request, item_id):
    """
    Handles the submission of a return request for a specific order item.
    """
    order_item = get_object_or_404(OrderItem, id=item_id, order__user=request.user)

    if order_item.order.status != Order.OrderStatus.DELIVERED:
        messages.error(request, "You can only request returns for delivered orders.")
        return redirect('order_detail', order_id=order_item.order.order_id)
    if hasattr(order_item, 'return_request'):
        messages.error(request, "A return request for this item already exists.")
        return redirect('order_detail', order_id=order_item.order.order_id)

    form = ReturnRequestForm(request.POST)
    if form.is_valid():
        return_request = form.save(commit=False)
        return_request.order_item = order_item
        return_request.user = request.user
        return_request.save()
        messages.success(request, "Your return request has been submitted successfully.")
    else:
        messages.error(request, "There was an error with your request. Please check the form.")
    return redirect('order_detail', order_id=order_item.order.order_id)

@login_required
def order_confirmation_view(request, order_id):
    """
    Displays payment options after an order has been placed.
    """
    order = get_object_or_404(Order, order_id=order_id, user=request.user)
    stripe_publishable_key = getattr(settings, 'STRIPE_PUBLISHABLE_KEY', '')
    context = {'order': order, 'stripe_publishable_key': stripe_publishable_key}
    return render(request, 'pages/orders/confirmation.html', context)

@login_required
@require_POST
def confirm_pay_on_delivery_view(request, order_id):
    """
    Handles the confirmation for a 'Pay on Delivery' order.
    """
    order = get_object_or_404(Order, order_id=order_id, user=request.user)
    if order.status != Order.OrderStatus.PENDING:
        messages.error(request, "This order can no longer be modified.")
        return redirect('order_detail', order_id=order.order_id)
        
    order.payment_method = Order.PaymentMethod.PAY_ON_DELIVERY
    order.status = Order.OrderStatus.PROCESSING
    order.save()
    messages.success(request, f"Your 'Pay on Delivery' order #{order.order_id} has been confirmed.")
    return redirect('account_dashboard')

def payment_success_view(request):
    """Page displayed after a successful online payment."""
    messages.success(request, "Your payment was successful. Your order is now being processed.")
    return redirect('account_dashboard')

def payment_cancelled_view(request):
    """Page displayed after a cancelled online payment."""
    messages.warning(request, "Your payment was cancelled or failed. You can try again.")
    return redirect('account_dashboard')

# --------------------------------------------------------------------------
# HTMX-SPECIFIC VIEWS
# --------------------------------------------------------------------------

@login_required
@require_POST
def htmx_add_to_cart_view(request):
    """
    HTMX view to add an item to the cart.
    Includes robust server-side stock validation.
    """
    cart, _ = Cart.objects.get_or_create(user=request.user)
    product_id = request.POST.get('product_id')
    variant_id = request.POST.get('variant_id')
    
    try:
        quantity = int(request.POST.get('quantity', 1))
        if quantity < 1: raise ValueError()
    except ValueError:
        message, message_tag = "Invalid quantity.", "danger"
        response = HttpResponse()
        response['HX-Trigger'] = f'{{"showMessage": {{"message": "{message}", "tag": "{message_tag}"}}}}'
        return response

    product = get_object_or_404(Product, id=product_id)
    message, message_tag = "", ""
    variant = None

    if product.seller == request.user:
        message, message_tag = "You cannot purchase your own product.", "danger"
    elif product.variants.exists() and not variant_id:
        message, message_tag = "Please select a product option.", "warning"
    else:
        target_inventory = None
        if variant_id:
            variant = get_object_or_404(ProductVariant, id=variant_id, product=product)
            target_inventory = variant
        else:
            target_inventory = product # For simple products

        # Server-side stock validation
        if target_inventory.stock_quantity < quantity:
            message, message_tag = f"Not enough stock. Only {target_inventory.stock_quantity} available.", "danger"
        else:
            cart_item, created = CartItem.objects.get_or_create(
                cart=cart, product=product, variant=variant,
                defaults={'quantity': quantity}
            )
            if not created:
                if target_inventory.stock_quantity < (cart_item.quantity + quantity):
                    message, message_tag = f"Cannot add. Only {target_inventory.stock_quantity} total available in stock.", "danger"
                else:
                    cart_item.quantity += quantity
                    cart_item.save()
                    message, message_tag = f"Added '{product.name}' to cart.", "success"
            else:
                 message, message_tag = f"Added '{product.name}' to cart.", "success"
    
    cart = Cart.objects.get(user=request.user)
    unread_notifications_count = Notification.objects.filter(user=request.user, is_read=False).count()
    context = {
        'cart_item_count': cart.items.count(),
        'unread_notifications_count': unread_notifications_count,
        'in_cart': True,
        'product': product,
    }
    html = render_to_string('pages/partials/htmx_add_to_cart_response.html', context)
    response = HttpResponse(html)
    response['HX-Trigger'] = f'{{"showMessage": {{"message": "{message}", "tag": "{message_tag}"}}}}'
    return response

@login_required
@require_POST
def htmx_apply_coupon_view(request):
    """
    HTMX-powered view to apply a coupon using the CouponService.
    """
    cart, _ = Cart.objects.get_or_create(user=request.user)
    code = request.POST.get('code', '').strip()
    message, message_tag = "", ""

    if not code:
        cart.coupon = None; cart.save()
        message, message_tag = "Coupon removed.", "info"
    else:
        try:
            coupon = DiscountCoupon.objects.get(code__iexact=code)
            service = CouponService(coupon=coupon, cart=cart)
            if service.is_valid():
                cart.coupon = coupon; cart.save()
                message, message_tag = f"Coupon '{code}' applied.", "success"
            else:
                cart.coupon = None; cart.save()
                message, message_tag = "This coupon is not valid for your cart.", "danger"
        except DiscountCoupon.DoesNotExist:
            cart.coupon = None; cart.save()
            message, message_tag = "Coupon code not found.", "danger"

    cart = Cart.objects.prefetch_related(
        'items__product', 'items__variant__attributes', 'coupon', 'shipping_rate'
    ).get(id=cart.id)
    
    html = render_to_string('pages/partials/order_summary.html', {'cart': cart})
    response = HttpResponse(html)
    response['HX-Trigger'] = f'{{"showMessage": {{"message": "{message}", "tag": "{message_tag}"}}}}'
    return response

# --------------------------------------------------------------------------
# API VIEWS FOR JAVASCRIPT
# --------------------------------------------------------------------------

@login_required
@require_POST
def api_update_cart_item(request, item_id):
    """
    An API-style view that updates a cart item quantity or removes it,
    and returns JSON data. Now with stock validation.
    """
    cart_item = get_object_or_404(CartItem, id=item_id, cart__user=request.user)
    action = request.POST.get('action')
    item_removed = False
    error_message = None

    # 1. Determine which item holds the stock
    target_inventory = cart_item.variant if cart_item.variant else cart_item.product

    # 2. Process the action
    if action == 'increase':
        if cart_item.quantity < target_inventory.stock_quantity:
            cart_item.quantity += 1
            cart_item.save()
        else:
            error_message = f"Stock limit of {target_inventory.stock_quantity} reached."
            
    elif action == 'decrease':
        if cart_item.quantity > 1:
            cart_item.quantity -= 1
            cart_item.save()
    elif action == 'remove':
        cart_item.delete()
        item_removed = True

    # 3. Get fresh cart data
    cart = Cart.objects.get(user=request.user)
    
    # 4. Prepare JSON response
    data = {
        'quantity': 0 if item_removed else cart_item.quantity,
        'item_subtotal': "0.00" if item_removed else f"{cart_item.sub_total:.2f}",
        'cart_subtotal': f"{cart.sub_total:.2f}",
        'cart_grand_total': f"{cart.grand_total:.2f}",
        'removed': item_removed,
        'cart_item_count': cart.items.count()
    }
    if error_message:
        data['error'] = error_message

    return JsonResponse(data)