"""
Views for cart and order management.
"""
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from django.db import transaction
from django.utils import timezone
from .models import Cart, CartItem, Order
from .serializers import (
    CartSerializer, AddToCartSerializer, CartItemSerializer,
    OrderSerializer, OrderPreviewSerializer, PlaceOrderSerializer
)
from twiggy.restaurants.models import Dish, Restaurant
from twiggy.users.models import User


class CartView(APIView):
    """View and manage user's cart."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        cart, created = Cart.objects.get_or_create(user=request.user)
        serializer = CartSerializer(cart, context={'request': request})
        return Response(serializer.data)

    def delete(self, request):
        """Clear the cart."""
        cart, created = Cart.objects.get_or_create(user=request.user)
        cart.clear()
        return Response({'message': 'Cart cleared'})


class AddToCartView(APIView):
    """Add item to cart with guardrails."""
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = AddToCartSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        dish_id = serializer.validated_data['dish_id']
        quantity = serializer.validated_data['quantity']

        try:
            dish = Dish.objects.select_related('restaurant').get(id=dish_id)
        except Dish.DoesNotExist:
            return Response({'error': 'Dish not found'}, status=status.HTTP_404_NOT_FOUND)

        # Guardrail: Check if restaurant is open
        if not dish.restaurant.is_currently_open():
            return Response({'error': 'Restaurant is currently closed'}, status=status.HTTP_400_BAD_REQUEST)

        # Guardrail: Check diet compatibility
        if not request.user.can_eat_dish(dish):
            return Response({
                'error': 'This dish does not match your dietary preferences or contains allergens',
                'diet': request.user.diet,
                'allergens': request.user.allergens,
                'dish_veg_type': dish.veg_type,
                'dish_allergens': dish.allergens,
            }, status=status.HTTP_400_BAD_REQUEST)

        # Guardrail: Check if cart already has items from a different restaurant
        cart, created = Cart.objects.get_or_create(user=request.user)
        existing_items = cart.items.select_related('dish__restaurant').first()
        if existing_items and existing_items.dish.restaurant.id != dish.restaurant.id:
            return Response({
                'error': 'Cart already contains items from a different restaurant. Please clear cart first or order from the same restaurant.',
                'current_restaurant': existing_items.dish.restaurant.name,
                'new_restaurant': dish.restaurant.name,
            }, status=status.HTTP_400_BAD_REQUEST)

        # Add or update cart item
        cart_item, created = CartItem.objects.get_or_create(
            cart=cart,
            dish=dish,
            defaults={'quantity': quantity}
        )
        if not created:
            cart_item.quantity += quantity
            cart_item.save()

        cart_serializer = CartSerializer(cart, context={'request': request})
        return Response(cart_serializer.data, status=status.HTTP_201_CREATED)


class UpdateCartItemView(APIView):
    """Update quantity of a cart item."""
    permission_classes = [IsAuthenticated]

    def patch(self, request, item_id):
        try:
            cart_item = CartItem.objects.get(id=item_id, cart__user=request.user)
        except CartItem.DoesNotExist:
            return Response({'error': 'Cart item not found'}, status=status.HTTP_404_NOT_FOUND)

        quantity = request.data.get('quantity')
        if quantity is not None:
            if int(quantity) <= 0:
                cart_item.delete()
            else:
                cart_item.quantity = int(quantity)
                cart_item.save()

        cart = cart_item.cart
        serializer = CartSerializer(cart, context={'request': request})
        return Response(serializer.data)

    def delete(self, request, item_id):
        try:
            cart_item = CartItem.objects.get(id=item_id, cart__user=request.user)
            cart_item.delete()
        except CartItem.DoesNotExist:
            return Response({'error': 'Cart item not found'}, status=status.HTTP_404_NOT_FOUND)

        cart = Cart.objects.get(user=request.user)
        serializer = CartSerializer(cart, context={'request': request})
        return Response(serializer.data)


class PreviewOrderView(APIView):
    """Preview order and generate confirmation ID."""
    permission_classes = [IsAuthenticated]

    def post(self, request):
        cart, created = Cart.objects.get_or_create(user=request.user)

        if not cart.items.exists():
            return Response({'error': 'Cart is empty'}, status=status.HTTP_400_BAD_REQUEST)

        # Validate all items for user's diet/allergens
        for item in cart.items.all():
            if not request.user.can_eat_dish(item.dish):
                return Response({
                    'error': f'Item {item.dish.name} does not match your dietary preferences or contains allergens'
                }, status=status.HTTP_400_BAD_REQUEST)

        # Check if restaurant is open
        first_item = cart.items.first()
        restaurant = first_item.dish.restaurant
        if not restaurant.is_currently_open():
            return Response({'error': 'Restaurant is currently closed'}, status=status.HTTP_400_BAD_REQUEST)

        # Calculate totals
        subtotal = cart.get_total()
        delivery_fee = 30.00  # Base delivery fee
        tax = round(subtotal * 0.05, 2)  # 5% tax
        total = subtotal + delivery_fee + tax

        # Guardrail: Ask for confirmation above ₹2000
        from django.conf import settings
        max_amount = getattr(settings, 'MAX_ORDER_AMOUNT_WITHOUT_CONFIRMATION', 2000)
        requires_confirmation = total > max_amount

        # Calculate estimated delivery time
        user = request.user
        if user.latitude and user.longitude:
            travel_time = restaurant.calculate_travel_time_minutes(user.latitude, user.longitude)
            max_prep = cart.items.order_by('-dish__prep_minutes').first().dish.prep_minutes
            eta_minutes = max_prep + travel_time
        else:
            eta_minutes = 45  # Default

        estimated_delivery = timezone.now() + timezone.timedelta(minutes=eta_minutes)

        # Create order in preview state
        with transaction.atomic():
            order = Order.objects.create(
                user=request.user,
                restaurant=restaurant,
                status='PLACED',  # Will be confirmed later
                items=[{
                    'dish_id': item.dish.id,
                    'name': item.dish.name,
                    'quantity': item.quantity,
                    'price': float(item.dish.price),
                    'subtotal': float(item.get_subtotal()),
                } for item in cart.items.all()],
                subtotal=subtotal,
                delivery_fee=delivery_fee,
                tax=tax,
                total=total,
                delivery_address=user.address or 'Default address',
                delivery_latitude=user.latitude,
                delivery_longitude=user.longitude,
                estimated_delivery_time=estimated_delivery,
            )
            confirmation_id = order.generate_confirmation_id()

        response_data = {
            'confirmation_id': confirmation_id,
            'expires_at': order.confirmation_expires_at,
            'order_summary': {
                'restaurant': restaurant.name,
                'items': [{
                    'name': item.dish.name,
                    'quantity': item.quantity,
                    'price': float(item.dish.price),
                } for item in cart.items.all()],
                'subtotal': float(subtotal),
                'delivery_fee': float(delivery_fee),
                'tax': float(tax),
                'total': float(total),
            },
            'total': total,
            'estimated_delivery_time': estimated_delivery,
            'requires_confirmation': requires_confirmation,
        }

        serializer = OrderPreviewSerializer(response_data)
        return Response(serializer.data)


class PlaceOrderView(APIView):
    """Place order using confirmation ID."""
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = PlaceOrderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        confirmation_id = serializer.validated_data['confirmation_id']

        try:
            order = Order.objects.get(confirmation_id=confirmation_id, user=request.user)
        except Order.DoesNotExist:
            return Response({'error': 'Invalid confirmation ID'}, status=status.HTTP_400_BAD_REQUEST)

        if not order.is_confirmation_valid():
            return Response({'error': 'Confirmation ID has expired'}, status=status.HTTP_400_BAD_REQUEST)

        # Double-check restaurant is still open
        if not order.restaurant.is_currently_open():
            return Response({'error': 'Restaurant is now closed'}, status=status.HTTP_400_BAD_REQUEST)

        # Confirm and place the order
        try:
            order.confirm_and_place()
            # Create initial status log
            from .models import OrderStatusLog
            OrderStatusLog.objects.create(order=order, status='PLACED', note='Order placed')
        except ValueError as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)

        # Clear the cart
        cart, _ = Cart.objects.get_or_create(user=request.user)
        cart.clear()

        order_serializer = OrderSerializer(order)
        return Response(order_serializer.data, status=status.HTTP_201_CREATED)


class OrderListView(generics.ListAPIView):
    """List user's orders."""
    serializer_class = OrderSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Order.objects.filter(user=self.request.user).prefetch_related('status_logs')


