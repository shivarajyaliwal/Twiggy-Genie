"""Restaurant API routes."""

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from twiggy.database import get_session
from twiggy.auth import get_current_user
from twiggy.schemas import RestaurantResponse, RestaurantSearchParams, MenuResponse
from twiggy.services.restaurant_service import RestaurantService

router = APIRouter(prefix="/api/restaurants", tags=["restaurants"])


@router.get("/search", response_model=List[RestaurantResponse])
async def search_restaurants(
    city: Optional[str] = Query(None),
    cuisine: Optional[str] = Query(None),
    min_rating: Optional[float] = Query(None),
    max_price: Optional[int] = Query(None),
    max_eta: Optional[int] = Query(None),
    diet: Optional[str] = Query(None),
    allergens: List[str] = Query([]),
    is_open: Optional[bool] = Query(True),
    user_lat: Optional[float] = Query(None),
    user_lng: Optional[float] = Query(None),
    current_user=Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    # Use user's location if not provided
    if user_lat is None and current_user.lat:
        user_lat = current_user.lat
    if user_lng is None and current_user.lng:
        user_lng = current_user.lng

    # Use user's diet/allergens if not provided
    if diet is None:
        diet = current_user.diet.value
    if not allergens:
        allergens = current_user.allergens

    params = RestaurantSearchParams(
        city=city,
        cuisine=cuisine,
        min_rating=min_rating,
        max_price=max_price,
        max_eta=max_eta,
        diet=diet,
        allergens=allergens,
        is_open=is_open,
    )

    service = RestaurantService(session)
    restaurants = await service.search_restaurants(params, user_lat, user_lng)
    return restaurants


@router.get("/{restaurant_id}/menu", response_model=MenuResponse)
async def get_menu(
    restaurant_id: str,
    current_user=Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    service = RestaurantService(session)
    restaurant = await service.get_restaurant_with_menu(restaurant_id)

    if not restaurant:
        raise HTTPException(status_code=404, detail="Restaurant not found")

    # Filter dishes based on user's diet and allergens
    filtered_dishes = []
    for dish in restaurant.dishes:
        if current_user.diet.value == "veg" and dish.veg_type != "veg":
            continue
        elif current_user.diet.value == "jain" and not dish.jain_friendly:
            continue
        elif current_user.diet.value == "eggetarian" and dish.veg_type not in ["veg", "egg"]:
            continue
        elif current_user.diet.value == "nonveg" and dish.veg_type == "veg":
            continue

        if current_user.allergens and any(a in dish.allergens for a in current_user.allergens):
            continue

        filtered_dishes.append(dish)

    return {"restaurant": restaurant, "dishes": filtered_dishes}