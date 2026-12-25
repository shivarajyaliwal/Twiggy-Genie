"""Cart and order API routes."""

import asyncio
import json
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import StreamingResponse

from twiggy.api.auth import get_current_user_dependency, get_default_coords_for_city
from twiggy.auth import get_current_user
from twiggy.database import get_db
from twiggy.schemas import (
    CartItemCreate,
    CartItemUpdate,
    CartResponse,
    OrderResponse,
    PlaceOrderRequest,
    PreviewOrderResponse,
)
from twiggy.services.cart_service import CartService

router = APIRouter(prefix="/api/cart", tags=["cart"])


@router.get("", response_model=CartResponse)
async def view_cart(current_user=Depends(get_current_user_dependency)):
    async with get_db() as session:
        service = CartService(session)
        cart = await service.get_or_create_cart(current_user.id)
    return cart


@router.delete("", response_model=CartResponse)
async def clear_cart(current_user=Depends(get_current_user_dependency)):
    async with get_db() as session:
        service = CartService(session)
        cart = await service.clear_cart(current_user.id)
    return cart


@router.post("/items", response_model=CartResponse)
async def add_to_cart(
    item: CartItemCreate,
    current_user=Depends(get_current_user_dependency),
):
    async with get_db() as session:
        service = CartService(session)
        try:
            cart = await service.add_to_cart(current_user.id, item, user=current_user)
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
    return cart


@router.put("/items/{dish_id}", response_model=CartResponse)
async def update_cart_item(
    dish_id: str,
    item: CartItemUpdate,
    current_user=Depends(get_current_user_dependency),
):
    async with get_db() as session:
        service = CartService(session)
        try:
            cart = await service.update_cart_item(current_user.id, dish_id, item.quantity)
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
    return cart


@router.delete("/items/{dish_id}", response_model=CartResponse)
async def remove_from_cart(
    dish_id: str,
    current_user=Depends(get_current_user_dependency),
):
    async with get_db() as session:
        service = CartService(session)
        try:
            cart = await service.remove_from_cart(current_user.id, dish_id)
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
    return cart


@router.post("/preview", response_model=PreviewOrderResponse)
async def preview_order(current_user=Depends(get_current_user_dependency)):
    lat = current_user.lat
    lng = current_user.lng
    if lat is None or lng is None:
        lat, lng = get_default_coords_for_city(current_user.city)

    async with get_db() as session:
        service = CartService(session)
        try:
            preview = await service.preview_order(current_user.id, lat, lng)
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))

    return preview


@router.post("/place", response_model=OrderResponse)
async def place_order(
    request: PlaceOrderRequest,
    current_user=Depends(get_current_user_dependency),
):
    async with get_db() as session:
        service = CartService(session)
        try:
            order = await service.place_order(current_user.id, request.confirmation_id)
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
    return order


@router.get("/orders", response_model=list[OrderResponse])
async def list_orders(current_user=Depends(get_current_user_dependency)):
    async with get_db() as session:
        service = CartService(session)
        orders = await service.list_orders(current_user.id)
    return orders


@router.get("/orders/{order_id}", response_model=OrderResponse)
async def track_order(
    order_id: int,
    current_user=Depends(get_current_user_dependency),
):
    async with get_db() as session:
        service = CartService(session)
        order = await service.get_order(current_user.id, order_id)
        if not order:
            raise HTTPException(status_code=404, detail="Order not found")
    return order


@router.post("/orders/{order_id}/cancel", response_model=OrderResponse)
async def cancel_order(
    order_id: int,
    current_user=Depends(get_current_user_dependency),
):
    async with get_db() as session:
        service = CartService(session)
        try:
            order = await service.cancel_order(current_user.id, order_id)
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
    return order


@router.get("/orders/{order_id}/stream")
async def stream_order_status(
    order_id: int,
    request: Request,
    token: Optional[str] = Query(None, description="Bearer token fallback for EventSource"),
):
    """Live Server-Sent Events stream for real-time order tracking."""
    auth_header = request.headers.get("authorization") or ""
    raw_token = auth_header[7:].strip() if auth_header.lower().startswith("bearer ") else (token or "").strip()
    if not raw_token:
        raise HTTPException(status_code=401, detail="Missing authentication token")

    async with get_db() as session:
        user = await get_current_user(session, raw_token)
        if not user:
            raise HTTPException(status_code=401, detail="Invalid authentication credentials")
        service = CartService(session)
        initial_order = await service.get_order(user.id, order_id)
        if not initial_order:
            raise HTTPException(status_code=404, detail="Order not found")

    user_id = user.id

    async def event_generator():
        last_status = None
        while True:
            if await request.is_disconnected():
                break

            async with get_db() as session:
                service = CartService(session)
                order = await service.get_order(user_id, order_id)
                if not order:
                    yield f"data: {json.dumps({'error': 'Order not found'})}\n\n"
                    break

                payload = {
                    "id": order.id,
                    "status": order.status.value,
                    "total_amount": order.total_amount,
                    "eta_minutes": order.eta_minutes,
                    "restaurant_name": order.restaurant.name if order.restaurant else None,
                    "updated_at": order.updated_at.isoformat() if order.updated_at else None,
                }

                if payload["status"] != last_status:
                    last_status = payload["status"]
                    yield f"data: {json.dumps(payload)}\n\n"
                else:
                    # Keep-alive comment so proxies do not close idle SSE streams
                    yield ": keep-alive\n\n"

                if payload["status"] in ("DELIVERED", "CANCELLED"):
                    yield "event: done\ndata: {}\n\n"
                    break

            await asyncio.sleep(2.0)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
