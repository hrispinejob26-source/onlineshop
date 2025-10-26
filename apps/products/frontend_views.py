from django.shortcuts import render, redirect, get_object_or_404
from django.db.models import Q, Case, When
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.contrib import messages
from django.http import HttpResponse
from django.template.loader import render_to_string

from .models import Product, Category, ProductReview, ProductQuestion, Wishlist, ProductRecommendation, ProductComparison
from .forms import ProductReviewForm, ProductQuestionForm, WishlistForm
from apps.orders.models import Cart

def homepage(request):
    """
    View for the homepage.
    Handles both the main page load and HTMX requests for category filtering.
    """
    categories = Category.objects.filter(parent__isnull=True).order_by('name')
    
    category_slug = request.GET.get('category')
    is_filtered = False
    
    if category_slug:
        # A category is selected. Get products for that category.
        category = get_object_or_404(Category, slug=category_slug)
        products = Product.objects.filter(status=Product.ProductStatus.ACTIVE, category=category)
        is_filtered = True
        current_category = category_slug
    else:
        # No category selected. Show newest arrivals.
        products = Product.objects.filter(status=Product.ProductStatus.ACTIVE).order_by('-created_at')[:8]
        current_category = 'all'

    # Featured products (only show on the main "all" page)
    featured_product_groups = []
    if not is_filtered:
        try:
            featured_category = Category.objects.get(slug='electronics')
            featured_products = Product.objects.filter(status=Product.ProductStatus.ACTIVE, category=featured_category)[:8]
        except Category.DoesNotExist:
            featured_products = []
        featured_product_groups = [featured_products[i:i + 4] for i in range(0, len(featured_products), 4)]
    
    # Recently viewed products (only show on the main "all" page)
    recently_viewed_products = []
    if not is_filtered:
        recently_viewed_ids = request.session.get('recently_viewed', [])
        if recently_viewed_ids:
            products_query = Product.objects.filter(pk__in=recently_viewed_ids, status=Product.ProductStatus.ACTIVE)
            preserved_order = Case(*[When(pk=pk, then=pos) for pos, pk in enumerate(recently_viewed_ids)])
            recently_viewed_products = products_query.order_by(preserved_order)

    context = {
        'products': products,
        'categories': categories,
        'featured_product_groups': featured_product_groups,
        'recently_viewed_products': recently_viewed_products,
        'is_filtered': is_filtered, # Pass this to the template
        'current_category': current_category,
    }

    # If this is an HTMX request, render the wrapper template
    if request.headers.get('HX-Request'):
        html = render_to_string('pages/partials/main_content_area.html', context)
        # Create a response and attach a trigger
        response = HttpResponse(html)
        response['HX-Trigger'] = f'{{"updateActiveCategory": "{current_category}"}}'
        return response
    
    # Otherwise, send the full page
    return render(request, 'pages/index.html', context)

def product_list(request):
    """
    View for the main product listing page.
    Displays all active products and handles filtering, searching, and sorting.
    """
    products = Product.objects.filter(status=Product.ProductStatus.ACTIVE)
    categories = Category.objects.filter(parent__isnull=True)

    search_query = request.GET.get('search', '')
    category_slug = request.GET.get('category', '')
    sort_by = request.GET.get('sort', '-created_at')

    if search_query:
        products = products.filter(
            Q(name__icontains=search_query) |
            Q(description__icontains=search_query)
        )

    if category_slug:
        products = products.filter(category__slug=category_slug)

    valid_sort_fields = ['created_at', '-created_at', 'price', '-price', 'name']
    if sort_by in valid_sort_fields:
        products = products.order_by(sort_by)

    context = {
        'products': products.select_related('category').prefetch_related('variants'),
        'categories': categories,
        'current_search': search_query,
        'current_category': category_slug,
        'current_sort': sort_by,
    }
    return render(request, 'pages/product_list.html', context)

def product_detail(request, slug):
    """
    View for a single product, including reviews, Q&A, recommendations,
    and ownership/cart/verification checks.
    """
    product = get_object_or_404(
        Product.objects.select_related('seller__seller_profile'),
        slug=slug, 
        status=Product.ProductStatus.ACTIVE
    )
    
    in_cart = False
    is_owner = False
    is_seller_verified = False
    
    if request.user.is_authenticated:
        cart, _ = Cart.objects.get_or_create(user=request.user)
        in_cart = cart.items.filter(product=product).exists()
        is_owner = (product.seller == request.user)

    try:
        is_seller_verified = product.seller.seller_profile.is_verified
    except:
        pass # If profile doesn't exist, they are not verified

    review_form = ProductReviewForm()
    question_form = ProductQuestionForm()
    
    # Get recommendations
    recommendations = ProductRecommendation.objects.filter(
        source_product=product
    ).select_related('recommended_product')[:4]
    
    recommended_products = [rec.recommended_product for rec in recommendations]

    context = {
        'product': product,
        'review_form': review_form,
        'question_form': question_form,
        'in_cart': in_cart,
        'is_owner': is_owner,
        'is_seller_verified': is_seller_verified,
        'recommended_products': recommended_products,
    }
    return render(request, 'pages/product_detail.html', context)

@login_required
@require_POST
def add_review(request, product_id):
    """Handles submission of a product review."""
    product = get_object_or_404(Product, id=product_id)
    form = ProductReviewForm(request.POST)
    if form.is_valid():
        if ProductReview.objects.filter(product=product, user=request.user).exists():
            messages.warning(request, "You have already reviewed this product.")
        else:
            review = form.save(commit=False)
            review.product = product
            review.user = request.user
            review.save()
            messages.success(request, "Your review has been submitted.")
    else:
        messages.error(request, "There was an error with your submission.")
    return redirect('product_detail', slug=product.slug)

@login_required
@require_POST
def add_question(request, product_id):
    """Handles submission of a product question."""
    product = get_object_or_404(Product, id=product_id)
    
    if product.seller == request.user:
        messages.error(request, "You cannot ask a question on your own product.")
        return redirect('product_detail', slug=product.slug)
        
    form = ProductQuestionForm(request.POST)
    if form.is_valid():
        question = form.save(commit=False)
        question.product = product
        question.user = request.user
        question.save()
        messages.success(request, "Your question has been submitted. The seller will be notified.")
    else:
        messages.error(request, "There was an error with your submission.")
    return redirect('product_detail', slug=product.slug)

@login_required
def wishlist_view(request):
    """View to display and manage all of the user's wishlists."""
    wishlists = Wishlist.objects.filter(user=request.user).prefetch_related('products')
    form = WishlistForm()
    context = {
        'wishlists': wishlists,
        'form': form,
        'page_title': 'My Wishlists'
    }
    return render(request, 'pages/account/wishlist.html', context)

@login_required
def comparison_view(request):
    """
    View to display the user's product comparison list.
    """
    compare_list, _ = ProductComparison.objects.get_or_create(user=request.user)
    context = {
        'page_title': 'Product Comparison',
        'compare_list': compare_list
    }
    return render(request, 'pages/products/comparison.html', context)