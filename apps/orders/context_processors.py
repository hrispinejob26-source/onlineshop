from .models import Cart

def cart_context(request):
    """
    Makes the user's cart and item count available to all templates.
    """
    if request.user.is_authenticated:
        cart, created = Cart.objects.prefetch_related('items').get_or_create(user=request.user)
        return {
            'cart': cart,
            'cart_item_count': cart.items.count()
        }
    return {}