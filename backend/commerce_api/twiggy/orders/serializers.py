"""
Serializers for cart and orders.
"""
from rest_framework import serializers
from .models import Cart, CartItem, Order
from twiggy.restaurants.models import Dish
from twiggy.users.models import User


class CartItemSerializer(serializers.ModelSerializer):
    dish_name = serializers.CharField(source='dish.name', read_only=True)
    dish_price = serializers.DecimalField(source='dish.price', max_digits=8, decimal_places=2, read_only=True)
    dish_veg_type = serializers.CharField(source='dish.veg_type', read_only=True)
    dish_allergens = serializers.ListField(source='dish.allergens', read_only=True)
    dish_jain_friendly = serializers.BooleanField(source='dish.jain_friendly', read_only=True)
    dish_spice_level = serializers.IntegerField(source='dish.spice_level', read_only=True)
    restaurant_name = serializers.CharField(source='dish.restaurant.name', read_only=True)
    restaurant_id = serializers.CharField(source='dish.restaurant.id', read_only=True)
    subtotal = serializers.SerializerMethodField()

    class Meta:
        model = CartItem
        fields = ['id', 'dish', 'dish_name', 'dish_price', 'dish_veg_type', 'dish_allergens',
                  'dish_jain_friendly', 'dish_spice_level', 'restaurant_name', 'restaurant_id',
                  'quantity', 'subtotal', 'added_at']
        read_only_fields = ['id', 'added_at']

    def get_subtotal(self, obj):
        return obj.get_subtotal()


class CartSerializer(serializers.ModelSerializer):
    items = CartItemSerializer(many=True, read_only=True)
    total = serializers.SerializerMethodField()
    item_count = serializers.SerializerMethodField()
    restaurant_id = serializers.SerializerMethodField()
    restaurant_name = serializers.SerializerMethodField()

    class Meta:
        model = Cart
        fields = ['id', 'items', 'total', 'item_count', 'restaurant_id', 'restaurant_name', 'created_at', 'updated_at']
        read_only_fields = ['id', 'created_at', 'updated_at']

    def get_total(self, obj):
        return obj.get_total()

    def get_item_count(self, obj):
        return obj.get_item_count()

    def get_restaurant_id(self, obj):
        first_item = obj.items.first()
        return first_item.dish.restaurant.id if first_item else None

    def get_restaurant_name(self, obj):
        first_item = obj.items.first()
        return first_item.dish.restaurant.name if first_item else None


class AddToCartSerializer(serializers.Serializer):
    dish_id = serializers.CharField()
    quantity = serializers.IntegerField(min_value=1, default=1)


class OrderItemSerializer(serializers.Serializer):
    dish_id = serializers.CharField()
    name = serializers.CharField()
    quantity = serializers.IntegerField()
    price = serializers.DecimalField(max_digits=8, decimal_places=2)
    subtotal = serializers.DecimalField(max_digits=10, decimal_places=2)


class OrderPreviewSerializer(serializers.Serializer):
    """Serializer for preview_order response."""
    confirmation_id = serializers.CharField()
    expires_at = serializers.DateTimeField()
    order_summary = serializers.DictField()
    total = serializers.DecimalField(max_digits=10, decimal_places=2)
    estimated_delivery_time = serializers.DateTimeField()
    requires_confirmation = serializers.BooleanField()


class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)
    restaurant_name = serializers.CharField(source='restaurant.name', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    can_cancel = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = ['id', 'restaurant', 'restaurant_name', 'status', 'status_display', 'items',
                  'subtotal', 'delivery_fee', 'tax', 'total', 'delivery_address',
                  'estimated_delivery_time', 'placed_at', 'updated_at', 'delivered_at', 'can_cancel']
        read_only_fields = ['id', 'status', 'placed_at', 'updated_at', 'delivered_at']

    def get_can_cancel(self, obj):
        return obj.status not in ['DELIVERED', 'CANCELLED']


class PlaceOrderSerializer(serializers.Serializer):
    confirmation_id = serializers.CharField()