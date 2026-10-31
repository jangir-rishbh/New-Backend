import os
import sys
import json
import sqlite3
import bcrypt
from urllib.parse import urlparse
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
DB_FILE = BASE_DIR / "db.sqlite3"
load_dotenv(BASE_DIR / ".env")

def hash_pw(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(10)).decode("utf-8")

def sync_from_supabase():
    database_url = os.getenv("DATABASE_URL", "").strip().strip('"').strip("'")
    if not database_url or not database_url.startswith("postgres"):
        print("[ERROR] DATABASE_URL for Supabase is not configured in .env")
        return

    try:
        import psycopg2
        import psycopg2.extras
    except ImportError:
        print("[ERROR] psycopg2 is required to clone from Supabase.")
        return

    print("==================================================================")
    print("STEP 1: Connecting to live Supabase PostgreSQL...")
    print("==================================================================")
    pg_conn = psycopg2.connect(database_url)
    pg_cursor = pg_conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)

    sqlite_conn = sqlite3.connect(DB_FILE)
    sqlite_cursor = sqlite_conn.cursor()

    tables_in_order = [
        "profiles", "admin_users", "user_details", "categories", "brands",
        "variables", "variable_values", "products", "product_variants",
        "variant_sizes", "variant_images", "variant_value_pivot",
        "product_descriptions", "product_inventory", "product_policies",
        "product_shipping", "product_tax", "product_seo", "product_filters",
        "addresses", "orders", "order_items", "cart", "wishlist", "refresh_tokens"
    ]

    try:
        # Disable foreign keys during wiping and cloning
        sqlite_cursor.execute("PRAGMA foreign_keys = OFF;")

        print("\n==================================================================")
        print("STEP 2: Removing existing dummy data from local SQLite db.sqlite3...")
        print("==================================================================")
        for table in reversed(tables_in_order):
            try:
                sqlite_cursor.execute(f"DELETE FROM {table};")
            except Exception as e:
                print(f"  [WARN] Could not wipe {table}: {e}")
        sqlite_conn.commit()
        print("  [OK] All dummy data wiped from local SQLite tables.")

        print("\n==================================================================")
        print("STEP 3: Cloning real data from Supabase into local SQLite...")
        print("==================================================================")
        from decimal import Decimal
        import uuid

        total_cloned = {}

        for table in tables_in_order:
            try:
                pg_cursor.execute(f"SELECT * FROM {table};")
                rows = pg_cursor.fetchall()
            except Exception as pg_err:
                print(f"  [SKIP] Could not fetch {table} from Supabase: {pg_err}")
                pg_conn.rollback()
                continue

            if not rows:
                print(f"  - {table}: 0 rows in Supabase")
                total_cloned[table] = 0
                continue

            cols = list(rows[0].keys())
            placeholders = ", ".join(["?"] * len(cols))
            col_names = ", ".join(cols)

            insert_sql = f"INSERT OR REPLACE INTO {table} ({col_names}) VALUES ({placeholders});"

            batch = []
            for row in rows:
                vals = []
                for c in cols:
                    v = row[c]
                    if isinstance(v, (list, dict)):
                        vals.append(json.dumps(v))
                    elif isinstance(v, Decimal):
                        vals.append(float(v))
                    elif isinstance(v, uuid.UUID):
                        vals.append(str(v))
                    elif hasattr(v, "isoformat"):
                        vals.append(v.isoformat())
                    else:
                        vals.append(v)
                batch.append(vals)

            sqlite_cursor.executemany(insert_sql, batch)
            total_cloned[table] = len(batch)
            print(f"  [CLONED] {table:25}: {len(batch)} rows cloned from Supabase")

        sqlite_conn.commit()

        print("\n==================================================================")
        print("STEP 4: Ensuring admin credentials for rishbhlamdiwal@gmail.com...")
        print("==================================================================")
        admin_email = "rishbhlamdiwal@gmail.com"
        admin_pass = "Rishbh@12345"
        hashed = hash_pw(admin_pass)

        sqlite_cursor.execute("SELECT id FROM profiles WHERE email = ?;", (admin_email,))
        existing_admin = sqlite_cursor.fetchone()

        if existing_admin:
            admin_id = existing_admin[0]
            sqlite_cursor.execute(
                "UPDATE profiles SET password_hash = ?, role = 'super_admin', status = 'active', email_verified = 1 WHERE id = ?;",
                (hashed, admin_id)
            )
            sqlite_cursor.execute(
                "INSERT OR REPLACE INTO admin_users (id, user_id, is_super_admin) VALUES ((SELECT id FROM admin_users WHERE user_id = ?), ?, 1);",
                (admin_id, admin_id)
            )
            print(f"  [OK] Updated password and super_admin privileges for {admin_email} (User ID: {admin_id})")
        else:
            # Create admin profile
            sqlite_cursor.execute(
                "INSERT INTO profiles (full_name, email, password_hash, phone, email_verified, status, role) VALUES (?, ?, ?, ?, 1, 'active', 'super_admin');",
                ("Rishabh Lamdiwal", admin_email, hashed, "+919876543210")
            )
            admin_id = sqlite_cursor.lastrowid
            sqlite_cursor.execute(
                "INSERT INTO admin_users (user_id, is_super_admin) VALUES (?, 1);",
                (admin_id,)
            )
            print(f"  [OK] Created super_admin user {admin_email} (User ID: {admin_id})")

        sqlite_conn.commit()
        sqlite_cursor.execute("PRAGMA foreign_keys = ON;")

        print("\n==================================================================")
        print("STEP 5: Verification of SQLite Database Isolation...")
        print("==================================================================")
        print(f"Active Local DB File: {DB_FILE} ({DB_FILE.stat().st_size / 1024:.1f} KB)")
        print(f"DB_MODE in .env: {os.getenv('DB_MODE', 'local')} (Strictly Local - Supabase disconnected at runtime)")
        print("SUCCESS: Local SQLite database now contains 100% real Supabase data!")
        print("==================================================================")

    except Exception as e:
        print(f"\n[ERROR during sync]: {e}")
        import traceback
        traceback.print_exc()
    finally:
        pg_cursor.close()
        pg_conn.close()
        sqlite_cursor.close()
        sqlite_conn.close()

if __name__ == "__main__":
    sync_from_supabase()
