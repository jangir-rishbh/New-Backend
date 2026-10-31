import os
import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from config.product_cache import invalidate_catalog_cache
print("Redis catalog cache invalidated:", invalidate_catalog_cache())

