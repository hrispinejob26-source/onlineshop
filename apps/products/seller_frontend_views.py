from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.contrib import messages
from django.db.models import Sum, Count, F
from django.db import transaction
from apps.orders.models import Order, OrderItem
from .models import Product, ProductQuestion, ProductAnswer, InventoryHistory
from .forms import ProductForm, ProductImageFormSet
from apps.users.decorators import seller_profile_required

@login_required
@seller_profile_required
def seller_dashboard_view(request):
    """
    View for the seller's main dashboard, displaying analytics.
    """
    seller = request.user

    # Get all order items belonging to this seller from completed orders
    seller_order_items = OrderItem.objects.filter(
        product__seller=seller,
        order__status__in=[Order.OrderStatus.PROCESSING, Order.OrderStatus.SHIPPED, Order.OrderStatus.DELIVERED]
    )

    # Aggregate Analytics
    total_revenue = seller_order_items.aggregate(
        total=Sum(F('quantity') * F('price_at_purchase'))
    )['total'] or 0
    total_items_sold = seller_order_items.aggregate(count=Sum('quantity'))['count'] or 0
    total_orders = seller_order_items.values('order_id').distinct().count()

    best_selling_products = seller_order_items.values(
        'product__name', 'product__slug'
    ).annotate(total_sold=Sum('quantity')).order_by('-total_sold')[:5]

    recent_orders_qs = Order.objects.filter(
        items__product__seller=seller
    ).distinct().order_by('-created_at')[:5]

    context = {
        'total_revenue': total_revenue,
        'total_items_sold': total_items_sold,
        'total_orders': total_orders,
        'best_selling_products': best_selling_products,
        'recent_orders': recent_orders_qs,
        'page_title': 'Analytics'
    }

    return render(request, 'pages/seller/dashboard.html', context)

@login_required
@seller_profile_required
def seller_product_list_view(request):
    """View for sellers to see a list of all their products."""
    products = Product.objects.filter(seller=request.user).order_by('-created_at')
    context = {
        'products': products,
        'page_title': 'Manage Products'
    }
    return render(request, 'pages/seller/product_list.html', context)

@login_required
@seller_profile_required
def seller_add_product_view(request):
    """View for a seller to add a new product, which will be set to 'Pending Approval'."""
    
    # Check if the seller is verified before they can add products
    if not request.user.seller_profile.is_verified:
        messages.error(request, "Your account must be verified by an admin before you can add products.")
        return redirect('seller_dashboard')
    
    if request.method == 'POST':
        form = ProductForm(request.POST, request.FILES)
        formset = ProductImageFormSet(request.POST, request.FILES)
        
        if form.is_valid() and formset.is_valid():
            with transaction.atomic():
                product = form.save(commit=False)
                product.seller = request.user
                product.status = Product.ProductStatus.PENDING_APPROVAL 
                product.save()
                
                formset.instance = product
                formset.save()
                
            messages.success(request, f"Product '{product.name}' has been submitted for review.")
            return redirect('seller_product_list')
    else:
        form = ProductForm()
        formset = ProductImageFormSet()
    
    context = {'form': form, 'formset': formset, 'title': 'List a New Product'}
    return render(request, 'pages/seller/product_form.html', context)

@login_required
@seller_profile_required
def seller_edit_product_view(request, product_id):
    """View for a seller to edit an existing product and its images."""
    product = get_object_or_404(Product, id=product_id, seller=request.user)
    
    if request.method == 'POST':
        form = ProductForm(request.POST, request.FILES, instance=product)
        formset = ProductImageFormSet(request.POST, request.FILES, instance=product)
        
        if form.is_valid() and formset.is_valid():
            with transaction.atomic():
                updated_product = form.save(commit=False)
                updated_product.status = Product.ProductStatus.PENDING_APPROVAL
                
                # Check if the simple product stock changed
                if 'stock_quantity' in updated_product.get_dirty_fields():
                    InventoryHistory.objects.create(
                        product=updated_product, # Link to the simple product
                        quantity_change=updated_product.stock_quantity - product.stock_quantity,
                        new_quantity=updated_product.stock_quantity,
                        reason=InventoryHistory.ChangeReason.MANUAL_UPDATE,
                        notes=f"Update by seller {request.user.email}"
                    )
                
                updated_product.save()
                form.save_m2m() # Save m2m fields
                
                formset.save()
            messages.success(request, f"Product '{product.name}' has been updated and re-submitted for review.")
            return redirect('seller_product_list')
    else:
        form = ProductForm(instance=product)
        formset = ProductImageFormSet(instance=product)
        
    context = {'form': form, 'formset': formset, 'title': f'Edit {product.name}'}
    return render(request, 'pages/seller/product_form.html', context)

@login_required
@require_POST
@seller_profile_required
def seller_delete_product_view(request, product_id):
    """View for a seller to delete one of their products."""
    product = get_object_or_404(Product, id=product_id, seller=request.user)
    product_name = product.name
    product.delete()
    messages.info(request, f"Product '{product_name}' has been deleted.")
    return redirect('seller_product_list')

@login_required
@seller_profile_required
def seller_question_list_view(request):
    """View for a seller to see all questions on their products."""
    questions = ProductQuestion.objects.filter(product__seller=request.user).select_related('answer').order_by('-created_at')
    context = {'questions': questions, 'page_title': 'Manage Questions'}
    return render(request, 'pages/seller/question_list.html', context)

@login_required
@seller_profile_required
def seller_answer_question_view(request, question_id):
    """View for a seller to answer a specific question."""
    question = get_object_or_404(ProductQuestion, id=question_id, product__seller=request.user)
    
    if request.method == 'POST':
        answer_text = request.POST.get('text')
        if answer_text:
            ProductAnswer.objects.update_or_create(
                question=question,
                defaults={'user': request.user, 'text': answer_text}
            )
            messages.success(request, "Your answer has been posted.")
            return redirect('seller_question_list')
    
    context = {'question': question, 'title': 'Answer Question'}
    return render(request, 'pages/seller/answer_form.html', context)