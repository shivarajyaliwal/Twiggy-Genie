"""Twiggy MCP Server - Exposes commerce tools via MCP protocol."""

import json
from contextlib import asynccontextmanager
from typing import Any, Dict, List, Optional

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from mcp.server import Server
from mcp.server.sse import SseServerTransport
from mcp.types import Tool, TextContent
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict
import httpx


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    commerce_api_url: str = "http://localhost:8000"
    secret_key: str = "dev-secret-change-in-production"
    algorithm: str = "HS256"


settings = Settings()

# HTTP client for commerce API
http_client: Optional[httpx.AsyncClient] = None

# MCP Server
mcp_server = Server("twiggy-mcp")

# Auth
security = HTTPBearer(auto_error=False)


class UserContext:
    def __init__(self, user_id: int, token: str):
        self.user_id = user_id
        self.token = token


async def get_user_context(credentials: HTTPAuthorizationCredentials = Depends(security)) -> UserContext:
    if not credentials:
        raise HTTPException(status_code=401, detail="Missing authorization header")

    try:
        payload = jwt.decode(credentials.credentials, settings.secret_key, algorithms=[settings.algorithm])
        user_id = payload.get("sub")
        if not user_id:
            raise HTTPException(status_code=401, detail="Invalid token")
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")

    return UserContext(user_id=user_id, token=credentials.credentials)


async def call_commerce_api(
    method: str,
    path: str,
    token: str,
    json_data: Optional[Dict] = None,
    params: Optional[Dict] = None,
) -> Any:
    headers = {"Authorization": f"Bearer {token}"}
    url = f"{settings.commerce_api_url}{path}"

    async with http_client.stream(method, url, headers=headers, json=json_data, params=params) as response:
        if response.status_code >= 400:
            error_text = await response.aread()
            raise HTTPException(status_code=response.status_code, detail=error_text.decode())
        return await response.json()


# MCP Tool Definitions
@mcp_server.list_tools()
async def list_tools() -> List[Tool]:
    return [
        Tool(
            name="search_restaurants",
            description="Search for restaurants with filters",
            inputSchema={
                "type": "object",
                "properties": {
                    "city": {"type": "string", "description": "City name"},
                    "cuisine": {"type": "string", "description": "Cuisine type"},
                    "min_rating": {"type": "number", "description": "Minimum rating (1-5)"},
                    "max_price": {"type": "integer", "description": "Maximum price per dish"},
                    "max_eta": {"type": "integer", "description": "Maximum ETA in minutes"},
                    "diet": {"type": "string", "description": "Diet: veg, nonveg, jain, eggetarian"},
                    "allergens": {"type": "array", "items": {"type": "string"}, "description": "Allergens to avoid"},
                },
            },
        ),
        Tool(
            name="get_menu",
            description="Get menu for a restaurant",
            inputSchema={
                "type": "object",
                "properties": {
                    "restaurant_id": {"type": "string", "description": "Restaurant ID"},
                },
                "required": ["restaurant_id"],
            },
        ),
        Tool(
            name="add_to_cart",
            description="Add a dish to the cart",
            inputSchema={
                "type": "object",
                "properties": {
                    "dish_id": {"type": "string", "description": "Dish ID"},
                    "quantity": {"type": "integer", "description": "Quantity", "default": 1},
                },
                "required": ["dish_id"],
            },
        ),
        Tool(
            name="view_cart",
            description="View current cart contents",
            inputSchema={"type": "object", "properties": {}},
        ),
        Tool(
            name="preview_order",
            description="Preview order with confirmation ID",
            inputSchema={"type": "object", "properties": {}},
        ),
        Tool(
            name="place_order",
            description="Place order using confirmation ID",
            inputSchema={
                "type": "object",
                "properties": {
                    "confirmation_id": {"type": "string", "description": "Confirmation ID from preview_order"},
                },
                "required": ["confirmation_id"],
            },
        ),
        Tool(
            name="track_order",
            description="Track order status",
            inputSchema={
                "type": "object",
                "properties": {
                    "order_id": {"type": "integer", "description": "Order ID"},
                },
                "required": ["order_id"],
            },
        ),
        Tool(
            name="cancel_order",
            description="Cancel an order",
            inputSchema={
                "type": "object",
                "properties": {
                    "order_id": {"type": "integer", "description": "Order ID"},
                },
                "required": ["order_id"],
            },
        ),
    ]


