"""
URL patterns for cart and orders.
"""
from django.urls import path
from .views import (
    CartView, AddToCartView, UpdateCartItemView,
    PreviewOrderView, PlaceOrderView,
    OrderListView, OrderDetailView, TrackOrderView, CancelOrderView
)

urlpatterns = [
    path('cart/', CartView.as_view(), name='cart'),
    path('cart/add/', AddToCartView.as_view(), name='add-to-cart'),
    path('cart/items/<int:item_id>/', UpdateCartItemView.as_view(), name='update-cart-item'),
    path('cart/preview/', PreviewOrderView.as_view(), name='preview-order'),
    path('cart/place/', PlaceOrderView.as_view(), name='place-order'),
    path('', OrderListView.as_view(), name='order-list'),
    path('<uuid:id>/', OrderDetailView.as_view(), name='order-detail'),
    path('<uuid:id>/track/', TrackOrderView.as_view(), name='track-order'),
    path('<uuid:id>/cancel/', CancelOrderView.as_view(), name='cancel-order'),
]