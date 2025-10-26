from django.core.management.base import BaseCommand
from django.db import transaction, models # Add 'models' to this import
from collections import defaultdict
from apps.products.models import Product, ProductRecommendation
from apps.orders.models import OrderItem

class Command(BaseCommand):
    help = 'Generates product recommendations based on co-purchase history.'

    @transaction.atomic
    def handle(self, *args, **options):
        self.stdout.write("Starting recommendation generation...")

        # --- Step 1: Find all co-purchased products ---
        co_purchases = defaultdict(int)
        
        # Get all order IDs that have more than one item
        orders_with_multiple_items = OrderItem.objects.values('order_id').annotate(
            item_count=models.Count('id') # This line now works
        ).filter(item_count__gt=1)
        
        order_ids = [o['order_id'] for o in orders_with_multiple_items]

        # Get all items from those orders
        order_items = OrderItem.objects.filter(order_id__in=order_ids).values('order_id', 'product_id')

        # Group items by order
        orders = defaultdict(list)
        for item in order_items:
            orders[item['order_id']].append(item['product_id'])

        # --- Step 2: Calculate co-purchase scores ---
        for order_id, product_ids in orders.items():
            from itertools import combinations
            for p1, p2 in combinations(product_ids, 2):
                pair = tuple(sorted((p1, p2)))
                co_purchases[pair] += 1
        
        self.stdout.write(f"Found {len(co_purchases)} co-purchase pairs.")

        # --- Step 3: Clear old recommendations ---
        ProductRecommendation.objects.all().delete()
        self.stdout.write("Cleared old recommendations.")

        # --- Step 4: Save new recommendations ---
        recommendations_to_create = []
        for (p1_id, p2_id), score in co_purchases.items():
            recommendations_to_create.append(
                ProductRecommendation(source_product_id=p1_id, recommended_product_id=p2_id, score=score)
            )
            recommendations_to_create.append(
                ProductRecommendation(source_product_id=p2_id, recommended_product_id=p1_id, score=score)
            )

        ProductRecommendation.objects.bulk_create(recommendations_to_create)
        
        self.stdout.write(self.style.SUCCESS('Successfully generated and saved new product recommendations.'))