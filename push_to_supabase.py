"""
push_to_supabase.py
===================
Pushes catalog, products, categories, variants, and profiles from
the local SQLite database (db.sqlite3) into the live Supabase PostgreSQL database.

Usage:
    python push_to_supabase.py
"""

import os
import sys
import json
import sqlite3

# Ensure UTF-8 output on Windows console
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass
from decimal import Decimal
from pathlib import Path
from dotenv import load_dotenv

import psycopg2
import psycopg2.extras

BASE_DIR = Path(__file__).resolve().parent
DB_FILE = BASE_DIR / "db.sqlite3"
load_dotenv(BASE_DIR / ".env")


def get_pg_connection():
    database_url = os.getenv("DATABASE_URL", "").strip().strip('"').strip("'")
    if not database_url or not database_url.startswith("postgres"):
        raise ValueError("[ERROR] DATABASE_URL for Supabase is not configured or invalid in .env")
    return psycopg2.connect(database_url)


def get_pg_columns_info(pg_cur, table_name):
    query = """
        SELECT column_name, data_type, udt_name
        FROM information_schema.columns
        WHERE table_name = %s AND table_schema = 'public'
        ORDER BY ordinal_position;
    """
    pg_cur.execute(query, (table_name,))
    cols = {}
    for col_name, data_type, udt_name in pg_cur.fetchall():
        cols[col_name] = {
            "data_type": data_type,
            "udt_name": udt_name,
        }
    return cols


def format_value_for_pg(col_info, val):
    if val is None:
        return None

    data_type = col_info["data_type"]
    udt_name = col_info["udt_name"]

    # Handle ARRAY types (e.g. text[])
    if data_type == "ARRAY":
        if isinstance(val, str):
            try:
                parsed = json.loads(val)
                if isinstance(parsed, list):
                    return [str(item) for item in parsed]
            except Exception:
                pass
            val_clean = val.strip("[]{}'\" ")
            if not val_clean:
                return []
            return [item.strip(" '\"") for item in val_clean.split(",")]
        elif isinstance(val, (list, tuple)):
            return [str(item) for item in val]
        return [str(val)]

    # Handle JSON / JSONB types
    if data_type == "jsonb" or data_type == "json":
        if isinstance(val, (dict, list)):
            return psycopg2.extras.Json(val)
        if isinstance(val, str):
            try:
                parsed = json.loads(val)
                return psycopg2.extras.Json(parsed)
            except Exception:
                return psycopg2.extras.Json(val)
        return psycopg2.extras.Json(val)

    # Handle Boolean types
    if data_type == "boolean":
        if isinstance(val, str):
            return val.lower() in ("true", "1", "t", "yes")
        return bool(val)

    # Handle Numeric / Float / Int
    if data_type in ("numeric", "decimal"):
        return Decimal(str(val))

    if data_type in ("integer", "bigint", "smallint"):
        return int(val)

    return val


