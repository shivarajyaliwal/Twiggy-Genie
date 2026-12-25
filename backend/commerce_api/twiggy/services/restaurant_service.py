"""Restaurant and dish search service."""

import math
from typing import List, Optional

from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from twiggy.models import Restaurant, Dish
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


def dish_matches_diet(dish: Dish, diet: Optional[str]) -> bool:
    """Check whether a dish satisfies a user's dietary preference."""
    if not diet:
        return True
    diet_val = diet.strip().lower()
    veg_type = (dish.veg_type or "").strip().lower()

    if diet_val == "veg":
        return veg_type == "veg"
    if diet_val == "jain":
        return bool(dish.jain_friendly) and veg_type == "veg"
    if diet_val == "eggetarian":
        return veg_type in ("veg", "egg")
    # nonveg users can order veg, egg, and nonveg dishes
    return True


def dish_has_allergen(dish: Dish, allergens: Optional[List[str]]) -> Optional[str]:
    """Return the first matching allergen found in the dish, or None if safe."""
    if not allergens:
        return None
    blocked = {a.strip().lower() for a in allergens if a and a.strip()}
    if not blocked:
        return None
    for dish_allergen in (dish.allergens or []):
        if dish_allergen and dish_allergen.strip().lower() in blocked:
            return dish_allergen
    return None


def dish_matches_diet_allergens(
    dish: Dish, diet: Optional[str], allergens: Optional[List[str]]
) -> bool:
    return dish_matches_diet(dish, diet) and dish_has_allergen(dish, allergens) is None


class RestaurantService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def search_restaurants(
        self,
        params: RestaurantSearchParams,
        user_lat: Optional[float] = None,
        user_lng: Optional[float] = None,
    ) -> List[dict]:
        query = select(Restaurant).options(selectinload(Restaurant.dishes))

        conditions = []

        if params.city:
            conditions.append(Restaurant.city.ilike(f"%{params.city.strip()}%"))
        if params.cuisine:
            conditions.append(Restaurant.cuisine.ilike(f"%{params.cuisine.strip()}%"))
        if params.min_rating is not None:
            conditions.append(Restaurant.rating >= params.min_rating)
        if params.is_open is not None:
            conditions.append(Restaurant.is_open == params.is_open)

        if conditions:
            query = query.where(and_(*conditions))

        query = query.order_by(Restaurant.rating.desc(), Restaurant.id.asc())

        result = await self.session.execute(query)
        restaurants = result.scalars().all()

        filtered: List[dict] = []
        for restaurant in restaurants:
            safe_dishes = [
                d
                for d in restaurant.dishes
                if dish_matches_diet_allergens(d, params.diet, params.allergens)
            ]
            if not safe_dishes:
                continue

            if params.max_price is not None:
                affordable = [d for d in safe_dishes if d.price <= params.max_price]
                if not affordable:
                    continue
                eligible_dishes = affordable
            else:
                eligible_dishes = safe_dishes

            eta_minutes: Optional[int] = None
            if user_lat is not None and user_lng is not None:
                distance = haversine_distance(user_lat, user_lng, restaurant.lat, restaurant.lng)
                travel_time = calculate_travel_time_km(distance)
                min_prep = min(d.prep_minutes for d in eligible_dishes)
                eta_minutes = min_prep + travel_time

                if params.max_eta is not None and eta_minutes > params.max_eta:
                    continue

            filtered.append(
                {
                    "id": restaurant.id,
                    "name": restaurant.name,
                    "city": restaurant.city,
                    "cuisine": restaurant.cuisine,
                    "description": restaurant.description,
                    "lat": restaurant.lat,
                    "lng": restaurant.lng,
                    "rating": restaurant.rating,
                    "open_hours": restaurant.open_hours,
                    "is_open": restaurant.is_open,
                    "price_band": restaurant.price_band,
                    "eta_minutes": eta_minutes,
                }
            )

        return filtered

    def _restaurant_matches_diet_allergens(
        self, restaurant: Restaurant, diet: Optional[str], allergens: List[str]
    ) -> bool:
        return any(
            dish_matches_diet_allergens(dish, diet, allergens)
            for dish in restaurant.dishes
        )

    async def get_restaurant_with_menu(self, restaurant_id: str) -> Optional[Restaurant]:
        query = (
            select(Restaurant)
            .options(selectinload(Restaurant.dishes))
            .where(Restaurant.id == restaurant_id)
        )
        result = await self.session.execute(query)
        return result.scalar_one_or_none()

    async def get_dish(self, dish_id: str) -> Optional[Dish]:
        query = select(Dish).options(selectinload(Dish.restaurant)).where(Dish.id == dish_id)
        result = await self.session.execute(query)
        return result.scalar_one_or_none()

    async def calculate_eta(self, restaurant: Restaurant, user_lat: float, user_lng: float) -> int:
        distance = haversine_distance(user_lat, user_lng, restaurant.lat, restaurant.lng)
        travel_time = calculate_travel_time_km(distance)
        min_prep = min((d.prep_minutes for d in restaurant.dishes), default=30)
        return min_prep + travel_time
