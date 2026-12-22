"""
URL patterns for user authentication and profile.
"""
from django.urls import path
from .views import RegisterView, LoginView, ProfileView, EvalTokenView

urlpatterns = [
    path('register/', RegisterView.as_view(), name='register'),
    path('login/', LoginView.as_view(), name='login'),
    path('profile/', ProfileView.as_view(), name='profile'),
    path('token/', EvalTokenView.as_view(), name='eval-token'),
]