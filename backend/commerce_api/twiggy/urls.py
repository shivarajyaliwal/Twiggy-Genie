"""
URL configuration for Twiggy Commerce API.
"""
from django.contrib import admin
from django.urls import path, include
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
    path('api/docs/', SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),
    path('api/auth/', include('twiggy.users.urls')),
    path('api/restaurants/', include('twiggy.restaurants.urls')),
    path('api/orders/', include('twiggy.orders.urls')),
    path('api/eval/', include('twiggy.eval_urls')),
]