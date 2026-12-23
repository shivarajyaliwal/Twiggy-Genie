"""Cart and order API routes."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from twiggy.database import get_session
from twiggy.auth import get_current_user
from twiggy.models import Order, OrderItem
from twiggy.schemas import (
    CartItemCreate,
    CartResponse,
    PreviewOrderResponse,
    PlaceOrderRequest,
    OrderResponse,
)
from twiggy.services.cart_service import CartService

router = APIRouter(prefix="/api/cart", tags=["cart"])


@router.get("", response_model=CartResponse)
async def view_cart(current_user=Depends(get_current_user), session: AsyncSession = Depends(get_session)):
    service = CartService(session)
    cart = await service.get_or_create_cart(current_user.id)
    return cart


@router.post("/items", response_model=CartResponse)
async def add_to_cart(
    item: CartItemCreate,
    current_user=Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    service = CartService(session)
    try:
        cart = await service.add_to_cart(current_user.id, item)
        return cart
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.delete("/items/{dish_id}", response_model=CartResponse)
async def remove_from_cart(
    dish_id: str,
    current_user=Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    service = CartService(session)
    try:
        cart = await service.remove_from_cart(current_user.id, dish_id)
        return cart
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/preview", response_model=PreviewOrderResponse)
async def preview_order(
    current_user=Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    if not current_user.lat or not current_user.lng:
        raise HTTPException(status_code=400, detail="User location not set")

    service = CartService(session)
    try:
        preview = await service.preview_order(current_user.id, current_user.lat, current_user.lng)
        return {
            "confirmation_id": preview["confirmation_id"],
            "order": preview,
            "expires_at": None,  # Will be set by frontend
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/place", response_model=OrderResponse)
async def place_order(
    request: PlaceOrderRequest,
    current_user=Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    service = CartService(session)
    try:
        order = await service.place_order(current_user.id, request.confirmation_id)
        return order
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/orders", response_model=list[OrderResponse])
async def list_orders(current_user=Depends(get_current_user), session: AsyncSession = Depends(get_session)):
    from sqlalchemy import select
    from twiggy.models import Order

    query = (
        select(Order)
        .options(selectinload(Order.items).selectinload(OrderItem.dish), selectinload(Order.restaurant))
        .where(Order.user_id == current_user.id)
        .order_by(Order.created_at.desc())
    )
    result = await session.execute(query)
    orders = result.scalars().all()
    return orders


@router.get("/orders/{order_id}", response_model=OrderResponse)
async def track_order(
    order_id: int,
    current_user=Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    service = CartService(session)
    order = await service.get_order(current_user.id, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    return order


@router.post("/orders/{order_id}/cancel", response_model=OrderResponse)
async def cancel_order(
    order_id: int,
    current_user=Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    service = CartService(session)
    try:
        order = await service.cancel_order(current_user.id, order_id)
        return order
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))