"""
Restaurant and dish models for Twiggy Commerce API.
"""
from django.db import models
from django.conf import settings
import json


class Restaurant(models.Model):
    """Restaurant model seeded from dataset."""

    CUISINE_CHOICES = [
        ('South Indian', 'South Indian'),
        ('Chinese', 'Chinese'),
        ('Biryani', 'Biryani'),
        ('Street Food', 'Street Food'),
        ('Healthy', 'Healthy'),
        ('Desserts', 'Desserts'),
        ('North Indian', 'North Indian'),
        ('Seafood', 'Seafood'),
    ]

    id = models.CharField(max_length=10, primary_key=True)  # R001-R120
    name = models.CharField(max_length=100)
    city = models.CharField(max_length=50, choices=[(c, c) for c in settings.CITIES])
    cuisine = models.CharField(max_length=50, choices=CUISINE_CHOICES)
    description = models.TextField()
    latitude = models.DecimalField(max_digits=9, decimal_places=6)
    longitude = models.DecimalField(max_digits=9, decimal_places=6)
    rating = models.DecimalField(max_digits=3, decimal_places=1)
    open_hours = models.CharField(max_length=20)  # e.g., "10:00-23:00"
    is_open = models.BooleanField(default=True)
    price_band = models.IntegerField(choices=[(1, '1'), (2, '2'), (3, '3'), (4, '4')])
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=['city', 'is_open']),
            models.Index(fields=['cuisine']),
            models.Index(fields=['rating']),
        ]

    def __str__(self):
        return f"{self.name} ({self.city})"

    def is_currently_open(self):
        """Check if restaurant is currently open based on open_hours."""
        if not self.is_open:
            return False
        # Parse open_hours like "10:00-23:00" or "18:00-02:00"
        try:
            from datetime import datetime
            now = datetime.now().time()
            open_str, close_str = self.open_hours.split('-')
            open_time = datetime.strptime(open_str, '%H:%M').time()
            close_time = datetime.strptime(close_str, '%H:%M').time()

            if open_time <= close_time:
                return open_time <= now <= close_time
            else:  # Overnight hours (e.g., 18:00-02:00)
                return now >= open_time or now <= close_time
        except Exception:
            return True  # Default to open if parsing fails

    def calculate_travel_time_minutes(self, user_lat, user_lng):
        """Calculate travel time in minutes using Haversine distance."""
        from math import radians, sin, cos, sqrt, atan2

        R = 6371  # Earth radius in km

        lat1, lon1 = radians(float(self.latitude)), radians(float(self.longitude))
        lat2, lon2 = radians(float(user_lat)), radians(float(user_lng))

        dlat = lat2 - lat1
        dlon = lon2 - lon1

        a = sin(dlat/2)**2 + cos(lat1) * cos(lat2) * sin(dlon/2)**2
        c = 2 * atan2(sqrt(a), sqrt(1-a))
        distance_km = R * c

        # Assume average delivery speed of 20 km/h in city traffic
        speed_kmh = 20
        travel_time_hours = distance_km / speed_kmh
        return int(travel_time_hours * 60)  # minutes


class Dish(models.Model):
    """Dish model seeded from dataset."""

    VEG_TYPE_CHOICES = [
        ('veg', 'Vegetarian'),
        ('egg', 'Egg'),
        ('nonveg', 'Non-Vegetarian'),
    ]

    id = models.CharField(max_length=10, primary_key=True)  # D0001-D3000
    restaurant = models.ForeignKey(Restaurant, on_delete=models.CASCADE, related_name='dishes')
    name = models.CharField(max_length=200)
    veg_type = models.CharField(max_length=10, choices=VEG_TYPE_CHOICES)
    jain_friendly = models.BooleanField(default=False)
    spice_level = models.IntegerField(choices=[(i, i) for i in range(1, 6)])
    allergens = models.JSONField(default=list)  # List of allergen strings
    price = models.DecimalField(max_digits=8, decimal_places=2)
    prep_minutes = models.IntegerField()
    rating = models.DecimalField(max_digits=3, decimal_places=1)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=['restaurant', 'veg_type']),
            models.Index(fields=['price']),
            models.Index(fields=['spice_level']),
            models.Index(fields=['jain_friendly']),
        ]

    def __str__(self):
        return f"{self.name} ({self.restaurant.name})"

    def get_allergens_list(self):
        """Return allergens as a list."""
        if isinstance(self.allergens, str):
            return json.loads(self.allergens)
        return self.allergens or []

    def calculate_delivery_eta(self, user_lat, user_lng):
        """Calculate total delivery ETA = prep time + travel time."""
        travel_time = self.restaurant.calculate_travel_time_minutes(user_lat, user_lng)
        return self.prep_minutes + travel_time