@mcp_server.call_tool()
async def call_tool(name: str, arguments: Dict[str, Any]) -> List[TextContent]:
    # Get user context from request (passed via context)
    # Note: In real implementation, we'd get this from the request context
    # For now, we'll use a global or pass it through
    user_context = getattr(call_tool, "user_context", None)
    if not user_context:
        return [TextContent(type="text", text="Error: Not authenticated")]

    token = user_context.token

    try:
        if name == "search_restaurants":
            result = await call_commerce_api(
                "GET", "/api/restaurants/search", token, params=arguments
            )
            return [TextContent(type="text", text=json.dumps({"restaurants": result}))]

        elif name == "get_menu":
            restaurant_id = arguments.get("restaurant_id")
            result = await call_commerce_api("GET", f"/api/restaurants/{restaurant_id}/menu", token)
            return [TextContent(type="text", text=json.dumps(result))]

        elif name == "add_to_cart":
            result = await call_commerce_api("POST", "/api/cart/items", token, json_data=arguments)
            return [TextContent(type="text", text=json.dumps({"cart": result}))]

        elif name == "view_cart":
            result = await call_commerce_api("GET", "/api/cart", token)
            return [TextContent(type="text", text=json.dumps({"cart": result}))]

        elif name == "preview_order":
            result = await call_commerce_api("POST", "/api/cart/preview", token)
            return [TextContent(type="text", text=json.dumps(result))]

        elif name == "place_order":
            result = await call_commerce_api("POST", "/api/cart/place", token, json_data=arguments)
            return [TextContent(type="text", text=json.dumps({"order": result}))]

        elif name == "track_order":
            order_id = arguments.get("order_id")
            result = await call_commerce_api("GET", f"/api/cart/orders/{order_id}", token)
            return [TextContent(type="text", text=json.dumps({"order": result}))]

        elif name == "cancel_order":
            order_id = arguments.get("order_id")
            result = await call_commerce_api("POST", f"/api/cart/orders/{order_id}/cancel", token)
            return [TextContent(type="text", text=json.dumps({"order": result}))]

        else:
            return [TextContent(type="text", text=f"Unknown tool: {name}")]

    except HTTPException as e:
        return [TextContent(type="text", text=f"Error: {e.detail}")]
    except Exception as e:
        return [TextContent(type="text", text=f"Error: {str(e)}")]


# FastAPI app for HTTP transport
@asynccontextmanager
async def lifespan(app: FastAPI):
    global http_client
    http_client = httpx.AsyncClient(timeout=30.0)
    yield
    await http_client.aclose()


app = FastAPI(title="Twiggy MCP Server", lifespan=lifespan)

# SSE transport for MCP
sse = SseServerTransport("/mcp/messages")


@app.get("/mcp/sse")
async def mcp_sse(request: Request):
    """SSE endpoint for MCP connections."""
    async with sse.connect_sse(request.scope, request.receive, request._send) as streams:
        await mcp_server.run(streams[0], streams[1], mcp_server.create_initialization_options())


@app.post("/mcp/messages")
async def mcp_messages(request: Request):
    """Handle MCP messages."""
    await sse.handle_post_message(request.scope, request.receive, request._send)


@app.get("/health")
async def health():
    return {"status": "healthy"}


# For testing: create a wrapper that injects user context
async def run_mcp_tool(user_token: str, tool_name: str, arguments: Dict[str, Any]) -> List[TextContent]:
    """Run an MCP tool with a specific user token (for testing)."""
    call_tool.user_context = UserContext(user_id=0, token=user_token)
    return await call_tool(tool_name, arguments)