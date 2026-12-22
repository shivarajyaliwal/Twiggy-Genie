"""
URL patterns for restaurants and dishes.
"""
from django.urls import path
from .views import RestaurantSearchView, RestaurantDetailView, DishDetailView

urlpatterns = [
    path('', RestaurantSearchView.as_view(), name='restaurant-search'),
    path('<str:id>/', RestaurantDetailView.as_view(), name='restaurant-detail'),
    path('dishes/<str:id>/', DishDetailView.as_view(), name='dish-detail'),
]