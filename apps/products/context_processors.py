from .models import ProductComparison

def comparison_context(request):
    """
    Makes the user's product comparison list and item count available to all templates.
    """
    if request.user.is_authenticated:
        compare_list, created = ProductComparison.objects.get_or_create(user=request.user)
        compare_item_count = compare_list.products.count()
        return {
            'compare_list': compare_list,
            'compare_item_count': compare_item_count
        }
    return {}