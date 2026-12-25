"""Restaurant API routes."""

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query

from twiggy.api.auth import get_current_user_dependency, get_default_coords_for_city
from twiggy.database import get_db
from twiggy.schemas import RestaurantResponse, RestaurantSearchParams, MenuResponse
from twiggy.services.restaurant_service import (
    RestaurantService,
    dish_matches_diet_allergens,
)

router = APIRouter(prefix="/api/restaurants", tags=["restaurants"])


def _normalize_allergens(allergens: Optional[List[str]]) -> List[str]:
    if not allergens:
        return []
    result: List[str] = []
    for item in allergens:
        for part in item.split(","):
            cleaned = part.strip().lower()
            if cleaned and cleaned not in result:
                result.append(cleaned)
    return result


@router.get("/search", response_model=List[RestaurantResponse])
async def search_restaurants(
    city: Optional[str] = Query(None),
    cuisine: Optional[str] = Query(None),
    min_rating: Optional[float] = Query(None),
    max_price: Optional[int] = Query(None),
    max_eta: Optional[int] = Query(None),
    diet: Optional[str] = Query(None),
    allergens: Optional[List[str]] = Query(None),
    is_open: Optional[bool] = Query(True),
    user_lat: Optional[float] = Query(None),
    user_lng: Optional[float] = Query(None),
    current_user=Depends(get_current_user_dependency),
):
    if user_lat is None and current_user.lat is not None:
        user_lat = current_user.lat
    if user_lng is None and current_user.lng is not None:
        user_lng = current_user.lng

    if user_lat is None or user_lng is None:
        user_lat, user_lng = get_default_coords_for_city(city or current_user.city)

    effective_diet = diet if diet is not None else current_user.diet.value
    merged_allergens = _normalize_allergens(list(current_user.allergens or []) + _normalize_allergens(allergens))

    params = RestaurantSearchParams(
        city=city,
        cuisine=cuisine,
        min_rating=min_rating,
        max_price=max_price,
        max_eta=max_eta,
        diet=effective_diet,
        allergens=merged_allergens,
        is_open=is_open,
    )

    async with get_db() as session:
        service = RestaurantService(session)
        restaurants = await service.search_restaurants(params, user_lat, user_lng)
    return restaurants


@router.get("/{restaurant_id}/menu", response_model=MenuResponse)
async def get_menu(
    restaurant_id: str,
    current_user=Depends(get_current_user_dependency),
):
    async with get_db() as session:
        service = RestaurantService(session)
        restaurant = await service.get_restaurant_with_menu(restaurant_id)

    if not restaurant:
        raise HTTPException(status_code=404, detail="Restaurant not found")

    filtered_dishes = [
        dish
        for dish in restaurant.dishes
        if dish_matches_diet_allergens(dish, current_user.diet.value, current_user.allergens)
    ]

    return {"restaurant": restaurant, "dishes": filtered_dishes}
