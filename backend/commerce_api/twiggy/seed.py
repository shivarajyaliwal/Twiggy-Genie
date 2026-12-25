"""Seed database with restaurant and dish data."""

import json
from pathlib import Path
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from twiggy.database import async_session_maker
from twiggy.models import Restaurant, Dish


def _resolve_data_dir() -> Path:
    candidates = [
        Path(__file__).parent.parent / "data",               # Docker: /app/data
        Path(__file__).parent.parent.parent.parent / "data", # Local repo root: ./data
    ]
    for candidate in candidates:
        if candidate.exists() and (candidate / "restaurants.json").exists():
            return candidate
    return candidates[1]


DATA_DIR = _resolve_data_dir()


async def seed_data():
    async with async_session_maker() as session:
        # Check if already seeded
        result = await session.execute(select(Restaurant).limit(1))
        if result.scalar_one_or_none():
            print("Data already seeded, skipping...")
            return

        # Load restaurants
        with open(DATA_DIR / "restaurants.json", encoding="utf-8") as f:
            restaurants_data = json.load(f)

        for r_data in restaurants_data:
            restaurant = Restaurant(
                id=r_data["id"],
                name=r_data["name"],
                city=r_data["city"],
                cuisine=r_data["cuisine"],
                description=r_data.get("description"),
                lat=r_data["lat"],
                lng=r_data["lng"],
                rating=r_data["rating"],
                open_hours=r_data["open_hours"],
                is_open=r_data["is_open"],
                price_band=r_data["price_band"],
            )
            session.add(restaurant)

        await session.commit()
        print(f"Seeded {len(restaurants_data)} restaurants")

        # Load dishes
        with open(DATA_DIR / "dishes.json", encoding="utf-8") as f:
            dishes_data = json.load(f)

        for d_data in dishes_data:
            dish = Dish(
                id=d_data["id"],
                restaurant_id=d_data["restaurant_id"],
                name=d_data["name"],
                veg_type=d_data["veg_type"],
                jain_friendly=d_data["jain_friendly"],
                spice_level=d_data["spice_level"],
                allergens=d_data["allergens"],
                price=d_data["price"],
                prep_minutes=d_data["prep_minutes"],
                rating=d_data["rating"],
            )
            session.add(dish)

        await session.commit()
        print(f"Seeded {len(dishes_data)} dishes")


if __name__ == "__main__":
    import asyncio
    asyncio.run(seed_data())