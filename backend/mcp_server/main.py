"""
Twiggy MCP Server - Streamable HTTP MCP server exposing food ordering tools.
"""
import os
import httpx
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, HttpUrl
from pydantic_settings import BaseSettings
from fastapi import FastAPI, HTTPException, Depends, Header, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from mcp.server.fastmcp import FastMCP
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class Settings(BaseSettings):
    COMMERCE_API_URL: str = "http://localhost:8000"
    MCP_SERVER_HOST: str = "0.0.0.0"
    MCP_SERVER_PORT: int = 8001
    JWT_SECRET: str = "dev-secret-key-change-in-production"
    JWT_ALGORITHM: str = "HS256"

    class Config:
        env_file = ".env"


settings = Settings()

# HTTP client for calling Commerce API
http_client = httpx.AsyncClient(base_url=settings.COMMERCE_API_URL, timeout=30.0)

# MCP Server
mcp = FastMCP("Twiggy Genie")

# Security
security = HTTPBearer(auto_error=False)


# ==================== Pydantic Models for Tool Inputs/Outputs ====================

class SearchRestaurantsInput(BaseModel):
    city: Optional[str] = Field(None, description="City to search in (Bengaluru, Mumbai, Delhi, Hyderabad, Chennai, Pune)")
    cuisine: Optional[str] = Field(None, description="Cuisine type to filter by")
    veg_only: bool = Field(False, description="Only show restaurants with vegetarian options")
    jain_friendly: bool = Field(False, description="Only show restaurants with Jain-friendly options")
    max_price: Optional[float] = Field(None, description="Maximum price band (1-4)")
    min_rating: Optional[float] = Field(None, description="Minimum rating (1-5)")
    max_eta: Optional[int] = Field(None, description="Maximum delivery ETA in minutes")
    is_open: bool = Field(True, description="Only show currently open restaurants")


class RestaurantSummary(BaseModel):
    id: str
    name: str
    city: str
    cuisine: str
    rating: float
    price_band: int
    is_currently_open: bool
    delivery_eta_range: Optional[Dict[str, int]] = None


class SearchRestaurantsOutput(BaseModel):
    restaurants: List[RestaurantSummary]
    count: int


class GetMenuInput(BaseModel):
    restaurant_id: str = Field(..., description="Restaurant ID (e.g., R001)")


class DishInfo(BaseModel):
    id: str
    name: str
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: List[str]
    price: float
    prep_minutes: int
    rating: float
    delivery_eta: Optional[int] = None


class GetMenuOutput(BaseModel):
    restaurant_id: str
    restaurant_name: str
    dishes: List[DishInfo]


class AddToCartInput(BaseModel):
    dish_id: str = Field(..., description="Dish ID (e.g., D0001)")
    quantity: int = Field(1, ge=1, description="Quantity to add")


class CartItemOutput(BaseModel):
    id: int
    dish_id: str
    dish_name: str
    dish_price: float
    dish_veg_type: str
    dish_allergens: List[str]
    dish_jain_friendly: bool
    dish_spice_level: int
    restaurant_name: str
    restaurant_id: str
    quantity: int
    subtotal: float


class CartOutput(BaseModel):
    items: List[CartItemOutput]
    total: float
    item_count: int
    restaurant_id: Optional[str] = None
    restaurant_name: Optional[str] = None


class PreviewOrderOutput(BaseModel):
    confirmation_id: str
    expires_at: datetime
    order_summary: Dict[str, Any]
    total: float
    estimated_delivery_time: datetime
    requires_confirmation: bool


class PlaceOrderInput(BaseModel):
    confirmation_id: str = Field(..., description="Confirmation ID from preview_order")


class OrderOutput(BaseModel):
    id: str
    restaurant: str
    restaurant_name: str
    status: str
    status_display: str
    items: List[Dict[str, Any]]
    subtotal: float
    delivery_fee: float
    tax: float
    total: float
    delivery_address: str
    estimated_delivery_time: datetime
    placed_at: datetime
    can_cancel: bool


class TrackOrderOutput(BaseModel):
    order_id: str
    status: str
    status_display: str
    estimated_delivery_time: datetime
    delivered_at: Optional[datetime] = None
    status_history: List[Dict[str, Any]]


class CancelOrderOutput(BaseModel):
    message: str


# ==================== Authentication ====================

async def get_current_user_token(credentials: HTTPAuthorizationCredentials = Depends(security)) -> str:
    """Extract and validate bearer token."""
    if not credentials:
        raise HTTPException(status_code=401, detail="Missing authentication token")
    return credentials.credentials


async def make_authenticated_request(
    method: str,
    path: str,
    token: str,
    json_data: Optional[Dict] = None,
    params: Optional[Dict] = None
) -> httpx.Response:
    """Make authenticated request to Commerce API."""
    headers = {"Authorization": f"Bearer {token}"}
    response = await http_client.request(method, path, headers=headers, json=json_data, params=params)
    return response


# ==================== MCP Tools ====================

