#!/usr/bin/env python
"""Database management script for Twiggy Commerce API."""

import asyncio
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).parent))

from twiggy.database import init_db, drop_db
from twiggy.seed import seed_data


async def main():
    if len(sys.argv) < 2:
        print("Usage: python manage.py [init|drop|seed|reset]")
        sys.exit(1)

    command = sys.argv[1]

    if command == "init":
        await init_db()
        print("Database initialized")
    elif command == "drop":
        await drop_db()
        print("Database dropped")
    elif command == "seed":
        await seed_data()
        print("Data seeded")
    elif command == "reset":
        await drop_db()
        await init_db()
        await seed_data()
        print("Database reset and seeded")
    else:
        print(f"Unknown command: {command}")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())