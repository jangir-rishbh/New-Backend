import os
import sys
import django
from pathlib import Path

# Setup Django environment
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from django.conf import settings
from db.models import Product, Profile, Category

def verify():
    db_config = settings.DATABASES["default"]
    engine = db_config.get("ENGINE", "")
    name = db_config.get("NAME", "")
    db_mode = getattr(settings, "DB_MODE", "unknown")

    print("\n" + "=" * 60)
    print("      DATABASE CONFIGURATION & ISOLATION STATUS")
    print("=" * 60)
    print(f"  Active Mode      : {db_mode.upper()}")
    print(f"  Database Engine  : {engine}")

    if "sqlite3" in engine:
        print(f"  Database Path    : {name}")
        print("  Isolation Status : [SUCCESS] 100% Isolated Local SQLite (db.sqlite3)")
        print("                     Production Supabase PostgreSQL is completely detached.")
    else:
        print(f"  Database Name    : {name}")
        print(f"  Database Host    : {db_config.get('HOST')}")
        print("  Isolation Status : [PRODUCTION] Connected to Live Supabase PostgreSQL.")

    print("-" * 60)
    try:
        prod_count = Product.objects.count()
        cat_count = Category.objects.count()
        user_count = Profile.objects.count()
        print(f"  Total Categories : {cat_count}")
        print(f"  Total Products   : {prod_count}")
        print(f"  Total Profiles   : {user_count}")

        admin = Profile.objects.filter(role="super_admin").first()
        if admin:
            print(f"  Super Admin      : {admin.email} (ID: {admin.id})")
    except Exception as err:
        print(f"  [Error Querying Database]: {err}")

    print("=" * 60 + "\n")

if __name__ == "__main__":
    verify()

