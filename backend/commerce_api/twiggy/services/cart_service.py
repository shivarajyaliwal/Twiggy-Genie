"""Cart and order service."""

import os
from datetime import datetime, timedelta
from typing import Optional
from uuid import uuid4

from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from twiggy.models import Cart, CartItem, Dish, Order, OrderItem, OrderStatus, User
from twiggy.schemas import CartItemCreate
from twiggy.services.restaurant_service import (
    calculate_travel_time_km,
    dish_has_allergen,
    dish_matches_diet,
    haversine_distance,
)

CONFIRMATION_TTL_MINUTES = 5
ORDER_STATUS_STEP_SECONDS = int(os.getenv("ORDER_STATUS_STEP_SECONDS", "60"))


class CartService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_or_create_cart(self, user_id: int) -> Cart:
        query = (
            select(Cart)
            .options(
                selectinload(Cart.items)
                .selectinload(CartItem.dish)
                .selectinload(Dish.restaurant)
            )
            .where(Cart.user_id == user_id)
            .execution_options(populate_existing=True)
        )
        result = await self.session.execute(query)
        cart = result.scalar_one_or_none()

        if not cart:
            cart = Cart(user_id=user_id)
            self.session.add(cart)
            await self.session.commit()
            result = await self.session.execute(query)
            cart = result.scalar_one()

        return cart

    async def add_to_cart(
        self,
        user_id: int,
        item_data: CartItemCreate,
        user: Optional[User] = None,
    ) -> Cart:
        dish_query = (
            select(Dish)
            .options(selectinload(Dish.restaurant))
            .where(Dish.id == item_data.dish_id)
        )
        dish_result = await self.session.execute(dish_query)
        dish = dish_result.scalar_one_or_none()

        if not dish:
            raise ValueError("Dish not found")

        if not dish.restaurant or not dish.restaurant.is_open:
            raise ValueError("Restaurant is closed and cannot accept orders")

        # Enforce dietary & allergen guardrails in code when user profile is available
        if user is not None:
            matched_allergen = dish_has_allergen(dish, user.allergens)
            if matched_allergen:
                raise ValueError(
                    f"Cannot add '{dish.name}': contains your allergen '{matched_allergen}'"
                )
            if not dish_matches_diet(dish, user.diet.value):
                raise ValueError(
                    f"Cannot add '{dish.name}': does not match your diet preference ({user.diet.value})"
                )

        cart = await self.get_or_create_cart(user_id)

        # Enforce single-restaurant cart
        if cart.items:
            existing_restaurant_ids = {item.dish.restaurant_id for item in cart.items}
            if dish.restaurant_id not in existing_restaurant_ids:
                raise ValueError(
                    "Cart already contains items from another restaurant. Please clear your cart first."
                )

        item_query = select(CartItem).where(
            and_(CartItem.cart_id == cart.id, CartItem.dish_id == item_data.dish_id)
        )
        item_result = await self.session.execute(item_query)
        existing_item = item_result.scalar_one_or_none()

        if existing_item:
            existing_item.quantity += item_data.quantity
        else:
            new_item = CartItem(
                cart_id=cart.id,
                dish_id=item_data.dish_id,
                quantity=item_data.quantity,
            )
            self.session.add(new_item)

        cart.updated_at = datetime.utcnow()
        await self.session.commit()

        return await self.get_or_create_cart(user_id)

    async def update_cart_item(self, user_id: int, dish_id: str, quantity: int) -> Cart:
        cart = await self.get_or_create_cart(user_id)

        item_query = select(CartItem).where(
            and_(CartItem.cart_id == cart.id, CartItem.dish_id == dish_id)
        )
        item_result = await self.session.execute(item_query)
        item = item_result.scalar_one_or_none()

        if not item:
            raise ValueError("Item not in cart")

        if quantity <= 0:
            await self.session.delete(item)
        else:
            item.quantity = quantity

        cart.updated_at = datetime.utcnow()
        await self.session.commit()

        return await self.get_or_create_cart(user_id)

    async def remove_from_cart(self, user_id: int, dish_id: str) -> Cart:
        return await self.update_cart_item(user_id, dish_id, 0)

    async def clear_cart(self, user_id: int) -> Cart:
        cart = await self.get_or_create_cart(user_id)
        for item in list(cart.items):
            await self.session.delete(item)
        cart.updated_at = datetime.utcnow()
        await self.session.commit()
        return await self.get_or_create_cart(user_id)

    async def _load_order(self, order_id: int) -> Order:
        query = (
            select(Order)
            .options(
                selectinload(Order.items).selectinload(OrderItem.dish),
                selectinload(Order.restaurant),
            )
            .where(Order.id == order_id)
            .execution_options(populate_existing=True)
        )
        result = await self.session.execute(query)
        return result.scalar_one()

    def _maybe_advance_status(self, order: Order) -> bool:
        """Progress active orders through lifecycle steps based on elapsed time."""
        if order.status in (OrderStatus.PLACED, OrderStatus.DELIVERED, OrderStatus.CANCELLED):
            return False

        now = datetime.utcnow()
        ref_time = order.created_at or now
        elapsed = (now - ref_time).total_seconds()
        step = max(ORDER_STATUS_STEP_SECONDS, 1)

        if elapsed >= step * 3:
            target = OrderStatus.DELIVERED
        elif elapsed >= step * 2:
            target = OrderStatus.OUT_FOR_DELIVERY
        elif elapsed >= step:
            target = OrderStatus.PREPARING
        else:
            target = OrderStatus.ACCEPTED

        order_rank = {
            OrderStatus.ACCEPTED: 1,
            OrderStatus.PREPARING: 2,
            OrderStatus.OUT_FOR_DELIVERY: 3,
            OrderStatus.DELIVERED: 4,
        }
        if order_rank.get(target, 0) > order_rank.get(order.status, 0):
            order.status = target
            order.updated_at = now
            return True
        return False

    async def preview_order(self, user_id: int, user_lat: float, user_lng: float) -> dict:
        cart = await self.get_or_create_cart(user_id)

        if not cart.items:
            raise ValueError("Cart is empty")

        restaurant_ids = {item.dish.restaurant_id for item in cart.items}
        if len(restaurant_ids) > 1:
            raise ValueError("Cart contains items from multiple restaurants")

        restaurant_id = restaurant_ids.pop()
        restaurant = cart.items[0].dish.restaurant

        if not restaurant or not restaurant.is_open:
            raise ValueError("Restaurant is closed and cannot accept orders")

        total_amount = sum(item.quantity * item.dish.price for item in cart.items)
        distance = haversine_distance(user_lat, user_lng, restaurant.lat, restaurant.lng)
        travel_time = calculate_travel_time_km(distance)
        max_prep = max(item.dish.prep_minutes for item in cart.items)
        eta_minutes = max_prep + travel_time

        now = datetime.utcnow()
        expires_at = now + timedelta(minutes=CONFIRMATION_TTL_MINUTES)
        confirmation_id = f"conf_{uuid4().hex[:12]}"

        # Expire any stale pending previews for this user
        stale_query = select(Order).where(
            and_(
                Order.user_id == user_id,
                Order.status == OrderStatus.PLACED,
                Order.confirmation_id.isnot(None),
            )
        )
        stale_result = await self.session.execute(stale_query)
        for stale_order in stale_result.scalars().all():
            stale_order.status = OrderStatus.CANCELLED
            stale_order.confirmation_id = None

        order = Order(
            user_id=user_id,
            restaurant_id=restaurant_id,
            status=OrderStatus.PLACED,
            total_amount=total_amount,
            eta_minutes=eta_minutes,
            confirmation_id=confirmation_id,
            created_at=now,
            updated_at=now,
        )

        for item in cart.items:
            order.items.append(
                OrderItem(dish_id=item.dish_id, quantity=item.quantity, price=item.dish.price)
            )

        self.session.add(order)
        await self.session.commit()

        loaded_order = await self._load_order(order.id)

        return {
            "confirmation_id": confirmation_id,
            "order": loaded_order,
            "expires_at": expires_at,
        }

    async def place_order(self, user_id: int, confirmation_id: str) -> Order:
        query = (
            select(Order)
            .options(
                selectinload(Order.items).selectinload(OrderItem.dish),
                selectinload(Order.restaurant),
            )
            .where(
                and_(Order.user_id == user_id, Order.confirmation_id == confirmation_id)
            )
        )
        result = await self.session.execute(query)
        order = result.scalar_one_or_none()

        if not order:
            raise ValueError("Invalid or expired confirmation ID")

        if order.status != OrderStatus.PLACED:
            raise ValueError("Order already processed")

        if order.created_at and (datetime.utcnow() - order.created_at) > timedelta(
            minutes=CONFIRMATION_TTL_MINUTES
        ):
            order.status = OrderStatus.CANCELLED
            order.confirmation_id = None
            await self.session.commit()
            raise ValueError("Confirmation ID has expired. Please preview the order again.")

        if not order.restaurant or not order.restaurant.is_open:
            raise ValueError("Restaurant is closed and cannot accept orders")

        order.status = OrderStatus.ACCEPTED
        order.confirmation_id = None
        order.created_at = datetime.utcnow()
        order.updated_at = datetime.utcnow()
        await self.session.commit()

        await self.clear_cart(user_id)
        return await self._load_order(order.id)

    async def list_orders(self, user_id: int) -> list[Order]:
        query = (
            select(Order)
            .options(
                selectinload(Order.items).selectinload(OrderItem.dish),
                selectinload(Order.restaurant),
            )
            .where(
                and_(Order.user_id == user_id, Order.confirmation_id.is_(None))
            )
            .order_by(Order.created_at.desc())
        )
        result = await self.session.execute(query)
        orders = list(result.scalars().all())
        changed = False
        for order in orders:
            if self._maybe_advance_status(order):
                changed = True
        if changed:
            await self.session.commit()
        return orders

    async def get_order(self, user_id: int, order_id: int) -> Optional[Order]:
        query = (
            select(Order)
            .options(
                selectinload(Order.items).selectinload(OrderItem.dish),
                selectinload(Order.restaurant),
            )
            .where(and_(Order.user_id == user_id, Order.id == order_id))
        )
        result = await self.session.execute(query)
        order = result.scalar_one_or_none()
        if order and self._maybe_advance_status(order):
            await self.session.commit()
            return await self._load_order(order.id)
        return order

    async def cancel_order(self, user_id: int, order_id: int) -> Order:
        order = await self.get_order(user_id, order_id)
        if not order:
            raise ValueError("Order not found")

        if order.status in (OrderStatus.DELIVERED, OrderStatus.CANCELLED):
            raise ValueError(f"Cannot cancel order in status: {order.status.value}")

        order.status = OrderStatus.CANCELLED
        order.confirmation_id = None
        order.updated_at = datetime.utcnow()
        await self.session.commit()
        return await self._load_order(order.id)
