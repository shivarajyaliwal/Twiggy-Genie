"""
Serializers for restaurants and dishes.
"""
from rest_framework import serializers
from .models import Restaurant, Dish
from twiggy.users.models import User


class DishSerializer(serializers.ModelSerializer):
    allergens = serializers.ListField(child=serializers.CharField(), read_only=True)
    delivery_eta = serializers.SerializerMethodField()

    class Meta:
        model = Dish
        fields = ['id', 'name', 'veg_type', 'jain_friendly', 'spice_level', 'allergens', 'price', 'prep_minutes', 'rating', 'delivery_eta']

    def get_delivery_eta(self, obj):
        request = self.context.get('request')
        if request and hasattr(request, 'user') and request.user.is_authenticated:
            user = request.user
            if user.latitude and user.longitude:
                return obj.calculate_delivery_eta(user.latitude, user.longitude)
        return obj.prep_minutes  # Fallback to prep time only


class RestaurantListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for restaurant search results."""
    delivery_eta_range = serializers.SerializerMethodField()
    is_currently_open = serializers.SerializerMethodField()

    class Meta:
        model = Restaurant
        fields = ['id', 'name', 'city', 'cuisine', 'rating', 'price_band', 'is_currently_open', 'delivery_eta_range']

    def get_is_currently_open(self, obj):
        return obj.is_currently_open()

    def get_delivery_eta_range(self, obj):
        request = self.context.get('request')
        if request and hasattr(request, 'user') and request.user.is_authenticated:
            user = request.user
            if user.latitude and user.longitude:
                travel_time = obj.calculate_travel_time_minutes(user.latitude, user.longitude)
                # Estimate range based on min/max prep times of dishes
                dishes = obj.dishes.all()
                if dishes.exists():
                    min_prep = dishes.order_by('prep_minutes').first().prep_minutes
                    max_prep = dishes.order_by('-prep_minutes').first().prep_minutes
                    return {
                        'min': min_prep + travel_time,
                        'max': max_prep + travel_time,
                    }
        return None


class RestaurantDetailSerializer(serializers.ModelSerializer):
    """Full restaurant details with menu."""
    dishes = DishSerializer(many=True, read_only=True)
    is_currently_open = serializers.SerializerMethodField()

    class Meta:
        model = Restaurant
        fields = ['id', 'name', 'city', 'cuisine', 'description', 'latitude', 'longitude', 'rating', 'open_hours', 'is_open', 'is_currently_open', 'price_band', 'dishes']

    def get_is_currently_open(self, obj):
        return obj.is_currently_open()


class RestaurantSearchSerializer(serializers.Serializer):
    """Serializer for restaurant search query parameters."""
    city = serializers.ChoiceField(choices=[
        'Bengaluru', 'Mumbai', 'Delhi', 'Hyderabad', 'Chennai', 'Pune'
    ], required=False)
    cuisine = serializers.CharField(required=False)
    veg_only = serializers.BooleanField(required=False, default=False)
    jain_friendly = serializers.BooleanField(required=False, default=False)
    max_price = serializers.DecimalField(max_digits=8, decimal_places=2, required=False)
    min_rating = serializers.DecimalField(max_digits=3, decimal_places=1, required=False)
    max_eta = serializers.IntegerField(required=False, help_text="Maximum delivery ETA in minutes")
    is_open = serializers.BooleanField(required=False, default=True)