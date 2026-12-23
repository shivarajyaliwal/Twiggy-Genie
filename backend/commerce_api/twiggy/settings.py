"""Django-like settings for compatibility."""

from twiggy.config import settings as app_settings

# Django-compatible settings
SECRET_KEY = app_settings.secret_key
DEBUG = app_settings.debug
ALLOWED_HOSTS = ["*"]

INSTALLED_APPS = [
    "twiggy.restaurants",
    "twiggy.dishes",
    "twiggy.users",
    "twiggy.orders",
]

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": "twiggy",
        "USER": "postgres",
        "PASSWORD": "postgres",
        "HOST": "localhost",
        "PORT": "5432",
    }
}

USE_TZ = True