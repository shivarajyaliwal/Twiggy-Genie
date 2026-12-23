"""Seed data management command."""

import asyncio
from django.core.management.base import BaseCommand
from twiggy.seed import seed_data


class Command(BaseCommand):
    help = "Seed the database with restaurant and dish data"

    def handle(self, *args, **options):
        asyncio.run(seed_data())
        self.stdout.write(self.style.SUCCESS("Successfully seeded data"))