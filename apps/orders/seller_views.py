from django.db.models import Sum, Count, F
from rest_framework import viewsets, permissions, status, serializers
from rest_framework.response import Response
from rest_framework.views import APIView
from .models import Order, OrderItem
from .seller_serializers import SellerOrderSerializer
from apps.products.permissions import IsSeller

class SellerOrdersViewSet(viewsets.ModelViewSet):
    """
    A ViewSet for authenticated sellers to view and manage their orders.
    - GET /api/seller/orders/ -> Lists all orders containing the seller's products.
    - PATCH /api/seller/orders/{order_id}/ -> Updates the status of an order.
    """
    serializer_class = SellerOrderSerializer
    permission_classes = [IsSeller]
    http_method_names = ['get', 'patch', 'head', 'options'] # Allow GET and PATCH
    lookup_field = 'order_id' # Use the human-readable order_id for URL lookup

    def get_queryset(self):
        """
        This view should only return orders that contain at least one
        product sold by the currently authenticated seller.
        """
        user = self.request.user
        # Distinct is used to avoid returning the same order multiple times
        # if it contains more than one of the seller's products.
        return Order.objects.filter(items__product__seller=user).distinct().order_by('-created_at')

    def get_serializer(self, *args, **kwargs):
        """
        Helper function to inject the seller's items into the serialized order.
        """
        # This logic is complex for a serializer method, so it's better handled here.
        if 'many' in kwargs:
            instances = kwargs['many'] and kwargs.get('instance')
            if instances:
                for order in instances:
                    # Attach the filtered items to a temporary attribute
                    order.seller_specific_items = order.items.filter(product__seller=self.request.user)
        else:
            instance = kwargs.get('instance')
            if instance:
                instance.seller_specific_items = instance.items.filter(product__seller=self.request.user)
        
        return super().get_serializer(*args, **kwargs)
        
    def partial_update(self, request, *args, **kwargs):
        """
        Main function to allow sellers to update the order status.
        """
        order = self.get_object()
        new_status = request.data.get('status')

        # Basic validation for status value
        if new_status not in [choice[0] for choice in Order.OrderStatus.choices]:
            return Response({'error': 'Invalid status value.'}, status=status.HTTP_400_BAD_REQUEST)
            
        # Optional: Add more specific business logic here.
        # For example, a seller shouldn't revert a 'SHIPPED' order back to 'PROCESSING'.
        
        order.status = new_status
        order.save(update_fields=['status'])
        
        # After saving, re-attach the seller-specific items for the response serializer
        order.seller_specific_items = order.items.filter(product__seller=request.user)
        
        return Response(self.get_serializer(order).data)

class SellerDashboardView(APIView):
    """
    An API view that provides analytics and key metrics for the logged-in seller.
    """
    permission_classes = [IsSeller]

    def get(self, request, *args, **kwargs):
        """
        Aggregates data from orders to generate a performance dashboard.
        """
        seller = request.user

        # Get all order items belonging to this seller from completed orders
        seller_order_items = OrderItem.objects.filter(
            product__seller=seller,
            # We only count sales from processed or completed orders
            order__status__in=[Order.OrderStatus.PROCESSING, Order.OrderStatus.SHIPPED, Order.OrderStatus.DELIVERED]
        )

        # 1. Calculate Total Revenue
        total_revenue = seller_order_items.aggregate(
            total=Sum(F('quantity') * F('price_at_purchase'))
        )['total'] or 0

        # 2. Calculate Total Items Sold
        total_items_sold = seller_order_items.aggregate(
            count=Sum('quantity')
        )['count'] or 0

        # 3. Count Total Orders
        total_orders = seller_order_items.values('order_id').distinct().count()

        # 4. Find Best-Selling Products (Top 5)
        best_selling_products = seller_order_items.values(
            'product__name', 'product__slug'
        ).annotate(
            total_sold=Sum('quantity')
        ).order_by('-total_sold')[:5]

        # 5. Get Recent Orders (Last 5 that contain this seller's products)
        recent_orders_qs = Order.objects.filter(
            items__product__seller=seller
        ).distinct().order_by('-created_at')[:5]
        
        recent_orders_data = [
            {
                "order_id": order.order_id,
                "status": order.get_status_display(),
                "final_price": order.final_price,
                "date": order.created_at.strftime("%Y-%m-%d")
            }
            for order in recent_orders_qs
        ]
        
        # Assemble the final dashboard data
        dashboard_data = {
            "total_revenue": total_revenue,
            "total_items_sold": total_items_sold,
            "total_orders": total_orders,
            "best_selling_products": list(best_selling_products),
            "recent_orders": recent_orders_data
        }

        return Response(dashboard_data)