"""
Order and cart models for Twiggy Commerce API.
"""
from django.db import models
from django.conf import settings
from twiggy.users.models import User
from twiggy.restaurants.models import Restaurant, Dish
import uuid
from datetime import timedelta
from django.utils import timezone


class Cart(models.Model):
    """Shopping cart for a user."""
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='cart')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Cart for {self.user.email}"

    def get_total(self):
        return sum(item.get_subtotal() for item in self.items.all())

    def get_item_count(self):
        return sum(item.quantity for item in self.items.all())

    def clear(self):
        self.items.all().delete()


class CartItem(models.Model):
    """Individual item in a cart."""
    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name='items')
    dish = models.ForeignKey(Dish, on_delete=models.CASCADE)
    quantity = models.PositiveIntegerField(default=1)
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ['cart', 'dish']

    def __str__(self):
        return f"{self.quantity}x {self.dish.name}"

    def get_subtotal(self):
        return self.dish.price * self.quantity

    def validate_for_user(self, user):
        """Check if this item is valid for the user (diet, allergens)."""
        return user.can_eat_dish(self.dish)


class Order(models.Model):
    """Order model with lifecycle management."""

    STATUS_CHOICES = [
        ('PLACED', 'Placed'),
        ('ACCEPTED', 'Accepted'),
        ('PREPARING', 'Preparing'),
        ('OUT_FOR_DELIVERY', 'Out for Delivery'),
        ('DELIVERED', 'Delivered'),
        ('CANCELLED', 'Cancelled'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='orders')
    restaurant = models.ForeignKey(Restaurant, on_delete=models.CASCADE, related_name='orders')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PLACED')

    # Order details
    items = models.JSONField(default=list)  # List of {dish_id, name, quantity, price, subtotal}
    subtotal = models.DecimalField(max_digits=10, decimal_places=2)
    delivery_fee = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    tax = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    total = models.DecimalField(max_digits=10, decimal_places=2)

    # Delivery info
    delivery_address = models.TextField()
    delivery_latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    delivery_longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    estimated_delivery_time = models.DateTimeField(null=True, blank=True)

    # Confirmation flow
    confirmation_id = models.CharField(max_length=64, unique=True, null=True, blank=True)
    confirmation_expires_at = models.DateTimeField(null=True, blank=True)
    confirmed_at = models.DateTimeField(null=True, blank=True)

    # Timestamps
    placed_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    delivered_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-placed_at']
        indexes = [
            models.Index(fields=['user', 'status']),
            models.Index(fields=['confirmation_id']),
            models.Index(fields=['status', 'placed_at']),
        ]

    def __str__(self):
        return f"Order {self.id} - {self.user.email} - {self.status}"

    def generate_confirmation_id(self):
        """Generate a unique confirmation ID for preview_order."""
        self.confirmation_id = f"conf_{uuid.uuid4().hex[:16]}"
        from django.conf import settings
        ttl_minutes = getattr(settings, 'CONFIRMATION_ID_TTL_MINUTES', 10)
        self.confirmation_expires_at = timezone.now() + timedelta(minutes=ttl_minutes)
        self.save(update_fields=['confirmation_id', 'confirmation_expires_at'])
        return self.confirmation_id

    def is_confirmation_valid(self):
        """Check if confirmation ID is valid and not expired."""
        if not self.confirmation_id or not self.confirmation_expires_at:
            return False
        return timezone.now() < self.confirmation_expires_at

    def confirm_and_place(self):
        """Confirm the order and move to PLACED status."""
        if not self.is_confirmation_valid():
            raise ValueError("Invalid or expired confirmation ID")
        self.status = 'PLACED'
        self.confirmed_at = timezone.now()
        self.confirmation_id = None
        self.confirmation_expires_at = None
        self.save(update_fields=['status', 'confirmed_at', 'confirmation_id', 'confirmation_expires_at'])
        return self

    def advance_status(self):
        """Advance order to next status (for simulator)."""
        status_order = ['PLACED', 'ACCEPTED', 'PREPARING', 'OUT_FOR_DELIVERY', 'DELIVERED']
        try:
            current_idx = status_order.index(self.status)
            if current_idx < len(status_order) - 1:
                self.status = status_order[current_idx + 1]
                if self.status == 'DELIVERED':
                    self.delivered_at = timezone.now()
                self.save(update_fields=['status', 'delivered_at', 'updated_at'])
                return True
        except ValueError:
            pass
        return False

    def cancel(self):
        """Cancel the order if not yet delivered."""
        if self.status not in ['DELIVERED', 'CANCELLED']:
            self.status = 'CANCELLED'
            self.save(update_fields=['status', 'updated_at'])
            return True
        return False

    def calculate_delivery_fee(self):
        """Calculate delivery fee based on distance."""
        if self.delivery_latitude and self.delivery_longitude and self.restaurant.latitude and self.restaurant.longitude:
            from math import radians, sin, cos, sqrt, atan2
            R = 6371
            lat1, lon1 = radians(float(self.restaurant.latitude)), radians(float(self.restaurant.longitude))
            lat2, lon2 = radians(float(self.delivery_latitude)), radians(float(self.delivery_longitude))
            dlat = lat2 - lat1
            dlon = lon2 - lon1
            a = sin(dlat/2)**2 + cos(lat1) * cos(lat2) * sin(dlon/2)**2
            c = 2 * atan2(sqrt(a), sqrt(1-a))
            distance_km = R * c
            # Base fee ₹30 + ₹10 per km
            return round(30 + distance_km * 10, 2)
        return 30.00  # Default fee


class OrderStatusLog(models.Model):
    """Log of order status changes for tracking."""
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='status_logs')
    status = models.CharField(max_length=20, choices=Order.STATUS_CHOICES)
    timestamp = models.DateTimeField(auto_now_add=True)
    note = models.TextField(blank=True)

    class Meta:
        ordering = ['timestamp']