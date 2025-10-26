from django.contrib.admin import AdminSite
from django.shortcuts import render
from django.db.models import Sum, Count
from apps.orders.models import Order
from apps.users.models import User
from apps.products.models import Product, ProductVariant, Category

class CustomAdminSite(AdminSite):
    def index(self, request, extra_context=None):
        extra_context = extra_context or {}
        
        # --- Metrics for the 2x2 grid ---
        total_sales = Order.objects.aggregate(total=Sum('final_price'))['total'] or 0
        total_orders = Order.objects.count()
        active_customers = User.objects.filter(
            role=User.Role.BUYER, 
            orders__isnull=False
        ).distinct().count()
        
        # --- ADD THIS LINE ---
        total_sellers = User.objects.filter(role=User.Role.SELLER).count()
        
        # --- Stock by Category calculation ---
        stock_by_category = []
        categories = Category.objects.annotate(
            num_products=Count('products')
        ).filter(num_products__gt=0).order_by('name')

        for cat in categories:
            simple_stock = Product.objects.filter(
                category=cat, variants__isnull=True, status=Product.ProductStatus.ACTIVE
            ).aggregate(total=Sum('stock_quantity'))['total'] or 0
            
            variant_stock = ProductVariant.objects.filter(
                product__category=cat, product__status=Product.ProductStatus.ACTIVE
            ).aggregate(total=Sum('stock_quantity'))['total'] or 0
            
            total_stock = simple_stock + variant_stock
            
            if total_stock > 0:
                stock_by_category.append({'name': cat.name, 'stock': total_stock})

        uncategorized_simple_stock = Product.objects.filter(
            category__isnull=True, variants__isnull=True, status=Product.ProductStatus.ACTIVE
        ).aggregate(total=Sum('stock_quantity'))['total'] or 0
        
        uncategorized_variant_stock = ProductVariant.objects.filter(
            product__category__isnull=True, product__status=Product.ProductStatus.ACTIVE
        ).aggregate(total=Sum('stock_quantity'))['total'] or 0
        
        total_uncategorized_stock = uncategorized_simple_stock + uncategorized_variant_stock
        
        if total_uncategorized_stock > 0:
            stock_by_category.append({'name': 'Uncategorized', 'stock': total_uncategorized_stock})

        # --- Recent Orders ---
        recent_orders = Order.objects.order_by('-created_at')[:10]

        # --- Update context ---
        extra_context['total_sales'] = total_sales
        extra_context['total_orders'] = total_orders
        extra_context['active_customers'] = active_customers
        extra_context['total_sellers'] = total_sellers # <<< Pass to template
        extra_context['stock_by_category'] = stock_by_category
        extra_context['recent_orders'] = recent_orders
        
        return super().index(request, extra_context)

admin_site = CustomAdminSite(name='custom_admin')