import os
import sys
import json
import sqlite3
import bcrypt
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DB_FILE = BASE_DIR / "db.sqlite3"

def hash_pw(plain: str) -> str:
    return bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt(10)).decode("utf-8")

def seed_sqlite():
    if not DB_FILE.exists():
        print("db.sqlite3 does not exist. Initializing schema first...")
        from setup_sqlite import setup_sqlite
        setup_sqlite()

    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()

    try:
        # 1. Seed Profiles & Admin User
        admin_pass = hash_pw("Admin@12345")
        cursor.execute("""
            INSERT OR IGNORE INTO profiles (id, full_name, email, password_hash, phone, email_verified, status, role)
            VALUES (1, 'Super Admin', 'admin@mababa.store', ?, '+919876543210', 1, 'active', 'super_admin');
        """, (admin_pass,))

        cursor.execute("""
            INSERT OR IGNORE INTO admin_users (id, user_id, is_super_admin)
            VALUES (1, 1, 1);
        """)

        customer_pass = hash_pw("Customer@12345")
        cursor.execute("""
            INSERT OR IGNORE INTO profiles (id, full_name, email, password_hash, phone, email_verified, status, role)
            VALUES (2, 'Demo Customer', 'customer@mababa.store', ?, '+919876543211', 1, 'active', 'customer');
        """, (customer_pass,))

        cursor.execute("""
            INSERT OR IGNORE INTO user_details (id, user_id, gender, dob)
            VALUES (1, 1, 'Male', '1995-01-01');
        """)
        cursor.execute("""
            INSERT OR IGNORE INTO user_details (id, user_id, gender, dob)
            VALUES (2, 2, 'Female', '2000-05-15');
        """)

        # 2. Seed Categories
        categories_data = [
            (1, "Men", "men", "Premium menswear and ethnic collection", "https://images.unsplash.com/photo-1490114538077-0a7f8cb49891?w=600", None, 1, 1, 1),
            (2, "Women", "women", "Ethnic, fusion and designer women wear", "https://images.unsplash.com/photo-1525507119028-ed4c629a60a3?w=600", None, 2, 1, 1),
            (3, "Kids", "kids", "Comfortable, stylish clothing for boys and girls", "https://images.unsplash.com/photo-1519457431-44ccd64a579b?w=600", None, 3, 1, 1),
            (4, "Footwear", "footwear", "Premium leather shoes, casual sneakers and sandals", "https://images.unsplash.com/photo-1549298916-b41d501d3772?w=600", None, 4, 1, 1),
            (5, "Accessories", "accessories", "Watches, belts, sunglasses and wallets", "https://images.unsplash.com/photo-1523275335684-37898b6baf30?w=600", None, 5, 0, 1),
            # Subcategories
            (6, "Formal Shirts", "men-shirts", "Crisp cotton and linen shirts", None, 1, 1, 0, 1),
            (7, "Ethnic Kurtas", "men-ethnic", "Festive kurtas and sherwanis", None, 1, 2, 0, 1),
            (8, "Sarees & Lehengas", "women-sarees", "Banarasi silk and designer sarees", None, 2, 1, 0, 1),
        ]
        cursor.executemany("""
            INSERT OR IGNORE INTO categories (id, name, slug, description, image_url, parent_id, sort_order, show_on_home, is_active)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
        """, categories_data)

        # 3. Seed Brands
        brands_data = [
            (1, "Manyavar", "manyavar", "https://images.unsplash.com/photo-brand1", 1),
            (2, "Libas", "libas", "https://images.unsplash.com/photo-brand2", 1),
            (3, "Peter England", "peter-england", "https://images.unsplash.com/photo-brand3", 1),
            (4, "Allen Solly", "allen-solly", "https://images.unsplash.com/photo-brand4", 1),
        ]
        cursor.executemany("""
            INSERT OR IGNORE INTO brands (id, name, slug, logo_url, is_active)
            VALUES (?, ?, ?, ?, ?);
        """, brands_data)

        # 4. Seed Variables & Values
        cursor.execute("INSERT OR IGNORE INTO variables (id, name) VALUES (1, 'Size');")
        cursor.execute("INSERT OR IGNORE INTO variables (id, name) VALUES (2, 'Colour');")

        sizes = [(1, 1, "S", 1), (2, 1, "M", 2), (3, 1, "L", 3), (4, 1, "XL", 4), (5, 1, "XXL", 5)]
        cursor.executemany("INSERT OR IGNORE INTO variable_values (id, variable_id, label, sort_order) VALUES (?, ?, ?, ?);", sizes)

        colors = [(6, 2, "Black", 1), (7, 2, "Navy Blue", 2), (8, 2, "White", 3), (9, 2, "Maroon", 4)]
        cursor.executemany("INSERT OR IGNORE INTO variable_values (id, variable_id, label, sort_order) VALUES (?, ?, ?, ?);", colors)

        # 5. Seed Products
        products_data = [
            (1, "Men Slim Fit Cotton Shirt", 6, 1, 1, "men-slim-fit-cotton-shirt", "Peter England", "active", 1499.00, 899.00, 500.00, "same_price"),
            (2, "Royal Silk Blend Sherwani Set", 7, 1, 1, "royal-silk-blend-sherwani-set", "Manyavar", "active", 8999.00, 4999.00, 3000.00, "same_price"),
            (3, "Pure Banarasi Silk Saree", 8, 1, 0, "pure-banarasi-silk-saree", "Libas", "active", 4999.00, 2499.00, 1500.00, "same_price"),
        ]
        cursor.executemany("""
            INSERT OR IGNORE INTO products (id, name, category_id, is_variable, is_new, slug, brand, status, mrp, selling_price, cost_price, pricing_mode)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
        """, products_data)

        # Product Descriptions
        descriptions = [
            (1, 1, "Premium cotton shirt", json.dumps(["100% Breathable Cotton", "Slim Fit Design", "Easy Iron Finish"]), "Full description for slim fit cotton shirt...", json.dumps(["Machine wash warm", "Do not bleach"]), json.dumps(["1 x Shirt"]), json.dumps([{"key": "Fabric", "value": "100% Cotton"}, {"key": "Fit", "value": "Slim Fit"}])),
            (2, 2, "Festive silk sherwani", json.dumps(["Rich Silk Blend", "Intricate Embroidery", "Includes Pyjama"]), "Full description for royal sherwani...", json.dumps(["Dry clean only"]), json.dumps(["1 x Sherwani", "1 x Pyjama"]), json.dumps([{"key": "Fabric", "value": "Silk Blend"}])),
            (3, 3, "Traditional silk saree", json.dumps(["Handwoven Silk", "Zari Border", "Includes Blouse Piece"]), "Full description for Banarasi saree...", json.dumps(["Dry clean only"]), json.dumps(["1 x Saree", "1 x Blouse Piece"]), json.dumps([{"key": "Fabric", "value": "Banarasi Silk"}])),
        ]
        cursor.executemany("""
            INSERT OR IGNORE INTO product_descriptions (id, product_id, short_description, highlights, full_description, wash_care, package_contents, specifications)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?);
        """, descriptions)

        # Product Inventory
        inventory = [
            (1, 1, "MB-MEN-SHIRT-001", 1, 45, 5, "in_stock"),
            (2, 2, "MB-MEN-SHERW-002", 1, 20, 3, "in_stock"),
            (3, 3, "MB-WOM-SAREE-003", 1, 15, 2, "in_stock"),
        ]
        cursor.executemany("""
            INSERT OR IGNORE INTO product_inventory (id, product_id, sku, manage_stock, stock_quantity, low_stock_threshold, stock_status)
            VALUES (?, ?, ?, ?, ?, ?, ?);
        """, inventory)

        # Product Policies
        policies = [
            (1, 1, "7 Days Return & Exchange", "No Warranty", json.dumps(["Cash on Delivery", "100% Original", "Free Delivery"])),
            (2, 2, "7 Days Return & Exchange", "1 Year Brand Warranty", json.dumps(["Cash on Delivery", "Express Delivery"])),
            (3, 3, "7 Days Return & Exchange", "No Warranty", json.dumps(["100% Original", "Free Delivery"])),
        ]
        cursor.executemany("""
            INSERT OR IGNORE INTO product_policies (id, product_id, return_policy, warranty_period, service_badges)
            VALUES (?, ?, ?, ?, ?);
        """, policies)

        # Product Variants (Product 1)
        cursor.execute("INSERT OR IGNORE INTO product_variants (id, product_id, price, mrp, stock, sort_order) VALUES (1, 1, 899.00, 1499.00, 25, 1);")
        cursor.execute("INSERT OR IGNORE INTO product_variants (id, product_id, price, mrp, stock, sort_order) VALUES (2, 1, 899.00, 1499.00, 20, 2);")
        # Product 2
        cursor.execute("INSERT OR IGNORE INTO product_variants (id, product_id, price, mrp, stock, sort_order) VALUES (3, 2, 4999.00, 8999.00, 20, 1);")
        # Product 3
        cursor.execute("INSERT OR IGNORE INTO product_variants (id, product_id, price, mrp, stock, sort_order) VALUES (4, 3, 2499.00, 4999.00, 15, 1);")

        # Variant Images
        var_images = [
            (1, 1, "https://images.unsplash.com/photo-1596755094514-f87e34085b2c?w=600", 1),
            (2, 2, "https://images.unsplash.com/photo-1602810318383-e386cc2a3ccf?w=600", 1),
            (3, 3, "https://images.unsplash.com/photo-1583391733956-3750e0ff4e8b?w=600", 1),
            (4, 4, "https://images.unsplash.com/photo-1610030469983-98e550d6193c?w=600", 1),
        ]
        cursor.executemany("INSERT OR IGNORE INTO variant_images (id, variant_id, image_url, sort_order) VALUES (?, ?, ?, ?);", var_images)

        # Variant Sizes
        var_sizes = [
            (1, 1, "M", 10), (2, 1, "L", 15),
            (3, 2, "M", 10), (4, 2, "L", 10),
            (5, 3, "L", 10), (6, 3, "XL", 10),
            (7, 4, "Free Size", 15),
        ]
        cursor.executemany("INSERT OR IGNORE INTO variant_sizes (id, variant_id, size_name, stock) VALUES (?, ?, ?, ?);", var_sizes)

        # 6. Seed Address & Order for Demo Customer
        cursor.execute("""
            INSERT OR IGNORE INTO addresses (id, user_id, full_name, phone, pincode, state, city, house_no, road_area, landmark, address_line1, is_default)
            VALUES (1, 2, 'Demo Customer', '+919876543211', '302001', 'Rajasthan', 'Jaipur', 'Flat 402', 'MI Road', 'Near City Mall', 'Flat 402, MI Road, Near City Mall', 1);
        """)

        cursor.execute("""
            INSERT OR IGNORE INTO orders (id, user_id, address_id, payment_method, payment_status, order_status, total_amount, razorpay_order_id, notes, timeline)
            VALUES ('ORD-SEED-001', 2, 1, 'ONLINE', 'Paid', 'Delivered', 899.00, 'order_seed_dummy_123', '[]', '[]');
        """)

        cursor.execute("""
            INSERT OR IGNORE INTO order_items (id, order_id, variant_id, quantity, price_at_purchase)
            VALUES (1, 'ORD-SEED-001', 1, 1, 899.00);
        """)

        conn.commit()
        print("[SUCCESS] Local SQLite database seeded with default Admin, Customer, Categories, Brands & Products!")
        print("  Super Admin : admin@mababa.store  (Password: Admin@12345)")
        print("  Customer    : customer@mababa.store  (Password: Customer@12345)")
    finally:
        conn.close()

if __name__ == "__main__":
    seed_sqlite()

