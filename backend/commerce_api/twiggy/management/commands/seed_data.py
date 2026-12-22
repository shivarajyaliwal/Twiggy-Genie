"""
Management command to seed database with Twiggy dataset.
"""
import json
import os
from django.core.management.base import BaseCommand
from django.db import transaction
from twiggy.restaurants.models import Restaurant, Dish
from django.conf import settings


class Command(BaseCommand):
    help = 'Seed database with Twiggy restaurants and dishes data'

    def add_arguments(self, parser):
        parser.add_argument(
            '--data-dir',
            type=str,
            default=os.path.join(settings.BASE_DIR, '..', '..', '..', 'data'),
            help='Directory containing the dataset files'
        )
        parser.add_argument(
            '--clear',
            action='store_true',
            help='Clear existing data before seeding'
        )

    def handle(self, *args, **options):
        data_dir = options['data_dir']
        clear = options['clear']

        restaurants_file = os.path.join(data_dir, 'restaurants.json')
        dishes_file = os.path.join(data_dir, 'dishes.json')

        if not os.path.exists(restaurants_file) or not os.path.exists(dishes_file):
            self.stderr.write(f'Data files not found in {data_dir}')
            return

        if clear:
            self.stdout.write('Clearing existing data...')
            Dish.objects.all().delete()
            Restaurant.objects.all().delete()

        self.stdout.write('Loading restaurants...')
        with open(restaurants_file, 'r') as f:
            restaurants_data = json.load(f)

        self.stdout.write(f'Found {len(restaurants_data)} restaurants')

        restaurants_created = 0
        with transaction.atomic():
            for r_data in restaurants_data:
                restaurant, created = Restaurant.objects.update_or_create(
                    id=r_data['id'],
                    defaults={
                        'name': r_data['name'],
                        'city': r_data['city'],
                        'cuisine': r_data['cuisine'],
                        'description': r_data['description'],
                        'latitude': r_data['lat'],
                        'longitude': r_data['lng'],
                        'rating': r_data['rating'],
                        'open_hours': r_data['open_hours'],
                        'is_open': r_data['is_open'],
                        'price_band': r_data['price_band'],
                    }
                )
                if created:
                    restaurants_created += 1

        self.stdout.write(f'Created/updated {restaurants_created} restaurants')

        self.stdout.write('Loading dishes...')
        with open(dishes_file, 'r') as f:
            dishes_data = json.load(f)

        self.stdout.write(f'Found {len(dishes_data)} dishes')

        dishes_created = 0
        with transaction.atomic():
            for d_data in dishes_data:
                try:
                    restaurant = Restaurant.objects.get(id=d_data['restaurant_id'])
                    dish, created = Dish.objects.update_or_create(
                        id=d_data['id'],
                        defaults={
                            'restaurant': restaurant,
                            'name': d_data['name'],
                            'veg_type': d_data['veg_type'],
                            'jain_friendly': d_data['jain_friendly'],
                            'spice_level': d_data['spice_level'],
                            'allergens': d_data['allergens'],
                            'price': d_data['price'],
                            'prep_minutes': d_data['prep_minutes'],
                            'rating': d_data['rating'],
                        }
                    )
                    if created:
                        dishes_created += 1
                except Restaurant.DoesNotExist:
                    self.stderr.write(f'Restaurant {d_data["restaurant_id"]} not found for dish {d_data["id"]}')

        self.stdout.write(f'Created/updated {dishes_created} dishes')
        self.stdout.write(self.style.SUCCESS('Seeding complete!'))