@mcp.tool()
async def search_restaurants(
    city: Optional[str] = None,
    cuisine: Optional[str] = None,
    veg_only: bool = False,
    jain_friendly: bool = False,
    max_price: Optional[float] = None,
    min_rating: Optional[float] = None,
    max_eta: Optional[int] = None,
    is_open: bool = True,
    token: str = ""
) -> SearchRestaurantsOutput:
    """
    Search for restaurants with various filters.

    Filters:
    - city: Bengaluru, Mumbai, Delhi, Hyderabad, Chennai, Pune
    - cuisine: South Indian, Chinese, Biryani, Street Food, Healthy, Desserts, North Indian, Seafood
    - veg_only: Only restaurants with vegetarian dishes
    - jain_friendly: Only restaurants with Jain-friendly dishes
    - max_price: Maximum price band (1-4)
    - min_rating: Minimum rating (1-5)
    - max_eta: Maximum delivery ETA in minutes
    - is_open: Only currently open restaurants
    """
    params = {}
    if city:
        params['city'] = city
    if cuisine:
        params['cuisine'] = cuisine
    if veg_only:
        params['veg_only'] = 'true'
    if jain_friendly:
        params['jain_friendly'] = 'true'
    if max_price:
        params['max_price'] = str(max_price)
    if min_rating:
        params['min_rating'] = str(min_rating)
    if max_eta:
        params['max_eta'] = str(max_eta)
    if is_open:
        params['is_open'] = 'true'

    response = await make_authenticated_request("GET", "/api/restaurants/", token, params=params)

    if response.status_code != 200:
        raise HTTPException(status_code=response.status_code, detail="Failed to search restaurants")

    data = response.json()
    restaurants = data.get('results', data) if isinstance(data, dict) else data

    return SearchRestaurantsOutput(
        restaurants=[
            RestaurantSummary(
                id=r['id'],
                name=r['name'],
                city=r['city'],
                cuisine=r['cuisine'],
                rating=float(r['rating']),
                price_band=r['price_band'],
                is_currently_open=r.get('is_currently_open', True),
                delivery_eta_range=r.get('delivery_eta_range'),
            )
            for r in restaurants
        ],
        count=len(restaurants)
    )


@mcp.tool()
async def get_menu(restaurant_id: str, token: str = "") -> GetMenuOutput:
    """
    Get the full menu for a restaurant.

    Args:
        restaurant_id: Restaurant ID (e.g., R001)
    """
    response = await make_authenticated_request("GET", f"/api/restaurants/{restaurant_id}/", token)

    if response.status_code == 404:
        raise HTTPException(status_code=404, detail="Restaurant not found")
    if response.status_code != 200:
        raise HTTPException(status_code=response.status_code, detail="Failed to get menu")

    data = response.json()

    return GetMenuOutput(
        restaurant_id=data['id'],
        restaurant_name=data['name'],
        dishes=[
            DishInfo(
                id=d['id'],
                name=d['name'],
                veg_type=d['veg_type'],
                jain_friendly=d['jain_friendly'],
                spice_level=d['spice_level'],
                allergens=d['allergens'],
                price=float(d['price']),
                prep_minutes=d['prep_minutes'],
                rating=float(d['rating']),
                delivery_eta=d.get('delivery_eta'),
            )
            for d in data.get('dishes', [])
        ]
    )


@mcp.tool()
async def add_to_cart(dish_id: str, quantity: int = 1, token: str = "") -> CartOutput:
    """
    Add a dish to the user's cart.

    Guardrails enforced:
    - Dish must match user's diet (veg/jain/eggetarian/nonveg)
    - Dish must not contain user's allergens
    - Restaurant must be open
    - Cart can only contain items from one restaurant at a time

    Args:
        dish_id: Dish ID (e.g., D0001)
        quantity: Quantity to add (default: 1)
    """
    response = await make_authenticated_request("POST", "/api/orders/cart/add/", token, json_data={"dish_id": dish_id, "quantity": quantity})

    if response.status_code == 400:
        error_data = response.json()
        raise HTTPException(status_code=400, detail=error_data.get('error', 'Failed to add to cart'))
    if response.status_code != 201 and response.status_code != 200:
        raise HTTPException(status_code=response.status_code, detail="Failed to add to cart")

    data = response.json()
    return _parse_cart_response(data)


@mcp.tool()
async def view_cart(token: str = "") -> CartOutput:
    """View the current cart contents."""
    response = await make_authenticated_request("GET", "/api/orders/cart/", token)

    if response.status_code != 200:
        raise HTTPException(status_code=response.status_code, detail="Failed to view cart")

    data = response.json()
    return _parse_cart_response(data)


def _parse_cart_response(data: Dict) -> CartOutput:
    """Parse cart response from Commerce API."""
    return CartOutput(
        items=[
            CartItemOutput(
                id=item['id'],
                dish_id=item['dish'],
                dish_name=item['dish_name'],
                dish_price=float(item['dish_price']),
                dish_veg_type=item['dish_veg_type'],
                dish_allergens=item['dish_allergens'],
                dish_jain_friendly=item['dish_jain_friendly'],
                dish_spice_level=item['dish_spice_level'],
                restaurant_name=item['restaurant_name'],
                restaurant_id=item['restaurant_id'],
                quantity=item['quantity'],
                subtotal=float(item['subtotal']),
            )
            for item in data.get('items', [])
        ],
        total=float(data.get('total', 0)),
        item_count=data.get('item_count', 0),
        restaurant_id=data.get('restaurant_id'),
        restaurant_name=data.get('restaurant_name'),
    )


