"""Restaurant and dish search service."""

import math
from typing import List, Optional, Tuple

from sqlalchemy import select, and_, or_, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from twiggy.models import Restaurant, Dish, DietType
from twiggy.schemas import RestaurantSearchParams


EARTH_RADIUS_KM = 6371.0
AVG_SPEED_KMH = 25.0  # Average delivery speed in km/h


def haversine_distance(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Calculate distance between two points in km using Haversine formula."""
    lat1_rad = math.radians(lat1)
    lng1_rad = math.radians(lng1)
    lat2_rad = math.radians(lat2)
    lng2_rad = math.radians(lng2)

    dlat = lat2_rad - lat1_rad
    dlng = lng2_rad - lng1_rad

    a = math.sin(dlat / 2) ** 2 + math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(dlng / 2) ** 2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return EARTH_RADIUS_KM * c


def calculate_travel_time_km(distance_km: float) -> int:
    """Calculate travel time in minutes based on distance."""
    if distance_km <= 0:
        return 0
    hours = distance_km / AVG_SPEED_KMH
    return math.ceil(hours * 60)


class RestaurantService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def search_restaurants(
        self,
        params: RestaurantSearchParams,
        user_lat: Optional[float] = None,
        user_lng: Optional[float] = None,
    ) -> List[Restaurant]:
        query = select(Restaurant).options(selectinload(Restaurant.dishes))

        conditions = []

        if params.city:
            conditions.append(Restaurant.city.ilike(f"%{params.city}%"))
        if params.cuisine:
            conditions.append(Restaurant.cuisine.ilike(f"%{params.cuisine}%"))
        if params.min_rating:
            conditions.append(Restaurant.rating >= params.min_rating)
        if params.is_open is not None:
            conditions.append(Restaurant.is_open == params.is_open)

        if conditions:
            query = query.where(and_(*conditions))

        # Apply price band filter (price_band 1-4, roughly mapping to price ranges)
        if params.max_price:
            # Rough mapping: band 1 = ~100, band 2 = ~200, band 3 = ~300, band 4 = ~500+
            max_band = min(4, max(1, (params.max_price + 99) // 100))
            conditions.append(Restaurant.price_band <= max_band)

        result = await self.session.execute(query)
        restaurants = result.scalars().all()

        # Post-filter for diet, allergens, and ETA
        filtered = []
        for restaurant in restaurants:
            if not self._restaurant_matches_diet_allergens(restaurant, params.diet, params.allergens):
                continue

            if params.max_eta and user_lat and user_lng:
                distance = haversine_distance(user_lat, user_lng, restaurant.lat, restaurant.lng)
                travel_time = calculate_travel_time_km(distance)
                # Check if any dish can meet the ETA
                min_prep = min((d.prep_minutes for d in restaurant.dishes), default=30)
                if min_prep + travel_time > params.max_eta:
                    continue

            filtered.append(restaurant)

        return filtered

    def _restaurant_matches_diet_allergens(
        self, restaurant: Restaurant, diet: Optional[str], allergens: List[str]
    ) -> bool:
        if not restaurant.dishes:
            return False

        # Check if restaurant has at least one dish matching diet
        diet_ok = False
        for dish in restaurant.dishes:
            if diet:
                if diet == "veg" and dish.veg_type != "veg":
                    continue
                elif diet == "jain" and not dish.jain_friendly:
                    continue
                elif diet == "eggetarian" and dish.veg_type not in ["veg", "egg"]:
                    continue
                elif diet == "nonveg" and dish.veg_type == "veg":
                    continue
            # Check allergens
            if allergens and any(a in dish.allergens for a in allergens):
                continue
            diet_ok = True
            break

        return diet_ok

    async def get_restaurant_with_menu(self, restaurant_id: str) -> Optional[Restaurant]:
        query = (
            select(Restaurant)
            .options(selectinload(Restaurant.dishes))
            .where(Restaurant.id == restaurant_id)
        )
        result = await self.session.execute(query)
        return result.scalar_one_or_none()

    async def get_dish(self, dish_id: str) -> Optional[Dish]:
        query = select(Dish).where(Dish.id == dish_id)
        result = await self.session.execute(query)
        return result.scalar_one_or_none()

    async def calculate_eta(self, restaurant: Restaurant, user_lat: float, user_lng: float) -> int:
        distance = haversine_distance(user_lat, user_lng, restaurant.lat, restaurant.lng)
        travel_time = calculate_travel_time_km(distance)
        min_prep = min((d.prep_minutes for d in restaurant.dishes), default=30)
        return min_prep + travel_time