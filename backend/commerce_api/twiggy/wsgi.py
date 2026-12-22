"""
WSGI config for Twiggy Commerce API.
"""
import os
from django.core.wsgi import get_wsgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'twiggy.settings')
application = get_wsgi_application()