@mcp.tool()
async def preview_order(token: str = "") -> PreviewOrderOutput:
    """
    Preview the order and get a confirmation ID.

    Returns a confirmation ID that must be used with place_order within 10 minutes.
    Shows order summary with total, estimated delivery time, and whether confirmation is required.
    """
    response = await make_authenticated_request("POST", "/api/orders/cart/preview/", token)

    if response.status_code == 400:
        error_data = response.json()
        raise HTTPException(status_code=400, detail=error_data.get('error', 'Failed to preview order'))
    if response.status_code != 200:
        raise HTTPException(status_code=response.status_code, detail="Failed to preview order")

    data = response.json()

    return PreviewOrderOutput(
        confirmation_id=data['confirmation_id'],
        expires_at=datetime.fromisoformat(data['expires_at'].replace('Z', '+00:00')),
        order_summary=data['order_summary'],
        total=float(data['total']),
        estimated_delivery_time=datetime.fromisoformat(data['estimated_delivery_time'].replace('Z', '+00:00')),
        requires_confirmation=data['requires_confirmation'],
    )


@mcp.tool()
async def place_order(confirmation_id: str, token: str = "") -> OrderOutput:
    """
    Place the order using a confirmation ID from preview_order.

    The confirmation ID must be valid and not expired (10 minutes TTL).
    Order will fail if restaurant is no longer open.

    Args:
        confirmation_id: Confirmation ID from preview_order
    """
    response = await make_authenticated_request("POST", "/api/orders/cart/place/", token, json_data={"confirmation_id": confirmation_id})

    if response.status_code == 400:
        error_data = response.json()
        raise HTTPException(status_code=400, detail=error_data.get('error', 'Failed to place order'))
    if response.status_code != 201:
        raise HTTPException(status_code=response.status_code, detail="Failed to place order")

    data = response.json()
    return _parse_order_response(data)


def _parse_order_response(data: Dict) -> OrderOutput:
    """Parse order response from Commerce API."""
    return OrderOutput(
        id=data['id'],
        restaurant=data['restaurant'],
        restaurant_name=data['restaurant_name'],
        status=data['status'],
        status_display=data['status_display'],
        items=data['items'],
        subtotal=float(data['subtotal']),
        delivery_fee=float(data['delivery_fee']),
        tax=float(data['tax']),
        total=float(data['total']),
        delivery_address=data['delivery_address'],
        estimated_delivery_time=datetime.fromisoformat(data['estimated_delivery_time'].replace('Z', '+00:00')),
        placed_at=datetime.fromisoformat(data['placed_at'].replace('Z', '+00:00')),
        can_cancel=data['can_cancel'],
    )


@mcp.tool()
async def track_order(order_id: str, token: str = "") -> TrackOrderOutput:
    """
    Track an order's status and delivery progress.

    Args:
        order_id: Order UUID
    """
    response = await make_authenticated_request("GET", f"/api/orders/{order_id}/track/", token)

    if response.status_code == 404:
        raise HTTPException(status_code=404, detail="Order not found")
    if response.status_code != 200:
        raise HTTPException(status_code=response.status_code, detail="Failed to track order")

    data = response.json()

    return TrackOrderOutput(
        order_id=data['order_id'],
        status=data['status'],
        status_display=data['status_display'],
        estimated_delivery_time=datetime.fromisoformat(data['estimated_delivery_time'].replace('Z', '+00:00')) if data.get('estimated_delivery_time') else None,
        delivered_at=datetime.fromisoformat(data['delivered_at'].replace('Z', '+00:00')) if data.get('delivered_at') else None,
        status_history=data['status_history'],
    )


@mcp.tool()
async def cancel_order(order_id: str, token: str = "") -> CancelOrderOutput:
    """
    Cancel an order if it hasn't been delivered yet.

    Args:
        order_id: Order UUID
    """
    response = await make_authenticated_request("POST", f"/api/orders/{order_id}/cancel/", token)

    if response.status_code == 404:
        raise HTTPException(status_code=404, detail="Order not found")
    if response.status_code == 400:
        error_data = response.json()
        raise HTTPException(status_code=400, detail=error_data.get('error', 'Cannot cancel order'))
    if response.status_code != 200:
        raise HTTPException(status_code=response.status_code, detail="Failed to cancel order")

    data = response.json()
    return CancelOrderOutput(message=data.get('message', 'Order cancelled'))


# ==================== FastAPI App for HTTP Transport ====================

app = FastAPI(title="Twiggy MCP Server", version="1.0.0")

# Mount MCP SSE endpoint
mcp_app = mcp.streamable_http_app()
app.mount("/mcp", mcp_app)


@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": "twiggy-mcp-server"}


@app.on_event("shutdown")
async def shutdown_event():
    await http_client.aclose()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=settings.MCP_SERVER_HOST, port=settings.MCP_SERVER_PORT)