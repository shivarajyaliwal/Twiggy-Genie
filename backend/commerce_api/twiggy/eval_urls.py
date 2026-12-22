"""
URL patterns for eval endpoints.
"""
from django.urls import path
from twiggy.users.views import EvalTokenView

urlpatterns = [
    path('token/', EvalTokenView.as_view(), name='eval-token'),
]