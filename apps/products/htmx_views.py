from django.shortcuts import render, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.http import HttpResponse
from django.template.loader import render_to_string
from django.db.models import Q
from .models import Wishlist, Product, ProductComparison, ProductVariant, StockNotificationSubscription, Category
from .forms import WishlistForm

# --------------------------------------------------------------------------
# WISHLIST VIEWS
# --------------------------------------------------------------------------

@login_required
def htmx_get_wishlist_options(request, product_id):
    """
    GET request.
    Fetches all of the user's wishlists and returns a partial
    template with a list of them, to be displayed in a modal.
    """
    product = get_object_or_404(Product, id=product_id)
    wishlists = Wishlist.objects.filter(user=request.user)
    form = WishlistForm()
    
    context = {
        'product': product,
        'wishlists': wishlists,
        'form': form
    }
    return render(request, 'pages/partials/wishlist_selection.html', context)

@login_required
@require_POST
def htmx_add_to_wishlist(request, product_id, wishlist_id):
    """
    POST request.
    Adds a specific product to a specific wishlist, checking for duplicates.
    """
    product = get_object_or_404(Product, id=product_id)
    wishlist = get_object_or_404(Wishlist, id=wishlist_id, user=request.user)
    
    if wishlist.products.filter(id=product.id).exists():
        message = f"Product is already in '{wishlist.name}'."
        message_tag = "info"
    else:
        wishlist.products.add(product)
        message = f"Added to '{wishlist.name}'."
        message_tag = "success"
    
    response = HttpResponse()
    response['HX-Trigger'] = f'{{"showMessage": {{"message": "{message}", "tag": "{message_tag}"}}}}'
    return response

@login_required
@require_POST
def htmx_create_wishlist(request):
    """
    HTMX view to create a new wishlist from the main wishlist page.
    Returns the updated list of wishlists.
    """
    form = WishlistForm(request.POST)
    if form.is_valid():
        try:
            wishlist = form.save(commit=False)
            wishlist.user = request.user
            wishlist.save()
        except Exception:
            pass # Fails silently if list name already exists
    
    wishlists = Wishlist.objects.filter(user=request.user)
    return render(request, 'pages/partials/wishlist_list.html', {'wishlists': wishlists})

@login_required
@require_POST
def htmx_create_wishlist_from_modal(request):
    """
    HTMX view to create a new wishlist from the modal.
    On success, it *also adds the product* and sends a toast.
    """
    form = WishlistForm(request.POST)
    product_id = request.POST.get('product_id')
    
    message, message_tag = "", ""
    
    if form.is_valid():
        try:
            wishlist = form.save(commit=False)
            wishlist.user = request.user
            wishlist.save()
            
            if product_id:
                product = get_object_or_404(Product, id=product_id)
                wishlist.products.add(product)
                message = f"Created list '{wishlist.name}' and added product."
            else:
                message = f"Created list '{wishlist.name}'."
            
            message_tag = "success"
        except Exception:
            message = "A list with this name already exists."
            message_tag = "danger"
    else:
        message = "Please enter a valid name."
        message_tag = "danger"

    response = HttpResponse()
    response['HX-Trigger'] = f'{{"showMessage": {{"message": "{message}", "tag": "{message_tag}"}}, "closeModal": true}}'
    return response

@login_required
@require_POST
def htmx_delete_wishlist_item(request, wishlist_id, product_id):
    """
    HTMX view to remove an item from a wishlist.
    Returns the updated list of items for that specific wishlist.
    """
    wishlist = get_object_or_404(Wishlist, id=wishlist_id, user=request.user)
    product = get_object_or_404(Product, id=product_id)
    wishlist.products.remove(product)
    
    return render(request, 'pages/partials/wishlist_items.html', {'wishlist': wishlist})

# --------------------------------------------------------------------------
# PRODUCT COMPARISON VIEWS
# --------------------------------------------------------------------------

@login_required
def htmx_get_compare_link(request):
    """
    GET request.
    Returns the navbar compare link partial, updated with the current count.
    """
    return render(request, 'partials/navbar_compare.html')