class OrderDetailView(generics.RetrieveAPIView):
    """Get order details with status history."""
    serializer_class = OrderSerializer
    permission_classes = [IsAuthenticated]
    lookup_field = 'id'

    def get_queryset(self):
        return Order.objects.filter(user=self.request.user).prefetch_related('status_logs')


class TrackOrderView(APIView):
    """Track order status."""
    permission_classes = [IsAuthenticated]

    def get(self, request, order_id):
        try:
            order = Order.objects.get(id=order_id, user=request.user)
        except Order.DoesNotExist:
            return Response({'error': 'Order not found'}, status=status.HTTP_404_NOT_FOUND)

        logs = order.status_logs.all()
        return Response({
            'order_id': str(order.id),
            'status': order.status,
            'status_display': order.get_status_display(),
            'estimated_delivery_time': order.estimated_delivery_time,
            'delivered_at': order.delivered_at,
            'status_history': [
                {'status': log.status, 'timestamp': log.timestamp, 'note': log.note}
                for log in logs
            ],
        })


class CancelOrderView(APIView):
    """Cancel an order."""
    permission_classes = [IsAuthenticated]

    def post(self, request, order_id):
        try:
            order = Order.objects.get(id=order_id, user=request.user)
        except Order.DoesNotExist:
            return Response({'error': 'Order not found'}, status=status.HTTP_404_NOT_FOUND)

        if order.cancel():
            from .models import OrderStatusLog
            OrderStatusLog.objects.create(order=order, status='CANCELLED', note='Cancelled by user')
            return Response({'message': 'Order cancelled successfully'})
        else:
            return Response({'error': 'Order cannot be cancelled'}, status=status.HTTP_400_BAD_REQUEST)