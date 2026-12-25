"""Pydantic schemas for request/response validation."""

from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, EmailStr, Field, ConfigDict, computed_field


class DietType(str):
    VEG = "veg"
    NONVEG = "nonveg"
    JAIN = "jain"
    EGGETARIAN = "eggetarian"


class OrderStatus(str):
    PLACED = "PLACED"
    ACCEPTED = "ACCEPTED"
    PREPARING = "PREPARING"
    OUT_FOR_DELIVERY = "OUT_FOR_DELIVERY"
    DELIVERED = "DELIVERED"
    CANCELLED = "CANCELLED"


# User schemas
class UserBase(BaseModel):
    email: EmailStr
    name: str = Field(..., min_length=1, max_length=100)
    address: Optional[str] = None
    lat: Optional[float] = None
    lng: Optional[float] = None
    city: Optional[str] = None
    diet: str = "veg"
    allergens: List[str] = []
    budget: int = 500


class UserCreate(UserBase):
    password: str = Field(..., min_length=8)


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserResponse(UserBase):
    model_config = ConfigDict(from_attributes=True)
    id: int
    created_at: datetime


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class TokenData(BaseModel):
    user_id: Optional[int] = None


class EvalTokenRequest(BaseModel):
    diet: str
    allergens: List[str] = []
    city: str
    budget: int = 500
    lat: Optional[float] = None
    lng: Optional[float] = None
    address: Optional[str] = None


class EvalTokenResponse(BaseModel):
    token: str


# Restaurant schemas
class RestaurantBase(BaseModel):
    id: str
    name: str
    city: str
    cuisine: str
    description: Optional[str] = None
    lat: float
    lng: float
    rating: float
    open_hours: str
    is_open: bool
    price_band: int


class RestaurantResponse(RestaurantBase):
    model_config = ConfigDict(from_attributes=True)
    eta_minutes: Optional[int] = None


class RestaurantSearchParams(BaseModel):
    city: Optional[str] = None
    cuisine: Optional[str] = None
    min_rating: Optional[float] = None
    max_price: Optional[int] = None
    max_eta: Optional[int] = None
    user_lat: Optional[float] = None
    user_lng: Optional[float] = None
    is_open: Optional[bool] = True
    diet: Optional[str] = None
    allergens: List[str] = []


# Dish schemas
class DishBase(BaseModel):
    id: str
    restaurant_id: str
    name: str
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: List[str]
    price: int
    prep_minutes: int
    rating: float


class DishResponse(DishBase):
    model_config = ConfigDict(from_attributes=True)


class MenuResponse(BaseModel):
    restaurant: RestaurantResponse
    dishes: List[DishResponse]


# Cart schemas
class CartItemBase(BaseModel):
    dish_id: str
    quantity: int = Field(1, ge=1)


class CartItemCreate(CartItemBase):
    pass


class CartItemUpdate(BaseModel):
    quantity: int = Field(..., ge=0)


class CartItemResponse(CartItemBase):
    model_config = ConfigDict(from_attributes=True)
    id: int
    dish: DishResponse


class CartResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    user_id: int
    items: List[CartItemResponse]
    created_at: datetime
    updated_at: datetime

    @computed_field
    @property
    def total(self) -> int:
        return sum(item.quantity * item.dish.price for item in self.items)


# Order schemas
class OrderItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    dish_id: str
    quantity: int
    price: int
    dish: DishResponse


class OrderResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    user_id: int
    restaurant_id: str
    status: str
    total_amount: int
    eta_minutes: int
    confirmation_id: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    items: List[OrderItemResponse]
    restaurant: Optional[RestaurantResponse] = None


class PreviewOrderResponse(BaseModel):
    confirmation_id: str
    order: OrderResponse
    expires_at: datetime


class PlaceOrderRequest(BaseModel):
    confirmation_id: str


# MCP Tool schemas
class SearchRestaurantsInput(BaseModel):
    city: Optional[str] = None
    cuisine: Optional[str] = None
    min_rating: Optional[float] = None
    max_price: Optional[int] = None
    max_eta: Optional[int] = None
    diet: Optional[str] = None
    allergens: List[str] = []


class SearchRestaurantsOutput(BaseModel):
    restaurants: List[RestaurantResponse]


class GetMenuInput(BaseModel):
    restaurant_id: str


class GetMenuOutput(BaseModel):
    restaurant: RestaurantResponse
    dishes: List[DishResponse]


class AddToCartInput(BaseModel):
    dish_id: str
    quantity: int = 1


class AddToCartOutput(BaseModel):
    cart: CartResponse


class ViewCartOutput(BaseModel):
    cart: CartResponse


class PreviewOrderOutput(BaseModel):
    confirmation_id: str
    order: OrderResponse
    expires_at: datetime


class PlaceOrderInput(BaseModel):
    confirmation_id: str


class PlaceOrderOutput(BaseModel):
    order: OrderResponse


class TrackOrderInput(BaseModel):
    order_id: int


class TrackOrderOutput(BaseModel):
    order: OrderResponse


class CancelOrderInput(BaseModel):
    order_id: int


class CancelOrderOutput(BaseModel):
    order: OrderResponse