@login_required
@require_POST
def htmx_add_to_compare(request):
    """
    HTMX view to add a product to the user's comparison list.
    """
    product_id = request.POST.get('product_id')
    product = get_object_or_404(Product, id=product_id)
    compare_list, _ = ProductComparison.objects.get_or_create(user=request.user)
    
    message, message_tag = "", ""
    
    if compare_list.products.count() >= 4:
        message, message_tag = "You can only compare up to 4 products.", "warning"
    elif compare_list.products.filter(id=product.id).exists():
        message, message_tag = "Product already in compare list.", "info"
    else:
        compare_list.products.add(product)
        message, message_tag = "Product added to compare list.", "success"

    new_count = compare_list.products.count()

    response = HttpResponse()
    response['HX-Trigger'] = f'{{"showMessage": {{"message": "{message}", "tag": "{message_tag}"}}, "updateCompareCount": "{new_count}"}}'
    return response

@login_required
@require_POST
def htmx_remove_from_compare(request, product_id):
    """
    HTMX view to remove a single product from the comparison list.
    """
    product = get_object_or_404(Product, id=product_id)
    compare_list, _ = ProductComparison.objects.get_or_create(user=request.user)
    compare_list.products.remove(product)
    
    new_count = compare_list.products.count()
    
    html = render_to_string(
        'pages/partials/comparison_table.html', 
        {'compare_list': compare_list}, 
        request=request
    )
    
    response = HttpResponse(html)
    response['HX-Trigger'] = f'{{"updateCompareCount": "{new_count}", "showMessage": {{"message": "Product removed from list.", "tag": "info"}}}}'
    return response

@login_required
@require_POST
def htmx_clear_compare(request):
    """
    HTMX view to remove all products from the comparison list.
    """
    compare_list, _ = ProductComparison.objects.get_or_create(user=request.user)
    compare_list.products.clear()
    
    html = render_to_string(
        'pages/partials/comparison_table.html', 
        {'compare_list': compare_list}, 
        request=request
    )
    
    response = HttpResponse(html)
    response['HX-Trigger'] = f'{{"updateCompareCount": "0", "showMessage": {{"message": "Comparison list cleared.", "tag": "success"}}}}'
    return response

# --------------------------------------------------------------------------
# LIVE SEARCH VIEW
# --------------------------------------------------------------------------

def htmx_search_products(request):
    """
    GET request.
    Searches for products based on the 'search' query parameter.
    Returns a partial HTML template with the top 5 results.
    """
    search_query = request.GET.get('search', '')
    
    if len(search_query) < 2:
        return HttpResponse()

    products = Product.objects.filter(
        status=Product.ProductStatus.ACTIVE,
        name__icontains=search_query
    ).select_related('category')[:5]
    
    return render(request, 'pages/partials/search_results.html', {'products': products})

# --------------------------------------------------------------------------
# STOCK NOTIFICATION VIEW
# --------------------------------------------------------------------------

@login_required
@require_POST
def htmx_subscribe_stock(request):
    """
    HTMX view for a user to subscribe to back-in-stock notifications.
    """
    product_id = request.POST.get('product_id')
    variant_id = request.POST.get('variant_id')
    
    product = get_object_or_404(Product, id=product_id)
    variant = None
    if variant_id:
        variant = get_object_or_404(ProductVariant, id=variant_id)

    subscription, created = StockNotificationSubscription.objects.get_or_create(
        user=request.user, 
        product=product, 
        variant=variant,
        defaults={'is_active': True}
    )
    
    if not created and subscription.is_active:
        message = "You are already subscribed to this item."
        message_tag = "info"
    else:
        subscription.is_active = True
        subscription.save()
        message = "Success! We will notify you when this item is back in stock."
        message_tag = "success"

    response = HttpResponse()
    response['HX-Trigger'] = f'{{"showMessage": {{"message": "{message}", "tag": "{message_tag}"}}}}'
    return response

# --------------------------------------------------------------------------
# CATEGORY PRODUCT GRID VIEW (for dynamic homepage)
# --------------------------------------------------------------------------


def htmx_get_products_by_category(request, slug):
    """
    GET request.
    Fetches all products for a specific category and returns
    a partial template containing just the product grid.
    """
    category = get_object_or_404(Category, slug=slug)
    products = Product.objects.filter(
        status=Product.ProductStatus.ACTIVE,
        category=category
    )
    
    context = {
        'products': products,
        'category_name': category.name
    }
    return render(request, 'pages/partials/product_grid.html', context)