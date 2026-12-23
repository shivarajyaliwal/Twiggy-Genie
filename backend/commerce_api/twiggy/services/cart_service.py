"""Cart service."""

from datetime import datetime
from typing import List, Optional
from uuid import uuid4

from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from twiggy.models import Cart, CartItem, Dish, Order, OrderItem, OrderStatus, User
from twiggy.schemas import CartItemCreate
from twiggy.services.restaurant_service import haversine_distance, calculate_travel_time_km


class CartService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_or_create_cart(self, user_id: int) -> Cart:
        query = select(Cart).options(selectinload(Cart.items).selectinload(CartItem.dish)).where(Cart.user_id == user_id)
        result = await self.session.execute(query)
        cart = result.scalar_one_or_none()

        if not cart:
            cart = Cart(user_id=user_id)
            self.session.add(cart)
            await self.session.commit()
            await self.session.refresh(cart)
            # Reload with items
            query = select(Cart).options(selectinload(Cart.items).selectinload(CartItem.dish)).where(Cart.id == cart.id)
            result = await self.session.execute(query)
            cart = result.scalar_one()

        return cart

    async def add_to_cart(self, user_id: int, item_data: CartItemCreate) -> Cart:
        # Verify dish exists and get details
        dish_query = select(Dish).where(Dish.id == item_data.dish_id)
        dish_result = await self.session.execute(dish_query)
        dish = dish_result.scalar_one_or_none()

        if not dish:
            raise ValueError("Dish not found")

        if not dish.restaurant.is_open:
            raise ValueError("Restaurant is closed")

        cart = await self.get_or_create_cart(user_id)

        # Check if item already in cart
        item_query = select(CartItem).where(
            and_(CartItem.cart_id == cart.id, CartItem.dish_id == item_data.dish_id)
        )
        item_result = await self.session.execute(item_query)
        existing_item = item_result.scalar_one_or_none()

        if existing_item:
            existing_item.quantity += item_data.quantity
        else:
            new_item = CartItem(cart_id=cart.id, dish_id=item_data.dish_id, quantity=item_data.quantity)
            self.session.add(new_item)

        cart.updated_at = datetime.utcnow()
        await self.session.commit()

        # Reload with items
        return await self.get_or_create_cart(user_id)

    async def update_cart_item(self, user_id: int, dish_id: str, quantity: int) -> Cart:
        cart = await self.get_or_create_cart(user_id)

        item_query = select(CartItem).where(and_(CartItem.cart_id == cart.id, CartItem.dish_id == dish_id))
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
        for item in cart.items:
            await self.session.delete(item)
        cart.updated_at = datetime.utcnow()
        await self.session.commit()
        return await self.get_or_create_cart(user_id)

    async def preview_order(self, user_id: int, user_lat: float, user_lng: float) -> dict:
        cart = await self.get_or_create_cart(user_id)

        if not cart.items:
            raise ValueError("Cart is empty")

        # All items must be from the same restaurant
        restaurant_ids = {item.dish.restaurant_id for item in cart.items}
        if len(restaurant_ids) > 1:
            raise ValueError("Cart contains items from multiple restaurants")

        restaurant_id = restaurant_ids.pop()
        restaurant = cart.items[0].dish.restaurant

        if not restaurant.is_open:
            raise ValueError("Restaurant is closed")

        total_amount = sum(item.quantity * item.dish.price for item in cart.items)
        distance = haversine_distance(user_lat, user_lng, restaurant.lat, restaurant.lng)
        travel_time = calculate_travel_time_km(distance)
        max_prep = max(item.dish.prep_minutes for item in cart.items)
        eta_minutes = max_prep + travel_time

        confirmation_id = f"conf_{uuid4().hex[:12]}"

        # Create a pending order (not committed yet)
        order = Order(
            user_id=user_id,
            restaurant_id=restaurant_id,
            status=OrderStatus.PLACED,
            total_amount=total_amount,
            eta_minutes=eta_minutes,
            confirmation_id=confirmation_id,
        )

        for item in cart.items:
            order.items.append(
                OrderItem(dish_id=item.dish_id, quantity=item.quantity, price=item.dish.price)
            )

        self.session.add(order)
        await self.session.flush()  # Get order ID without committing

        return {
            "confirmation_id": confirmation_id,
            "order_id": order.id,
            "total_amount": total_amount,
            "eta_minutes": eta_minutes,
            "restaurant": restaurant,
            "items": [
                {"dish_id": item.dish_id, "quantity": item.quantity, "price": item.dish.price, "name": item.dish.name}
                for item in cart.items
            ],
        }

    async def place_order(self, user_id: int, confirmation_id: str) -> Order:
        query = select(Order).where(
            and_(Order.user_id == user_id, Order.confirmation_id == confirmation_id)
        )
        result = await self.session.execute(query)
        order = result.scalar_one_or_none()

        if not order:
            raise ValueError("Invalid or expired confirmation ID")

        if order.status != OrderStatus.PLACED:
            raise ValueError("Order already processed")

        # Confirm the order
        order.status = OrderStatus.ACCEPTED
        order.confirmation_id = None  # Invalidate confirmation ID
        await self.session.commit()
        await self.session.refresh(order)

        # Clear the cart
        await self.clear_cart(user_id)

        return order

    async def get_order(self, user_id: int, order_id: int) -> Optional[Order]:
        query = (
            select(Order)
            .options(selectinload(Order.items).selectinload(OrderItem.dish), selectinload(Order.restaurant))
            .where(and_(Order.user_id == user_id, Order.id == order_id))
        )
        result = await self.session.execute(query)
        return result.scalar_one_or_none()

    async def cancel_order(self, user_id: int, order_id: int) -> Order:
        order = await self.get_order(user_id, order_id)
        if not order:
            raise ValueError("Order not found")

        if order.status in [OrderStatus.DELIVERED, OrderStatus.CANCELLED]:
            raise ValueError(f"Cannot cancel order in status: {order.status}")

        order.status = OrderStatus.CANCELLED
        await self.session.commit()
        await self.session.refresh(order)
        return order