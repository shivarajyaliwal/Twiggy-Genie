"""
Views for restaurant search and menu retrieval.
"""
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.views import APIView
from django.db.models import Q, Min, Max
from .models import Restaurant, Dish
from .serializers import RestaurantListSerializer, RestaurantDetailSerializer, RestaurantSearchSerializer, DishSerializer


class RestaurantSearchView(APIView):
    """Search restaurants with filters."""

    def get(self, request):
        serializer = RestaurantSearchSerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        params = serializer.validated_data

        queryset = Restaurant.objects.all()

        # Filter by city
        if params.get('city'):
            queryset = queryset.filter(city=params['city'])

        # Filter by cuisine
        if params.get('cuisine'):
            queryset = queryset.filter(cuisine__icontains=params['cuisine'])

        # Filter by open status
        if params.get('is_open', True):
            queryset = queryset.filter(is_open=True)
            # Further filter by current time
            queryset = [r for r in queryset if r.is_currently_open()]
            # Convert back to queryset-like for further filtering
            if isinstance(queryset, list):
                ids = [r.id for r in queryset]
                queryset = Restaurant.objects.filter(id__in=ids)

        # Filter by price band
        if params.get('max_price'):
            # Price band 1-4 roughly maps to price ranges
            max_band = min(4, max(1, int(float(params['max_price']) / 200)))
            queryset = queryset.filter(price_band__lte=max_band)

        # Filter by rating
        if params.get('min_rating'):
            queryset = queryset.filter(rating__gte=params['min_rating'])

        # Filter by ETA
        if params.get('max_eta') and request.user.is_authenticated:
            user = request.user
            if user.latitude and user.longitude:
                restaurant_ids = []
                for r in queryset:
                    travel_time = r.calculate_travel_time_minutes(user.latitude, user.longitude)
                    dishes = r.dishes.all()
                    if dishes.exists():
                        min_prep = dishes.order_by('prep_minutes').first().prep_minutes
                        if min_prep + travel_time <= params['max_eta']:
                            restaurant_ids.append(r.id)
                queryset = queryset.filter(id__in=restaurant_ids)

        # Filter by dietary preferences (veg_only, jain_friendly)
        if params.get('veg_only') or params.get('jain_friendly'):
            restaurant_ids = []
            for r in queryset:
                dishes = r.dishes.all()
                if params.get('jain_friendly'):
                    if dishes.filter(veg_type='veg', jain_friendly=True).exists():
                        restaurant_ids.append(r.id)
                elif params.get('veg_only'):
                    if dishes.filter(veg_type='veg').exists():
                        restaurant_ids.append(r.id)
            queryset = queryset.filter(id__in=restaurant_ids)

        # Order by rating desc
        queryset = queryset.order_by('-rating')

        page = self.paginate_queryset(queryset, request)
        if page is not None:
            serializer = RestaurantListSerializer(page, many=True, context={'request': request})
            return self.get_paginated_response(serializer.data)

        serializer = RestaurantListSerializer(queryset, many=True, context={'request': request})
        return Response(serializer.data)

    def paginate_queryset(self, queryset, request):
        from rest_framework.pagination import PageNumberPagination
        paginator = PageNumberPagination()
        paginator.page_size = 20
        return paginator.paginate_queryset(queryset, request)

    def get_paginated_response(self, data):
        from rest_framework.pagination import PageNumberPagination
        from rest_framework.response import Response
        paginator = PageNumberPagination()
        paginator.page_size = 20
        return paginator.get_paginated_response(data)


class RestaurantDetailView(generics.RetrieveAPIView):
    """Get restaurant details with full menu."""
    queryset = Restaurant.objects.all()
    serializer_class = RestaurantDetailSerializer
    lookup_field = 'id'

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context['request'] = self.request
        return context


class DishDetailView(generics.RetrieveAPIView):
    """Get a single dish details."""
    queryset = Dish.objects.all()
    serializer_class = DishSerializer
    lookup_field = 'id'

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context['request'] = self.request
        return context