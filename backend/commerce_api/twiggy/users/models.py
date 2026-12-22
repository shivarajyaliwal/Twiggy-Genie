"""
User models for Twiggy Commerce API.
"""
from django.contrib.auth.models import AbstractUser
from django.db import models
from django.conf import settings


class User(AbstractUser):
    """Extended user model with profile information."""

    DIET_CHOICES = [
        ('veg', 'Vegetarian'),
        ('jain', 'Jain'),
        ('eggetarian', 'Eggetarian'),
        ('nonveg', 'Non-Vegetarian'),
    ]

    email = models.EmailField(unique=True)
    diet = models.CharField(max_length=20, choices=DIET_CHOICES, default='veg')
    allergens = models.JSONField(default=list, blank=True)
    city = models.CharField(max_length=50, choices=[(c, c) for c in settings.CITIES], default='Bengaluru')
    address = models.TextField(blank=True)
    default_budget = models.DecimalField(max_digits=10, decimal_places=2, default=500.00)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['username']

    def __str__(self):
        return self.email

    def can_eat_dish(self, dish):
        """Check if user can eat a dish based on diet and allergens."""
        # Check diet compatibility
        if self.diet == 'veg' and dish.veg_type in ['nonveg', 'egg']:
            return False
        if self.diet == 'jain' and (dish.veg_type != 'veg' or not dish.jain_friendly):
            return False
        if self.diet == 'eggetarian' and dish.veg_type == 'nonveg':
            return False
        # nonveg can eat everything

        # Check allergens
        user_allergens = set(a.lower() for a in self.allergens)
        dish_allergens = set(a.lower() for a in dish.allergens)
        if user_allergens & dish_allergens:
            return False

        return True


class UserSession(models.Model):
    """Track user sessions for MCP token management."""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='sessions')
    token = models.CharField(max_length=255, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    is_active = models.BooleanField(default=True)

    class Meta:
        indexes = [
            models.Index(fields=['token']),
            models.Index(fields=['user', 'is_active']),
        ]