def push_table_data(sqlite_cur, pg_cur, table_name, conflict_target="id"):
    # Fetch from SQLite
    sqlite_cur.execute(f"PRAGMA table_info({table_name});")
    sqlite_cols = [r[1] for r in sqlite_cur.fetchall()]
    if not sqlite_cols:
        print(f"  [SKIP] Table '{table_name}' does not exist in SQLite.")
        return 0

    order_col = conflict_target if conflict_target in sqlite_cols else sqlite_cols[0]
    sqlite_cur.execute(f"SELECT {', '.join(sqlite_cols)} FROM {table_name} ORDER BY {order_col} ASC;")
    sqlite_rows = sqlite_cur.fetchall()
    if not sqlite_rows:
        print(f"  [EMPTY] Table '{table_name}' has 0 rows in SQLite.")
        return 0

    # Get Supabase schema column info
    pg_col_map = get_pg_columns_info(pg_cur, table_name)
    valid_cols = [c for c in sqlite_cols if c in pg_col_map]

    if conflict_target != "id" and conflict_target != "composite_pivot" and "id" in valid_cols:
        target_cols = [c for c in valid_cols if c != "id"]
    else:
        target_cols = list(valid_cols)

    col_names = ", ".join(target_cols)
    placeholders = ", ".join(["%s"] * len(target_cols))

    # Build ON CONFLICT clause
    if conflict_target == "id":
        update_cols = [c for c in valid_cols if c != "id"]
        if update_cols:
            update_clause = ", ".join([f"{c} = EXCLUDED.{c}" for c in update_cols])
            upsert_sql = f"""
                INSERT INTO {table_name} ({col_names})
                VALUES ({placeholders})
                ON CONFLICT (id) DO UPDATE SET {update_clause};
            """
        else:
            upsert_sql = f"""
                INSERT INTO {table_name} ({col_names})
                VALUES ({placeholders})
                ON CONFLICT (id) DO NOTHING;
            """
    elif conflict_target == "composite_pivot":
        upsert_sql = f"""
            INSERT INTO {table_name} ({col_names})
            VALUES ({placeholders})
            ON CONFLICT (variant_id, variable_value_id) DO NOTHING;
        """
    else:
        upsert_sql = f"""
            INSERT INTO {table_name} ({col_names})
            VALUES ({placeholders})
            ON CONFLICT ({conflict_target}) DO UPDATE SET
            {', '.join([f'{c} = EXCLUDED.{c}' for c in target_cols if c != conflict_target])};
        """

    # Format values for postgres
    batch = []
    for row in sqlite_rows:
        row_dict = dict(zip(sqlite_cols, row))
        formatted_row = [format_value_for_pg(pg_col_map[c], row_dict[c]) for c in target_cols]
        batch.append(formatted_row)

    psycopg2.extras.execute_batch(pg_cur, upsert_sql, batch)

    # Sync sequence for serial columns
    if conflict_target == "id":
        seq_query = f"""
            SELECT pg_get_serial_sequence('{table_name}', 'id');
        """
        try:
            pg_cur.execute(seq_query)
            seq_res = pg_cur.fetchone()
            if seq_res and seq_res[0]:
                seq_name = seq_res[0]
                pg_cur.execute(f"SELECT setval(%s, COALESCE((SELECT MAX(id) FROM {table_name}), 1), true);", (seq_name,))
        except Exception as e:
            pass

    return len(batch)


def main():
    print("==================================================================")
    print("🚀 PUSHING LOCAL SQLITE TABLES & DATA TO SUPABASE CLOUD POSTGRESQL")
    print("==================================================================")

    if not DB_FILE.exists():
        print(f"[ERROR] SQLite database file not found at: {DB_FILE}")
        sys.exit(1)

    try:
        pg_conn = get_pg_connection()
        pg_cur = pg_conn.cursor()
        print("✅ Connected to Supabase Cloud PostgreSQL successfully.\n")
    except Exception as e:
        print(f"❌ Failed to connect to Supabase: {e}")
        sys.exit(1)

    sqlite_conn = sqlite3.connect(DB_FILE)
    sqlite_cur = sqlite_conn.cursor()

    tables_config = [
        ("categories", "id"),
        ("brands", "id"),
        ("variables", "id"),
        ("variable_values", "id"),
        ("products", "id"),
        ("product_variants", "id"),
        ("variant_sizes", "id"),
        ("variant_images", "id"),
        ("variant_value_pivot", "composite_pivot"),
        ("product_descriptions", "product_id"),
        ("product_inventory", "product_id"),
        ("product_policies", "product_id"),
        ("product_shipping", "product_id"),
        ("product_tax", "product_id"),
        ("product_filters", "product_id"),
        ("profiles", "id"),
        ("admin_users", "user_id"),
        ("user_details", "user_id"),
        ("addresses", "id"),
    ]

    results = []

    try:
        for table_name, conflict in tables_config:
            count = push_table_data(sqlite_cur, pg_cur, table_name, conflict)
            # Verify count in Supabase
            pg_cur.execute(f"SELECT COUNT(*) FROM {table_name};")
            supa_count = pg_cur.fetchone()[0]
            results.append((table_name, count, supa_count))
            print(f"  ✓ {table_name:24}: {count:3} pushed / upserted  |  Total in Supabase: {supa_count}")

        pg_conn.commit()
        print("\n==================================================================")
        print("🎉 SUCCESS: All tables and data pushed to Supabase Cloud!")
        print("==================================================================")
    except Exception as e:
        pg_conn.rollback()
        print(f"\n❌ Error during push: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
    finally:
        sqlite_conn.close()
        pg_conn.close()


if __name__ == "__main__":
    main()
