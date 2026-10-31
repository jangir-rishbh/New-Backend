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

def reset_and_seed_dummy_data():
    print("Resetting local SQLite database (wiping old dummy data)...")
    
    # Import setup_sqlite to recreate clean tables
    from setup_sqlite import setup_sqlite, SCHEMA_SQL
    
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()

    tables = [
        "refresh_tokens", "wishlist", "cart", "order_items", "orders",
        "addresses", "product_filters", "product_seo", "product_tax",
        "product_shipping", "product_policies", "product_inventory",
        "product_descriptions", "variant_value_pivot", "variant_images",
        "variant_sizes", "product_variants", "products", "variable_values",
        "variables", "brands", "categories", "user_details", "admin_users", "profiles"
    ]

    try:
        cursor.execute("PRAGMA foreign_keys = OFF;")
        for t in tables:
            cursor.execute(f"DROP TABLE IF EXISTS {t};")
        cursor.execute("PRAGMA foreign_keys = ON;")
        conn.commit()
        print("[SUCCESS] All old tables cleared.")

        # Recreate fresh tables
        cursor.executescript(SCHEMA_SQL)
        conn.commit()
        print("[SUCCESS] 25 clean tables initialized.")

        # ==========================================
        # 1. PROFILES & ADMIN USERS
        # ==========================================
        admin_pass = hash_pw("Rishbh@12345")
        manager_pass = hash_pw("Manager@12345")
        customer_pass = hash_pw("Customer@12345")

        profiles = [
            (1, "Rishabh Lamdiwal", "rishbhlamdiwal@gmail.com", admin_pass, "+919876543210", 1, "active", "super_admin"),
            (2, "Store Manager", "manager@mababa.store", manager_pass, "+919876543211", 1, "active", "admin"),
            (3, "Rahul Sharma", "customer@mababa.store", customer_pass, "+919876543212", 1, "active", "customer"),
        ]
        cursor.executemany("""
            INSERT INTO profiles (id, full_name, email, password_hash, phone, email_verified, status, role)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?);
        """, profiles)

        admin_users = [
            (1, 1, 1), # user 1 is super admin
            (2, 2, 0), # user 2 is admin
        ]
        cursor.executemany("INSERT INTO admin_users (id, user_id, is_super_admin) VALUES (?, ?, ?);", admin_users)

        user_details = [
            (1, 1, "Male", "1992-04-12", "https://images.unsplash.com/photo-1534528741775-53994a69daeb?w=200"),
            (2, 2, "Female", "1996-08-25", "https://images.unsplash.com/photo-1544005313-94ddf0286df2?w=200"),
            (3, 3, "Male", "1998-11-05", "https://images.unsplash.com/photo-1507003211169-0a1dd7228f2d?w=200"),
        ]
        cursor.executemany("INSERT INTO user_details (id, user_id, gender, dob, profile_image_url) VALUES (?, ?, ?, ?, ?);", user_details)

        # ==========================================
        # 2. CATEGORIES (5 Main Categories: Men, Women, Kids, Footwear, Accessories)
        # ==========================================
        categories = [
            (1, "Men", "men", "Premium menswear and ethnic collection", "https://images.unsplash.com/photo-1490114538077-0a7f8cb49891?w=600", None, 1, 1, 1),
            (2, "Women", "women", "Ethnic, fusion and designer women wear", "https://images.unsplash.com/photo-1525507119028-ed4c629a60a3?w=600", None, 2, 1, 1),
            (3, "Kids", "kids", "Comfortable, stylish clothing for boys and girls", "https://images.unsplash.com/photo-1519457431-44ccd64a579b?w=600", None, 3, 1, 1),
            (4, "Footwear", "footwear", "Premium leather shoes, casual sneakers and sandals", "https://images.unsplash.com/photo-1549298916-b41d501d3772?w=600", None, 4, 1, 1),
            (5, "Accessories", "accessories", "Watches, belts, sunglasses and wallets", "https://images.unsplash.com/photo-1523275335684-37898b6baf30?w=600", None, 5, 1, 1),
            # Subcategories
            (6, "Formal Shirts", "men-formal-shirts", "Crisp cotton and linen formal shirts", "https://images.unsplash.com/photo-1596755094514-f87e34085b2c?w=600", 1, 1, 0, 1),
            (7, "Ethnic Kurtas", "men-ethnic-kurtas", "Festive kurtas and sherwanis", "https://images.unsplash.com/photo-1583391733956-3750e0ff4e8b?w=600", 1, 2, 0, 1),
            (8, "Sarees & Lehengas", "women-sarees", "Banarasi silk and designer wedding sarees", "https://images.unsplash.com/photo-1610030469983-98e550d6193c?w=600", 2, 1, 0, 1),
        ]
        cursor.executemany("""
            INSERT INTO categories (id, name, slug, description, image_url, parent_id, sort_order, show_on_home, is_active)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
        """, categories)

        # ==========================================
        # 3. BRANDS
        # ==========================================
        brands = [
            (1, "Manyavar", "manyavar", "https://images.unsplash.com/photo-1544816155-12df9643f363?w=200", 1),
            (2, "Peter England", "peter-england", "https://images.unsplash.com/photo-1523381210434-271e8be1f52b?w=200", 1),
            (3, "Libas", "libas", "https://images.unsplash.com/photo-1509631179647-0177331693ae?w=200", 1),
            (4, "Fabindia", "fabindia", "https://images.unsplash.com/photo-1515886657613-9f3515b0c78f?w=200", 1),
            (5, "Allen Solly", "allen-solly", "https://images.unsplash.com/photo-1445205170230-053b83016050?w=200", 1),
            (6, "Raymond", "raymond", "https://images.unsplash.com/photo-1490578474895-699cd4e2cf59?w=200", 1),
        ]
        cursor.executemany("INSERT INTO brands (id, name, slug, logo_url, is_active) VALUES (?, ?, ?, ?, ?);", brands)

        # ==========================================
        # 4. VARIABLES & VALUES
        # ==========================================
        cursor.execute("INSERT INTO variables (id, name) VALUES (1, 'Colour');")
        cursor.execute("INSERT INTO variables (id, name) VALUES (2, 'Size');")

        variable_values = [
            # Colours
            (1, 1, "Black", 1),
            (2, 1, "Navy Blue", 2),
            (3, 1, "Maroon", 3),
            (4, 1, "White", 4),
            (5, 1, "Sky Blue", 5),
            (6, 1, "Grey", 6),
            (7, 1, "Brown", 7),
            (8, 1, "Beige", 8),
            (9, 1, "Olive Green", 9),
            (10, 1, "Gold", 10),
            (11, 1, "Pink", 11),
            (12, 1, "Silver", 12),
            (13, 1, "Mustard Yellow", 13),
            (14, 1, "Emerald Green", 14),
            (15, 1, "Royal Blue", 15),
            # Sizes
            (16, 2, "S", 1),
            (17, 2, "M", 2),
            (18, 2, "L", 3),
            (19, 2, "XL", 4),
            (20, 2, "XXL", 5),
            (21, 2, "Free Size", 6),
            (22, 2, "UK 6", 7),
            (23, 2, "UK 7", 8),
            (24, 2, "UK 8", 9),
            (25, 2, "UK 9", 10),
            (26, 2, "UK 10", 11),
        ]
        cursor.executemany("INSERT INTO variable_values (id, variable_id, label, sort_order) VALUES (?, ?, ?, ?);", variable_values)

        # ==========================================
        # 5. 50 DUMMY PRODUCTS (10 PER MAIN CATEGORY)
        # ==========================================
        # Format:
        # id, cat_id, name, slug, brand, mrp, price, cost, is_new,
        # short_desc, highlights, full_desc, fabric, pattern, fit, occasion,
        # var1: (color_id, color_name, img_url),
        # var2: (color_id, color_name, img_url),
        # sizes_list

        products_def = [
            # ----------------------------------------------------
            # CATEGORY 1: MEN (IDs 1 - 10)
            # ----------------------------------------------------
            {
                "id": 1, "cat_id": 1, "name": "Men Classic Slim Fit Formal Shirt",
                "slug": "men-classic-slim-fit-formal-shirt", "brand": "Peter England",
                "mrp": 1599.00, "price": 899.00, "cost": 450.00, "is_new": 1,
                "short_desc": "Crisp 100% long-staple cotton formal shirt for office and corporate events.",
                "highlights": ["100% Long-Staple Cotton", "Wrinkle Resistant", "Spread Collar", "Slim Tailored Fit"],
                "full_desc": "Step into the boardroom with undeniable confidence. Tailored from premium breathable cotton, this formal shirt offers a sharp silhouette and supreme comfort all day long.",
                "fabric": "100% Cotton", "pattern": "Solid", "fit": "Slim Fit", "occasion": "Formal",
                "var1": (4, "White", "https://images.unsplash.com/photo-1596755094514-f87e34085b2c?w=600"),
                "var2": (5, "Sky Blue", "https://images.unsplash.com/photo-1602810318383-e386cc2a3ccf?w=600"),
                "sizes": ["S", "M", "L", "XL"]
            },
            {
                "id": 2, "cat_id": 1, "name": "Royal Silk Embroidered Sherwani Set",
                "slug": "royal-silk-embroidered-sherwani-set", "brand": "Manyavar",
                "mrp": 11999.00, "price": 6499.00, "cost": 3500.00, "is_new": 1,
                "short_desc": "Regal festive sherwani featuring intricate gold threadwork and silk churidar.",
                "highlights": ["Rich Silk Blend", "Handcrafted Zari Embroidery", "Includes Silk Churidar", "Jacquard Weave"],
                "full_desc": "Designed for grand weddings and celebrations. Features majestic embroidery along the mandarin collar and cuffs, paired with a matching tonal silk churidar.",
                "fabric": "Silk Blend", "pattern": "Embroidered", "fit": "Tailored Fit", "occasion": "Wedding",
                "var1": (3, "Maroon", "https://images.unsplash.com/photo-1583391733956-3750e0ff4e8b?w=600"),
                "var2": (2, "Navy Blue", "https://images.unsplash.com/photo-1617137984095-74e4e5e3613f?w=600"),
                "sizes": ["38", "40", "42", "44"]
            },
            {
                "id": 3, "cat_id": 1, "name": "Premium Cotton Checkered Casual Shirt",
                "slug": "premium-cotton-checkered-casual-shirt", "brand": "Allen Solly",
                "mrp": 1899.00, "price": 999.00, "cost": 500.00, "is_new": 0,
                "short_desc": "Stylish yarn-dyed checkered cotton shirt with button-down collar.",
                "highlights": ["100% Breathable Cotton", "Pre-washed for Ultra Softness", "Button-Down Collar"],
                "full_desc": "Elevate your weekend style with this vibrant checkered casual shirt. Perfect for brunch or casual outings paired with denim or chinos.",
                "fabric": "Cotton", "pattern": "Checkered", "fit": "Regular Fit", "occasion": "Casual",
                "var1": (2, "Navy Blue", "https://images.unsplash.com/photo-1603252109303-2751441dd157?w=600"),
                "var2": (3, "Maroon", "https://images.unsplash.com/photo-1596755094514-f87e34085b2c?w=600"),
                "sizes": ["S", "M", "L", "XL"]
            },
            {
                "id": 4, "cat_id": 1, "name": "Tailored Fit Formal Business Trousers",
                "slug": "tailored-fit-formal-business-trousers", "brand": "Raymond",
                "mrp": 2499.00, "price": 1499.00, "cost": 750.00, "is_new": 0,
                "short_desc": "Wrinkle-free poly-viscose blend formal trousers with flexi-waistband.",
                "highlights": ["Poly-Viscose Stretch Fabric", "Stain & Crease Resistant", "Comfort Expandable Waist"],
                "full_desc": "A daily wardrobe essential for working professionals. Clean front silhouette with discreet expansion waistband for maximum workday ease.",
                "fabric": "Poly-Viscose", "pattern": "Solid", "fit": "Slim Fit", "occasion": "Formal",
                "var1": (1, "Black", "https://images.unsplash.com/photo-1624378439575-d8705ad7ae80?w=600"),
                "var2": (6, "Grey", "https://images.unsplash.com/photo-1507679799987-c73779587ccf?w=600"),
                "sizes": ["30", "32", "34", "36"]
            },
            {
                "id": 5, "cat_id": 1, "name": "Solid Polo Collar Breathable Cotton T-Shirt",
                "slug": "solid-polo-collar-breathable-cotton-t-shirt", "brand": "Peter England",
                "mrp": 1299.00, "price": 699.00, "cost": 350.00, "is_new": 1,
                "short_desc": "Pique knit breathable cotton polo t-shirt with ribbed collar and cuffs.",
                "highlights": ["100% Pique Cotton", "Bio-Washed Finish", "Fade-Resistant Colors"],
                "full_desc": "Combines sporty elegance with breathable luxury. The bio-washed pique knit offers soft feel and durability through countless washes.",
                "fabric": "Pique Cotton", "pattern": "Solid", "fit": "Regular Fit", "occasion": "Casual",
                "var1": (9, "Olive Green", "https://images.unsplash.com/photo-1581655353564-df123a1eb820?w=600"),
                "var2": (4, "White", "https://images.unsplash.com/photo-1521572267360-ee0c2909d518?w=600"),
                "sizes": ["M", "L", "XL", "XXL"]
            },
            {
                "id": 6, "cat_id": 1, "name": "Traditional Silk Nehru Jacket Kurta Set",
                "slug": "traditional-silk-nehru-jacket-kurta-set", "brand": "Manyavar",
                "mrp": 4999.00, "price": 2999.00, "cost": 1500.00, "is_new": 1,
                "short_desc": "Banarasi brocade sleeveless Nehru jacket with solid kurta pyjama.",
                "highlights": ["Intricate Woven Jacquard", "Includes Kurta & Churidar", "Metallic Antique Buttons"],
                "full_desc": "Make an impressive festive impression. The sleeveless Nehru jacket is adorned with timeless motifs and paired with a classic solid base kurta.",
                "fabric": "Silk Blend", "pattern": "Jacquard", "fit": "Regular Fit", "occasion": "Festive",
                "var1": (10, "Gold", "https://images.unsplash.com/photo-1507679799987-c73779587ccf?w=600"),
                "var2": (2, "Navy Blue", "https://images.unsplash.com/photo-1583391733956-3750e0ff4e8b?w=600"),
                "sizes": ["38", "40", "42"]
            },
            {
                "id": 7, "cat_id": 1, "name": "Vintage Washed Slim Stretch Denim Jeans",
                "slug": "vintage-washed-slim-stretch-denim-jeans", "brand": "Allen Solly",
                "mrp": 2999.00, "price": 1699.00, "cost": 850.00, "is_new": 0,
                "short_desc": "Authentic 5-pocket stretch denim with subtle whisker washing.",
                "highlights": ["98% Cotton 2% Elastane", "Durable Rivets & YKK Zip", "Flexible All-Day Movement"],
                "full_desc": "Crafted from heavy-duty stretch denim treated with artisanal washing techniques for a lived-in vintage feel that conforms to your movement.",
                "fabric": "Stretch Denim", "pattern": "Washed", "fit": "Slim Fit", "occasion": "Casual",
                "var1": (2, "Navy Blue", "https://images.unsplash.com/photo-1542272604-780c96856592?w=600"),
                "var2": (1, "Black", "https://images.unsplash.com/photo-1541099649105-f69ad21f3246?w=600"),
                "sizes": ["30", "32", "34", "36"]
            },
            {
                "id": 8, "cat_id": 1, "name": "Classic Two-Piece Business Formal Suit",
                "slug": "classic-two-piece-business-formal-suit", "brand": "Raymond",
                "mrp": 14999.00, "price": 8999.00, "cost": 4800.00, "is_new": 1,
                "short_desc": "Exquisite wool-rich business suit featuring notched lapel blazer and trousers.",
                "highlights": ["Fine Wool Blend", "Satin Inner Lining", "Includes Single-Breasted Blazer & Trousers"],
                "full_desc": "The benchmark of refined executive tailoring. Structured shoulder contours, hand-finished lapels, and razor-sharp trousers for momentous occasions.",
                "fabric": "Wool Blend", "pattern": "Solid", "fit": "Tailored Fit", "occasion": "Formal",
                "var1": (1, "Black", "https://images.unsplash.com/photo-1594938298603-c8148c4dae35?w=600"),
                "var2": (2, "Navy Blue", "https://images.unsplash.com/photo-1507679799987-c73779587ccf?w=600"),
                "sizes": ["38", "40", "42", "44"]
            },
            {
                "id": 9, "cat_id": 1, "name": "Pure Linen Breathable Mandarin Short Kurta",
                "slug": "pure-linen-breathable-mandarin-short-kurta", "brand": "Fabindia",
                "mrp": 2199.00, "price": 1299.00, "cost": 650.00, "is_new": 0,
                "short_desc": "100% natural European flax linen short kurta for effortless everyday styling.",
                "highlights": ["100% Organic Linen", "Hypoallergenic & Cool", "Mandarin Collar & Coconut Shell Buttons"],
                "full_desc": "Embrace organic texture and breezy elegance. Spun from pure flax linen that gets softer with every wash, suitable for warm weather and relaxed celebrations.",
                "fabric": "100% Linen", "pattern": "Solid", "fit": "Comfort Fit", "occasion": "Casual",
                "var1": (4, "White", "https://images.unsplash.com/photo-1506794778202-cad84cf45f1d?w=600"),
                "var2": (5, "Sky Blue", "https://images.unsplash.com/photo-1583391733956-3750e0ff4e8b?w=600"),
                "sizes": ["M", "L", "XL"]
            },
            {
                "id": 10, "cat_id": 1, "name": "Italian Tailored Single-Breasted Blazer",
                "slug": "italian-tailored-single-breasted-blazer", "brand": "Raymond",
                "mrp": 7999.00, "price": 4499.00, "cost": 2200.00, "is_new": 1,
                "short_desc": "Smart-casual single-breasted blazer with patch pockets and notch lapels.",
                "highlights": ["Poly-Viscose Blend", "Double Back Vent", "Versatile Styling with Chinos or Jeans"],
                "full_desc": "Effortlessly transitions between formal summits and evening dinners. Features structured shoulders, pick-stitch detailing, and dual back vents.",
                "fabric": "Poly-Viscose", "pattern": "Textured", "fit": "Slim Fit", "occasion": "Party",
                "var1": (2, "Navy Blue", "https://images.unsplash.com/photo-1507003211169-0a1dd7228f2d?w=600"),
                "var2": (6, "Grey", "https://images.unsplash.com/photo-1594938298603-c8148c4dae35?w=600"),
                "sizes": ["38", "40", "42"]
            },

            # ----------------------------------------------------
            # CATEGORY 2: WOMEN (IDs 11 - 20)
            # ----------------------------------------------------
            {
                "id": 11, "cat_id": 2, "name": "Pure Banarasi Zari Woven Silk Saree",
                "slug": "pure-banarasi-zari-woven-silk-saree", "brand": "Libas",
                "mrp": 5999.00, "price": 2999.00, "cost": 1500.00, "is_new": 1,
                "short_desc": "Authentic Banarasi katan silk saree featuring intricate gold zari floral brocade.",
                "highlights": ["Pure Katan Silk", "Gold Zari Floral Weave", "Includes Unstitched Blouse Piece", "Heirloom Quality"],
                "full_desc": "A tribute to Varanasi's celebrated weaving heritage. Woven with pure gold zari threads on rich lustrous silk, finished with an elaborate pallu design.",
                "fabric": "Banarasi Silk", "pattern": "Zari Brocade", "fit": "Regular", "occasion": "Festive",
                "var1": (3, "Maroon", "https://images.unsplash.com/photo-1610030469983-98e550d6193c?w=600"),
                "var2": (14, "Emerald Green", "https://images.unsplash.com/photo-1584917865442-de89df76afd3?w=600"),
                "sizes": ["Free Size"]
            },
            {
                "id": 12, "cat_id": 2, "name": "Designer Floral Embroidered Anarkali Set",
                "slug": "designer-floral-embroidered-anarkali-set", "brand": "Fabindia",
                "mrp": 4499.00, "price": 2499.00, "cost": 1200.00, "is_new": 0,
                "short_desc": "Graceful flared cotton anarkali kurta paired with palazzo and chiffon dupatta.",
                "highlights": ["Breathable Rayon Cotton", "Gota Patti Work", "Printed Cotton Dupatta", "Flared Hemline"],
                "full_desc": "Swirl through festive gatherings with timeless grace. Embellished with shimmering gota borders and paired with elasticated palazzos.",
                "fabric": "Rayon Cotton", "pattern": "Floral", "fit": "Flared", "occasion": "Festive",
                "var1": (5, "Sky Blue", "https://images.unsplash.com/photo-1584917865442-de89df76afd3?w=600"),
                "var2": (11, "Pink", "https://images.unsplash.com/photo-1515886657613-9f3515b0c78f?w=600"),
                "sizes": ["S", "M", "L", "XL"]
            },
            {
                "id": 13, "cat_id": 2, "name": "Handblock Printed Straight Cotton Kurti",
                "slug": "handblock-printed-straight-cotton-kurti", "brand": "Fabindia",
                "mrp": 1799.00, "price": 899.00, "cost": 450.00, "is_new": 0,
                "short_desc": "Artisanal handblock printed straight-cut kurti with 3/4 sleeves and side slits.",
                "highlights": ["100% Pure Mulmul Cotton", "Eco-Friendly Vegetable Dyes", "Keyhole Neckline"],
                "full_desc": "Crafted by master artisans in Bagru, Rajasthan. The feather-light mulmul cotton keeps you cool while the traditional motifs celebrate artisanal craft.",
                "fabric": "Mulmul Cotton", "pattern": "Block Print", "fit": "Straight", "occasion": "Casual",
                "var1": (13, "Mustard Yellow", "https://images.unsplash.com/photo-1515886657613-9f3515b0c78f?w=600"),
                "var2": (4, "White", "https://images.unsplash.com/photo-1583391733975-ae908e2e0ea8?w=600"),
                "sizes": ["S", "M", "L", "XL"]
            },
            {
                "id": 14, "cat_id": 2, "name": "Heavy Embroidered Bridal Velvet Lehenga Choli",
                "slug": "heavy-embroidered-bridal-velvet-lehenga-choli", "brand": "Libas",
                "mrp": 18999.00, "price": 9999.00, "cost": 5200.00, "is_new": 1,
                "short_desc": "Royal micro-velvet bridal lehenga with heavy dori, sequin, and zari handwork.",
                "highlights": ["Rich Micro Velvet", "Double Can-Can Inner Lining", "Includes Embroidered Blouse & Net Dupatta"],
                "full_desc": "Make your wedding day magical with this show-stopping velvet bridal lehenga, laden with handcrafted antique gold zari and glistening sequins.",
                "fabric": "Micro Velvet", "pattern": "Zari & Sequin", "fit": "Flared", "occasion": "Wedding",
                "var1": (3, "Maroon", "https://images.unsplash.com/photo-1509631179647-0177331693ae?w=600"),
                "var2": (11, "Pink", "https://images.unsplash.com/photo-1610030469983-98e550d6193c?w=600"),
                "sizes": ["Free Size (Semi-Stitched)"]
            },
            {
                "id": 15, "cat_id": 2, "name": "Floral Tiered Georgette Summer Maxi Dress",
                "slug": "floral-tiered-georgette-summer-maxi-dress", "brand": "Libas",
                "mrp": 2999.00, "price": 1499.00, "cost": 750.00, "is_new": 1,
                "short_desc": "Flowy tiered maxi dress in lightweight georgette with smocked bodice.",
                "highlights": ["Breezy Chiffon Georgette", "Smocked Stretchy Bust", "Tiered Ruffle Hem"],
                "full_desc": "Your go-to vacation and resort outfit. Lightweight layered fabric sways gracefully in the breeze, with comfortable smocked elastic tailoring.",
                "fabric": "Georgette", "pattern": "Floral", "fit": "Flared", "occasion": "Casual",
                "var1": (5, "Sky Blue", "https://images.unsplash.com/photo-1572804013309-59a88b7e92f1?w=600"),
                "var2": (8, "Beige", "https://images.unsplash.com/photo-1525507119028-ed4c629a60a3?w=600"),
                "sizes": ["S", "M", "L"]
            },
            {
                "id": 16, "cat_id": 2, "name": "Lucknowi Chikankari Hand Embroidered Kurta Set",
                "slug": "lucknowi-chikankari-hand-embroidered-kurta-set", "brand": "Fabindia",
                "mrp": 3999.00, "price": 2199.00, "cost": 1100.00, "is_new": 1,
                "short_desc": "Hand-embroidered Lucknowi chikankari straight kurta with matching inner and pants.",
                "highlights": ["Authentic Bakhiya & Phanda Stitches", "Includes Cotton Slip & Trousers", "Breathable Modal Fabric"],
                "full_desc": "An ode to Awadh's intricate royal embroidery. Pure modal silk kurta hand-worked with shadow-work chikankari patterns for understated luxury.",
                "fabric": "Modal Cotton", "pattern": "Chikankari", "fit": "Straight", "occasion": "Festive",
                "var1": (4, "White", "https://images.unsplash.com/photo-1617627143750-d86bc21e42bb?w=600"),
                "var2": (11, "Pink", "https://images.unsplash.com/photo-1515886657613-9f3515b0c78f?w=600"),
                "sizes": ["S", "M", "L", "XL"]
            },
            {
                "id": 17, "cat_id": 2, "name": "Printed Georgette Ruffle Party Wear Saree",
                "slug": "printed-georgette-ruffle-party-wear-saree", "brand": "Libas",
                "mrp": 3499.00, "price": 1799.00, "cost": 900.00, "is_new": 0,
                "short_desc": "Ready-to-wear pre-stitched ruffled party saree with embellished waist belt.",
                "highlights": ["Pre-Pleated Ruffle Tier Design", "Includes Embroidered Belt", "Lightweight Georgette"],
                "full_desc": "Drape elegance in under a minute! Modern ready-to-wear saree with tiered ruffles that flatter every curve, complemented by a beaded waist belt.",
                "fabric": "Georgette", "pattern": "Solid Ruffle", "fit": "Regular", "occasion": "Party",
                "var1": (1, "Black", "https://images.unsplash.com/photo-1566174053879-31528523f8ae?w=600"),
                "var2": (3, "Maroon", "https://images.unsplash.com/photo-1610030469983-98e550d6193c?w=600"),
                "sizes": ["Free Size"]
            },
            {
                "id": 18, "cat_id": 2, "name": "Cotton Linen A-Line Contemporary Fusion Tunic",
                "slug": "cotton-linen-a-line-contemporary-fusion-tunic", "brand": "Fabindia",
                "mrp": 1999.00, "price": 1099.00, "cost": 550.00, "is_new": 0,
                "short_desc": "Modern asymmetrical A-line tunic featuring contrast buttons and side pocket.",
                "highlights": ["Linen Cotton Blend", "Functional Deep Side Pocket", "Asymmetrical Modern Hem"],
                "full_desc": "Perfect blend of Indian heritage fabric with Western silhouette. Style it casually over straight trousers, culottes, or skinny jeans.",
                "fabric": "Linen Blend", "pattern": "Textured", "fit": "A-Line", "occasion": "Casual",
                "var1": (8, "Beige", "https://images.unsplash.com/photo-1583391733975-ae908e2e0ea8?w=600"),
                "var2": (9, "Olive Green", "https://images.unsplash.com/photo-1525507119028-ed4c629a60a3?w=600"),
                "sizes": ["M", "L", "XL"]
            },
            {
                "id": 19, "cat_id": 2, "name": "Foil Printed Silk Festive Straight Kurta",
                "slug": "foil-printed-silk-festive-straight-kurta", "brand": "Libas",
                "mrp": 2499.00, "price": 1299.00, "cost": 650.00, "is_new": 1,
                "short_desc": "Gleaming metallic foil printed chanderi silk straight kurta with round neck.",
                "highlights": ["Lustrous Chanderi Silk", "Gold Foil Floral Print", "Soft Cotton Lining"],
                "full_desc": "Add a golden touch to puja and festive evenings. Rich jewel tones enhanced with glistening gold foil motifs that catch the light effortlessly.",
                "fabric": "Chanderi Silk", "pattern": "Foil Print", "fit": "Straight", "occasion": "Festive",
                "var1": (15, "Royal Blue", "https://images.unsplash.com/photo-1544441893-675973e31985?w=600"),
                "var2": (10, "Gold", "https://images.unsplash.com/photo-1509631179647-0177331693ae?w=600"),
                "sizes": ["S", "M", "L", "XL"]
            },
            {
                "id": 20, "cat_id": 2, "name": "Handloom Chanderi Silk Salwar Suit with Dupatta",
                "slug": "handloom-chanderi-silk-salwar-suit-with-dupatta", "brand": "Fabindia",
                "mrp": 4999.00, "price": 2799.00, "cost": 1400.00, "is_new": 1,
                "short_desc": "Three-piece chanderi silk salwar suit with woven zari border and floral dupatta.",
                "highlights": ["Handwoven Chanderi Silk", "Includes Straight Kurta, Pants & Dupatta", "Zari Woven Border"],
                "full_desc": "Understated regal grandeur. Handcrafted with traditional chanderi weaving, paired with a matching zari-bordered dupatta for celebratory gatherings.",
                "fabric": "Chanderi Silk", "pattern": "Woven Zari", "fit": "Regular Fit", "occasion": "Festive",
                "var1": (14, "Emerald Green", "https://images.unsplash.com/photo-1525507119028-ed4c629a60a3?w=600"),
                "var2": (13, "Mustard Yellow", "https://images.unsplash.com/photo-1515886657613-9f3515b0c78f?w=600"),
                "sizes": ["M", "L", "XL"]
            },

            # ----------------------------------------------------
            # CATEGORY 3: KIDS (IDs 21 - 30)
            # ----------------------------------------------------
            {
                "id": 21, "cat_id": 3, "name": "Boys Traditional Pure Cotton Kurta Pyjama",
                "slug": "boys-traditional-pure-cotton-kurta-pyjama", "brand": "Manyavar",
                "mrp": 1999.00, "price": 999.00, "cost": 500.00, "is_new": 1,
                "short_desc": "Soft hypoallergenic cotton festive kurta pyjama set for young boys.",
                "highlights": ["100% Breathable Cotton", "Gentle Elastic Pyjama", "Skin-Friendly Dyes"],
                "full_desc": "Let your little champion celebrate in pure comfort. Gentle on sensitive skin with vibrant festive accents and easy-wear elasticated pyjama.",
                "fabric": "Cotton", "pattern": "Solid", "fit": "Comfort", "occasion": "Festive",
                "var1": (13, "Mustard Yellow", "https://images.unsplash.com/photo-1519457431-44ccd64a579b?w=600"),
                "var2": (3, "Maroon", "https://images.unsplash.com/photo-1508214751196-bcfd4ca60f91?w=600"),
                "sizes": ["3-4 Y", "5-6 Y", "7-8 Y", "9-10 Y"]
            },
            {
                "id": 22, "cat_id": 3, "name": "Girls Festive Jacquard Flared Lehenga Choli",
                "slug": "girls-festive-jacquard-flared-lehenga-choli", "brand": "Libas",
                "mrp": 3499.00, "price": 1799.00, "cost": 900.00, "is_new": 1,
                "short_desc": "Ready-to-wear brocade lehenga choli with soft cotton lining for girls.",
                "highlights": ["Brocade Jacquard Fabric", "Pure Cotton Inner Lining", "Lightweight Net Dupatta"],
                "full_desc": "Sparkle and twirl with happiness! Designed with soft inner lining preventing any itchiness, with vibrant ethnic motifs ideal for festive celebrations.",
                "fabric": "Silk Jacquard", "pattern": "Woven", "fit": "Flared", "occasion": "Festive",
                "var1": (11, "Pink", "https://images.unsplash.com/photo-1508214751196-bcfd4ca60f91?w=600"),
                "var2": (10, "Gold", "https://images.unsplash.com/photo-1519457431-44ccd64a579b?w=600"),
                "sizes": ["3-4 Y", "5-6 Y", "7-8 Y", "9-10 Y"]
            },
            {
                "id": 23, "cat_id": 3, "name": "Boys Graphic Printed Organic Cotton T-Shirt",
                "slug": "boys-graphic-printed-organic-cotton-t-shirt", "brand": "Allen Solly",
                "mrp": 899.00, "price": 449.00, "cost": 200.00, "is_new": 0,
                "short_desc": "Super soft 100% organic cotton crew-neck t-shirt with playful graphic print.",
                "highlights": ["Organic Combed Cotton", "Non-Toxic Water-Based Inks", "Tagless Neck Label"],
                "full_desc": "Built for active play! Features durable double-stitched hems, tagless back neck for irritation-free comfort, and vibrant cool graphics.",
                "fabric": "Organic Cotton", "pattern": "Graphic Print", "fit": "Regular", "occasion": "Casual",
                "var1": (5, "Sky Blue", "https://images.unsplash.com/photo-1503919545889-aef636e10ad4?w=600"),
                "var2": (4, "White", "https://images.unsplash.com/photo-1518831959646-742c3a14ebf7?w=600"),
                "sizes": ["3-4 Y", "5-6 Y", "7-8 Y", "9-10 Y"]
            },
            {
                "id": 24, "cat_id": 3, "name": "Girls Sleeveless Floral Party Wear Frock",
                "slug": "girls-sleeveless-floral-party-wear-frock", "brand": "Allen Solly",
                "mrp": 1999.00, "price": 999.00, "cost": 500.00, "is_new": 0,
                "short_desc": "Charming fit-and-flare birthday party frock with bow sash and tiered tulle.",
                "highlights": ["Soft Satin & Tulle Mesh", "Cotton Lining", "Back Zipper & Satin Tie Sash"],
                "full_desc": "Make your little princess shine on her special day. Fluffy soft tulle skirt lined with pure cotton to ensure supreme comfort and zero prickling.",
                "fabric": "Satin Tulle", "pattern": "Floral", "fit": "Fit & Flare", "occasion": "Party",
                "var1": (11, "Pink", "https://images.unsplash.com/photo-1518831959646-742c3a14ebf7?w=600"),
                "var2": (4, "White", "https://images.unsplash.com/photo-1508214751196-bcfd4ca60f91?w=600"),
                "sizes": ["3-4 Y", "5-6 Y", "7-8 Y"]
            },
            {
                "id": 25, "cat_id": 3, "name": "Boys Stretchable Elastic Waistband Denim Jeans",
                "slug": "boys-stretchable-elastic-waistband-denim-jeans", "brand": "Peter England",
                "mrp": 1699.00, "price": 899.00, "cost": 450.00, "is_new": 0,
                "short_desc": "Durable stretch denim pants featuring internal elastic drawstring waist.",
                "highlights": ["Super Stretch Denim", "Adjustable Inner Drawcord", "Reinforced Knee Panels"],
                "full_desc": "Engineered for active kids who never stop moving. Stretch denim paired with an adjustable drawstring waist means a secure fit as they grow.",
                "fabric": "Stretch Denim", "pattern": "Solid", "fit": "Regular Fit", "occasion": "Casual",
                "var1": (2, "Navy Blue", "https://images.unsplash.com/photo-1596870230751-ebdfce98ec42?w=600"),
                "var2": (1, "Black", "https://images.unsplash.com/photo-1543332164-6e82f355badc?w=600"),
                "sizes": ["3-4 Y", "5-6 Y", "7-8 Y", "9-10 Y"]
            },
            {
                "id": 26, "cat_id": 3, "name": "Girls Summer Ruffled Top & Shorts Co-ord Set",
                "slug": "girls-summer-ruffled-top-and-shorts-co-ord-set", "brand": "Libas",
                "mrp": 1499.00, "price": 799.00, "cost": 400.00, "is_new": 1,
                "short_desc": "Two-piece breezy cotton co-ord set with ruffle sleeves and paperbag shorts.",
                "highlights": ["100% Breathable Cotton", "Paperbag Elasticated Waist", "Vibrant Summer Prints"],
                "full_desc": "Sunny day adventures made stylish and easy! Breathable lightweight cotton with flutter sleeves and comfortable matching shorts.",
                "fabric": "Cotton", "pattern": "Printed", "fit": "Relaxed", "occasion": "Casual",
                "var1": (13, "Mustard Yellow", "https://images.unsplash.com/photo-1522075469751-3a6694fb2f61?w=600"),
                "var2": (5, "Sky Blue", "https://images.unsplash.com/photo-1518831959646-742c3a14ebf7?w=600"),
                "sizes": ["3-4 Y", "5-6 Y", "7-8 Y"]
            },
            {
                "id": 27, "cat_id": 3, "name": "Boys Formal Three-Piece Waistcoat Suit Set",
                "slug": "boys-formal-three-piece-waistcoat-suit-set", "brand": "Peter England",
                "mrp": 3999.00, "price": 1999.00, "cost": 1000.00, "is_new": 1,
                "short_desc": "Dapper gentleman set with tailored waistcoat, crisp shirt, tie, and trousers.",
                "highlights": ["Complete 4-Piece Formal Ensemble", "Includes Bow-Tie & Pocket Square", "Soft Poly-Cotton"],
                "full_desc": "Turn heads at weddings and formal banquets! Dapper three-piece set that makes young gentlemen look delightfully sharp and sophisticated.",
                "fabric": "Poly-Cotton", "pattern": "Checkered", "fit": "Tailored", "occasion": "Party",
                "var1": (6, "Grey", "https://images.unsplash.com/photo-1622290291468-a28f7a7dc6a8?w=600"),
                "var2": (2, "Navy Blue", "https://images.unsplash.com/photo-1502980426475-b83966705988?w=600"),
                "sizes": ["5-6 Y", "7-8 Y", "9-10 Y"]
            },
            {
                "id": 28, "cat_id": 3, "name": "Unisex Warm Fleece Zipper Hooded Sweatshirt",
                "slug": "unisex-warm-fleece-zipper-hooded-sweatshirt", "brand": "Allen Solly",
                "mrp": 1899.00, "price": 999.00, "cost": 500.00, "is_new": 0,
                "short_desc": "Cosy brushed fleece hooded jacket with kangaroo pockets and zip front.",
                "highlights": ["Ultra Warm Brushed Fleece", "Ribbed Cuffs & Hem", "Smooth Anti-Pinch Zipper"],
                "full_desc": "Keep winter chills away in style. Crafted from plush fleece with a soft lined hood and anti-pinch zipper guard to protect gentle chins.",
                "fabric": "Brushed Fleece", "pattern": "Solid", "fit": "Regular", "occasion": "Casual",
                "var1": (3, "Maroon", "https://images.unsplash.com/photo-1543332164-6e82f355badc?w=600"),
                "var2": (6, "Grey", "https://images.unsplash.com/photo-1503919545889-aef636e10ad4?w=600"),
                "sizes": ["3-4 Y", "5-6 Y", "7-8 Y", "9-10 Y"]
            },
            {
                "id": 29, "cat_id": 3, "name": "Girls Printed Cotton Kurti Palazzo with Net Dupatta",
                "slug": "girls-printed-cotton-kurti-palazzo-with-net-dupatta", "brand": "Fabindia",
                "mrp": 2499.00, "price": 1299.00, "cost": 650.00, "is_new": 1,
                "short_desc": "Festive ethnic printed kurti with wide-leg palazzo and gold laced dupatta.",
                "highlights": ["100% Cotton Base", "Lace Border Accents", "Elastic Palazzo Waist"],
                "full_desc": "Traditional elegance tailored for young girls. Lightweight pure cotton paired with flowy palazzo pants for easy festive twirling.",
                "fabric": "Cotton", "pattern": "Ethnic Motif", "fit": "Regular", "occasion": "Festive",
                "var1": (11, "Pink", "https://images.unsplash.com/photo-1607453998774-d533f65adc99?w=600"),
                "var2": (14, "Emerald Green", "https://images.unsplash.com/photo-1522075469751-3a6694fb2f61?w=600"),
                "sizes": ["3-4 Y", "5-6 Y", "7-8 Y", "9-10 Y"]
            },
            {
                "id": 30, "cat_id": 3, "name": "Boys Smart Button-Down Striped Cotton Shirt",
                "slug": "boys-smart-button-down-striped-cotton-shirt", "brand": "Peter England",
                "mrp": 1299.00, "price": 699.00, "cost": 350.00, "is_new": 0,
                "short_desc": "Casual striped oxford cotton shirt with roll-up sleeve tabs.",
                "highlights": ["100% Oxford Cotton", "Roll-Up Sleeve Fastener", "Patch Chest Pocket"],
                "full_desc": "Smart and charming for school functions or family dinners. Made from durable oxford cotton with convertible roll-up sleeves.",
                "fabric": "Oxford Cotton", "pattern": "Striped", "fit": "Regular", "occasion": "Casual",
                "var1": (4, "White", "https://images.unsplash.com/photo-1502980426475-b83966705988?w=600"),
                "var2": (2, "Navy Blue", "https://images.unsplash.com/photo-1596870230751-ebdfce98ec42?w=600"),
                "sizes": ["3-4 Y", "5-6 Y", "7-8 Y", "9-10 Y"]
            },

            # ----------------------------------------------------
            # CATEGORY 4: FOOTWEAR (IDs 31 - 40)
            # ----------------------------------------------------
            {
                "id": 31, "cat_id": 4, "name": "Handcrafted Oxford Pure Leather Shoes",
                "slug": "handcrafted-oxford-pure-leather-shoes", "brand": "Allen Solly",
                "mrp": 3999.00, "price": 2199.00, "cost": 1100.00, "is_new": 1,
                "short_desc": "Classic lace-up formal oxford shoes made with premium top-grain leather.",
                "highlights": ["100% Genuine Top-Grain Leather", "Memory Foam Insole", "Anti-Skid TPR Sole"],
                "full_desc": "Timeless craftsmanship meeting modern ergonomics. Features cushioned arch support and a sleek chisel-toe profile that completes your business attire.",
                "fabric": "Genuine Leather", "pattern": "Solid", "fit": "Regular", "occasion": "Formal",
                "var1": (1, "Black", "https://images.unsplash.com/photo-1549298916-b41d501d3772?w=600"),
                "var2": (7, "Brown", "https://images.unsplash.com/photo-1533867617858-e7b97e060509?w=600"),
                "sizes": ["UK 7", "UK 8", "UK 9", "UK 10"]
            },
            {
                "id": 32, "cat_id": 4, "name": "Men Classic Slip-On Leather Penny Loafers",
                "slug": "men-classic-slip-on-leather-penny-loafers", "brand": "Raymond",
                "mrp": 4499.00, "price": 2499.00, "cost": 1250.00, "is_new": 1,
                "short_desc": "Hand-stitched genuine leather slip-on penny loafers with low stacked heel.",
                "highlights": ["Supple Full-Grain Leather", "Moc-Toe Hand Stitching", "Breathable Leather Lining"],
                "full_desc": "Effortless Italian-inspired sophistication. Slip these on with tailored trousers or linen shorts for an unmistakable touch of luxury.",
                "fabric": "Full-Grain Leather", "pattern": "Solid", "fit": "Regular", "occasion": "Casual",
                "var1": (7, "Brown", "https://images.unsplash.com/photo-1533867617858-e7b97e060509?w=600"),
                "var2": (1, "Black", "https://images.unsplash.com/photo-1549298916-b41d501d3772?w=600"),
                "sizes": ["UK 7", "UK 8", "UK 9", "UK 10"]
            },
            {
                "id": 33, "cat_id": 4, "name": "Lightweight Breathable Mesh Running Sneakers",
                "slug": "lightweight-breathable-mesh-running-sneakers", "brand": "Allen Solly",
                "mrp": 2999.00, "price": 1599.00, "cost": 800.00, "is_new": 0,
                "short_desc": "Engineered knit sports sneakers with high-rebound EVA cushioning.",
                "highlights": ["Breathable Flyknit Upper", "High-Rebound Shock Absorbing Sole", "Featherlight Construction"],
                "full_desc": "Run faster and walk further without fatigue. The responsive EVA midsole delivers exceptional shock absorption for your morning jogs and workouts.",
                "fabric": "Engineered Mesh", "pattern": "Knit", "fit": "Regular", "occasion": "Sports",
                "var1": (4, "White", "https://images.unsplash.com/photo-1542291026-7eec264c27ff?w=600"),
                "var2": (1, "Black", "https://images.unsplash.com/photo-1525966222134-fcfa99b8ae77?w=600"),
                "sizes": ["UK 7", "UK 8", "UK 9", "UK 10"]
            },
            {
                "id": 34, "cat_id": 4, "name": "Women Handcrafted Embroidered Leather Mojaris",
                "slug": "women-handcrafted-embroidered-leather-mojaris", "brand": "Libas",
                "mrp": 1999.00, "price": 999.00, "cost": 500.00, "is_new": 1,
                "short_desc": "Traditional Rajasthani ethnic juttis hand-embroidered with zari and mirrors.",
                "highlights": ["Genuine Leather Sole", "Padded Footbed with Bite-Free Lining", "Handmade Zari Work"],
                "full_desc": "No pinching, no shoe-bites! Built with extra double-cushioned footbeds and supple genuine leather, making them the perfect festive footwear.",
                "fabric": "Leather & Silk", "pattern": "Embroidered", "fit": "Regular", "occasion": "Festive",
                "var1": (10, "Gold", "https://images.unsplash.com/photo-1543163521-1bf539c55dd2?w=600"),
                "var2": (3, "Maroon", "https://images.unsplash.com/photo-1562273138-f46be4ebdf33?w=600"),
                "sizes": ["UK 4", "UK 5", "UK 6", "UK 7"]
            },
            {
                "id": 35, "cat_id": 4, "name": "Casual Low-Top Lace-Up Canvas Shoes",
                "slug": "casual-low-top-lace-up-canvas-shoes", "brand": "Peter England",
                "mrp": 1799.00, "price": 899.00, "cost": 450.00, "is_new": 0,
                "short_desc": "Timeless skate-inspired vulcanized canvas shoes with rubber toe-cap.",
                "highlights": ["Heavyweight Canvas Upper", "Vulcanized Waffle Rubber Sole", "Reinforced Eyelets"],
                "full_desc": "The ultimate street-style sneaker. Flexible vulcanized rubber outsole provides maximum grip and iconic casual style for daily wear.",
                "fabric": "Canvas", "pattern": "Solid", "fit": "Regular", "occasion": "Casual",
                "var1": (2, "Navy Blue", "https://images.unsplash.com/photo-1525966222134-fcfa99b8ae77?w=600"),
                "var2": (4, "White", "https://images.unsplash.com/photo-1542291026-7eec264c27ff?w=600"),
                "sizes": ["UK 7", "UK 8", "UK 9", "UK 10"]
            },
            {
                "id": 36, "cat_id": 4, "name": "Premium Genuine Leather Chelsea Ankle Boots",
                "slug": "premium-genuine-leather-chelsea-ankle-boots", "brand": "Raymond",
                "mrp": 5999.00, "price": 3499.00, "cost": 1800.00, "is_new": 1,
                "short_desc": "Sleek pull-on leather Chelsea boots with elastic side gussets and pull tabs.",
                "highlights": ["Burnished Oil-Treated Leather", "Durable Goodyear Welt Style", "Heavy-Duty Lug Sole"],
                "full_desc": "Command attention wherever you step. Premium burnished leather boots featuring stretch side panels for effortless slip-on comfort.",
                "fabric": "Genuine Leather", "pattern": "Solid", "fit": "Regular", "occasion": "Party",
                "var1": (7, "Brown", "https://images.unsplash.com/photo-1608256246200-53e635b5b65f?w=600"),
                "var2": (1, "Black", "https://images.unsplash.com/photo-1549298916-b41d501d3772?w=600"),
                "sizes": ["UK 7", "UK 8", "UK 9", "UK 10"]
            },
            {
                "id": 37, "cat_id": 4, "name": "Women Elegant Ankle-Strap Stiletto Party Heels",
                "slug": "women-elegant-ankle-strap-stiletto-party-heels", "brand": "Libas",
                "mrp": 3299.00, "price": 1799.00, "cost": 900.00, "is_new": 1,
                "short_desc": "3.5-inch slender stiletto heels with secure buckle ankle strap and pointed toe.",
                "highlights": ["Glossy Faux Patent Leather", "Cushioned Ball-of-Foot Pad", "3.5 Inch Stiletto Heel"],
                "full_desc": "Bring red carpet glamour to cocktail parties and evening receptions. Specially engineered with padded insoles to reduce pressure on the balls of your feet.",
                "fabric": "Patent Leather", "pattern": "Glossy", "fit": "Slim", "occasion": "Party",
                "var1": (1, "Black", "https://images.unsplash.com/photo-1562273138-f46be4ebdf33?w=600"),
                "var2": (10, "Gold", "https://images.unsplash.com/photo-1543163521-1bf539c55dd2?w=600"),
                "sizes": ["UK 4", "UK 5", "UK 6", "UK 7"]
            },
            {
                "id": 38, "cat_id": 4, "name": "Comfort Cushioned Dual-Strap Leather Sandals",
                "slug": "comfort-cushioned-dual-strap-leather-sandals", "brand": "Fabindia",
                "mrp": 2299.00, "price": 1199.00, "cost": 600.00, "is_new": 0,
                "short_desc": "Ergonomic leather slide sandals with contoured cork footbed and buckle straps.",
                "highlights": ["100% Genuine Milled Leather", "Contoured Cork Footbed", "Shock Absorbing Outsole"],
                "full_desc": "Unrivalled everyday comfort for hot summer days. The contoured natural cork footbed adapts to the unique arch of your feet with every wear.",
                "fabric": "Milled Leather", "pattern": "Solid", "fit": "Regular", "occasion": "Casual",
                "var1": (7, "Brown", "https://images.unsplash.com/photo-1560769629-975ec94e6a86?w=600"),
                "var2": (1, "Black", "https://images.unsplash.com/photo-1549298916-b41d501d3772?w=600"),
                "sizes": ["UK 7", "UK 8", "UK 9", "UK 10"]
            },
            {
                "id": 39, "cat_id": 4, "name": "Men Formal Double Monk Strap Leather Shoes",
                "slug": "men-formal-double-monk-strap-leather-shoes", "brand": "Raymond",
                "mrp": 4999.00, "price": 2799.00, "cost": 1400.00, "is_new": 1,
                "short_desc": "Double buckle monk strap dress shoes with cap toe and burnished finish.",
                "highlights": ["Hand-Burnished Calfskin", "Gunmetal Buckle Hardware", "Anti-Skid Rubber Pod Sole"],
                "full_desc": "Distinguish yourself from standard lace-ups. The double monk strap design combines European flair with boardroom-ready authority.",
                "fabric": "Calfskin Leather", "pattern": "Burnished", "fit": "Regular", "occasion": "Formal",
                "var1": (1, "Black", "https://images.unsplash.com/photo-1614252369475-531eba835eb1?w=600"),
                "var2": (7, "Brown", "https://images.unsplash.com/photo-1533867617858-e7b97e060509?w=600"),
                "sizes": ["UK 7", "UK 8", "UK 9", "UK 10"]
            },
            {
                "id": 40, "cat_id": 4, "name": "Kids Easy Velcro Lightweight Sport Sneakers",
                "slug": "kids-easy-velcro-lightweight-sport-sneakers", "brand": "Allen Solly",
                "mrp": 1899.00, "price": 999.00, "cost": 500.00, "is_new": 0,
                "short_desc": "Dual velcro strap kids trainers with non-marking rubber soles.",
                "highlights": ["Quick Dual Velcro Fasteners", "Non-Marking Anti-Slip Sole", "Padded Ankle Collar"],
                "full_desc": "No laces to trip over! Quick velcro fasteners allow young kids to independently slip them on and off with ease, while the padded collar provides gentle ankle protection.",
                "fabric": "Breathable Mesh", "pattern": "Sporty", "fit": "Regular", "occasion": "Sports",
                "var1": (5, "Sky Blue", "https://images.unsplash.com/photo-1514989940723-e8e51635b782?w=600"),
                "var2": (4, "White", "https://images.unsplash.com/photo-1542291026-7eec264c27ff?w=600"),
                "sizes": ["UK 2", "UK 3", "UK 4", "UK 5"]
            },

            # ----------------------------------------------------
            # CATEGORY 5: ACCESSORIES (IDs 41 - 50)
            # ----------------------------------------------------
            {
                "id": 41, "cat_id": 5, "name": "Classic Stainless Steel Chronograph Analog Watch",
                "slug": "classic-stainless-steel-chronograph-analog-watch", "brand": "Raymond",
                "mrp": 6999.00, "price": 3499.00, "cost": 1800.00, "is_new": 1,
                "short_desc": "Precision quartz chronograph with 50M water resistance and date display.",
                "highlights": ["Solid 316L Stainless Steel Case", "Mineral Crystal Scratch-Resistant Glass", "50M Water Resistance"],
                "full_desc": "Timeless precision on your wrist. Features a sub-dial stopwatch, glowing luminescent hour hands, and a secure butterfly deployment clasp.",
                "fabric": "Stainless Steel", "pattern": "Metallic", "fit": "Regular", "occasion": "Formal",
                "var1": (12, "Silver", "https://images.unsplash.com/photo-1523275335684-37898b6baf30?w=600"),
                "var2": (1, "Black", "https://images.unsplash.com/photo-1627123424574-724758594e93?w=600"),
                "sizes": ["Free Size"]
            },
            {
                "id": 42, "cat_id": 5, "name": "Handcrafted Reversible Top-Grain Leather Belt",
                "slug": "handcrafted-reversible-top-grain-leather-belt", "brand": "Allen Solly",
                "mrp": 1899.00, "price": 899.00, "cost": 450.00, "is_new": 0,
                "short_desc": "Two-in-one twist buckle reversible leather belt (Black and Brown).",
                "highlights": ["100% Genuine Full-Grain Leather", "360-Degree Swivel Metal Buckle", "Two Classic Colors in One"],
                "full_desc": "Double the utility with a quick twist! Flip between sleek black and warm saddle brown in seconds to perfectly match your footwear.",
                "fabric": "Full-Grain Leather", "pattern": "Solid", "fit": "Adjustable", "occasion": "Formal",
                "var1": (1, "Black", "https://images.unsplash.com/photo-1624222247344-550fb60583dc?w=600"),
                "var2": (7, "Brown", "https://images.unsplash.com/photo-1627123424574-724758594e93?w=600"),
                "sizes": ["32", "34", "36", "38"]
            },
            {
                "id": 43, "cat_id": 5, "name": "Premium RFID Protected Genuine Leather Bi-Fold Wallet",
                "slug": "premium-rfid-protected-genuine-leather-bi-fold-wallet", "brand": "Allen Solly",
                "mrp": 1599.00, "price": 799.00, "cost": 400.00, "is_new": 1,
                "short_desc": "Slim bi-fold leather wallet with 8 card slots, 2 currency compartments, and RFID blocking.",
                "highlights": ["Built-in RFID Blocking Shield", "8 Card Slots & ID Window", "Soft Napa Milled Leather"],
                "full_desc": "Keep your cards safe from digital pickpocketing. Engineered with an internal electromagnetic shield while retaining a slim, pocket-friendly profile.",
                "fabric": "Napa Leather", "pattern": "Textured", "fit": "Slim", "occasion": "Casual",
                "var1": (7, "Brown", "https://images.unsplash.com/photo-1627123424574-724758594e93?w=600"),
                "var2": (1, "Black", "https://images.unsplash.com/photo-1606503829068-193e25b1ca77?w=600"),
                "sizes": ["Free Size"]
            },
            {
                "id": 44, "cat_id": 5, "name": "Polarized Aviator Sunglasses with UV400 Protection",
                "slug": "polarized-aviator-sunglasses-with-uv400-protection", "brand": "Raymond",
                "mrp": 2499.00, "price": 1299.00, "cost": 650.00, "is_new": 0,
                "short_desc": "Classic teardrop metal aviators with polarized glare-reducing lenses.",
                "highlights": ["100% UV400 Sun Protection", "Polarized Glare-Reduction Lenses", "Lightweight Metal Alloy Frame"],
                "full_desc": "Iconic aviator styling that never goes out of fashion. Polarized optics eliminate harsh surface glare while providing complete UV eye protection.",
                "fabric": "Metal Alloy", "pattern": "Metallic", "fit": "Universal", "occasion": "Casual",
                "var1": (10, "Gold", "https://images.unsplash.com/photo-1511499767150-a48a237f0083?w=600"),
                "var2": (12, "Silver", "https://images.unsplash.com/photo-1523275335684-37898b6baf30?w=600"),
                "sizes": ["Free Size"]
            },
            {
                "id": 45, "cat_id": 5, "name": "Pure Silk Jacquard Micro-Woven Tie & Pocket Square Set",
                "slug": "pure-silk-jacquard-micro-woven-tie-and-pocket-square-set", "brand": "Raymond",
                "mrp": 1999.00, "price": 999.00, "cost": 500.00, "is_new": 1,
                "short_desc": "Handmade silk jacquard necktie with matching rolled-edge pocket square.",
                "highlights": ["100% Pure Mulberry Silk", "High-Density Jacquard Weave", "Includes Gift Storage Box"],
                "full_desc": "The finishing touch for distinguished gentlemen. Features rich micro-woven textures with wool interlining that ensures the perfect knot every time.",
                "fabric": "100% Silk", "pattern": "Micro Woven", "fit": "Standard 3-Inch", "occasion": "Formal",
                "var1": (2, "Navy Blue", "https://images.unsplash.com/photo-1598033129183-c4f50c736f10?w=600"),
                "var2": (3, "Maroon", "https://images.unsplash.com/photo-1600003014755-ba31aa59c4b6?w=600"),
                "sizes": ["Free Size"]
            },
            {
                "id": 46, "cat_id": 5, "name": "Women Traditional Zardozi Embroidered Potli Bag",
                "slug": "women-traditional-zardozi-embroidered-potli-bag", "brand": "Libas",
                "mrp": 1699.00, "price": 849.00, "cost": 420.00, "is_new": 1,
                "short_desc": "Velvet drawstring potli bag encrusted with gold zardozi embroidery and pearl tassels.",
                "highlights": ["Plush Velvet Fabric", "Handcrafted Zardozi & Sequins", "Durable Pearl Beaded Handle"],
                "full_desc": "A dazzling ethnic companion for weddings and festivities. Fits smartphones, makeup essentials, and keys securely with ornamental drawstring tassels.",
                "fabric": "Velvet", "pattern": "Zardozi", "fit": "Compact", "occasion": "Festive",
                "var1": (10, "Gold", "https://images.unsplash.com/photo-1584917865442-de89df76afd3?w=600"),
                "var2": (11, "Pink", "https://images.unsplash.com/photo-1610030469983-98e550d6193c?w=600"),
                "sizes": ["Free Size"]
            },
            {
                "id": 47, "cat_id": 5, "name": "Minimalist Water-Resistant Canvas Laptop Backpack",
                "slug": "minimalist-water-resistant-canvas-laptop-backpack", "brand": "Fabindia",
                "mrp": 3299.00, "price": 1699.00, "cost": 850.00, "is_new": 0,
                "short_desc": "Padded 15.6-inch laptop compartment backpack with vegan leather accents.",
                "highlights": ["High-Density Waterproof Canvas", "Padded 15.6-Inch Laptop Sleeve", "Ergonomic Breathable Back Panel"],
                "full_desc": "Scandinavian minimalism combined with durable functionality. Features padded laptop protection, multiple organizer slots, and luggage trolley strap.",
                "fabric": "Waterproof Canvas", "pattern": "Solid", "fit": "20 Litres", "occasion": "Casual",
                "var1": (6, "Grey", "https://images.unsplash.com/photo-1553062407-98eeb64c6a62?w=600"),
                "var2": (2, "Navy Blue", "https://images.unsplash.com/photo-1627123424574-724758594e93?w=600"),
                "sizes": ["Free Size"]
            },
            {
                "id": 48, "cat_id": 5, "name": "Rhodium-Plated Classic Cufflinks & Tie Bar Gift Set",
                "slug": "rhodium-plated-classic-cufflinks-and-tie-bar-gift-set", "brand": "Raymond",
                "mrp": 2199.00, "price": 1099.00, "cost": 550.00, "is_new": 1,
                "short_desc": "Engraved brass cufflinks and spring-action tie bar with rhodium luster.",
                "highlights": ["Anti-Tarnish Rhodium Plating", "Strong Bullet-Back Toggle Mechanism", "Luxury Velvet Presentation Box"],
                "full_desc": "The ultimate gift for the stylish professional. Hand-polished rhodium coating resists tarnishing and adds a crisp accent to French cuffs.",
                "fabric": "Brass Alloy", "pattern": "Engraved", "fit": "Standard", "occasion": "Formal",
                "var1": (12, "Silver", "https://images.unsplash.com/photo-1600003014755-ba31aa59c4b6?w=600"),
                "var2": (10, "Gold", "https://images.unsplash.com/photo-1511499767150-a48a237f0083?w=600"),
                "sizes": ["Free Size"]
            },
            {
                "id": 49, "cat_id": 5, "name": "Handspun Cashmere Blend Warm Winter Scarf Muffler",
                "slug": "handspun-cashmere-blend-warm-winter-scarf-muffler", "brand": "Fabindia",
                "mrp": 2599.00, "price": 1399.00, "cost": 700.00, "is_new": 0,
                "short_desc": "Ultra-soft woven cashmere wool scarf with subtle eyelash fringe borders.",
                "highlights": ["70% Cashmere 30% Fine Wool", "Hand-Dyed Natural Pigments", "Featherlight Warmth"],
                "full_desc": "Wrap yourself in cloud-like warmth. Woven on traditional handlooms using fine cashmere wool yarns that feel gentle and cozy against the neck.",
                "fabric": "Cashmere Blend", "pattern": "Solid Weave", "fit": "200cm x 70cm", "occasion": "Casual",
                "var1": (8, "Beige", "https://images.unsplash.com/photo-1520903920243-00d872a2d1c9?w=600"),
                "var2": (6, "Grey", "https://images.unsplash.com/photo-1553062407-98eeb64c6a62?w=600"),
                "sizes": ["Free Size"]
            },
            {
                "id": 50, "cat_id": 5, "name": "Slim Genuine Leather Cardholder & Keychain Combo",
                "slug": "slim-genuine-leather-cardholder-and-keychain-combo", "brand": "Allen Solly",
                "mrp": 1199.00, "price": 599.00, "cost": 300.00, "is_new": 0,
                "short_desc": "Front-pocket 6-slot cardholder paired with matching woven leather key fob.",
                "highlights": ["Top-Grain Milled Leather", "Central Cash Pocket", "Matching Leather Keyring"],
                "full_desc": "Declutter your pockets. Slim front-pocket profile carries your essential credit cards, transit passes, and bills without any unsightly bulk.",
                "fabric": "Milled Leather", "pattern": "Textured", "fit": "Ultra Slim", "occasion": "Casual",
                "var1": (1, "Black", "https://images.unsplash.com/photo-1606503829068-193e25b1ca77?w=600"),
                "var2": (7, "Brown", "https://images.unsplash.com/photo-1627123424574-724758594e93?w=600"),
                "sizes": ["Free Size"]
            },
        ]

        # Prepare Batch Inserts
        products_rows = []
        descriptions_rows = []
        inventory_rows = []
        policies_rows = []
        shipping_rows = []
        tax_rows = []
        filters_rows = []

        variants_rows = []
        pivots_rows = []
        images_rows = []
        sizes_rows = []

        variant_id_counter = 1
        image_id_counter = 1
        size_id_counter = 1

        for p in products_def:
            pid = p["id"]
            # 1. Product
            products_rows.append((
                pid, p["name"], p["cat_id"], 1, p["is_new"], p["slug"],
                p["brand"], "active", p["mrp"], p["price"], p["cost"], "same_price", None
            ))

            # 2. Descriptions
            descriptions_rows.append((
                pid, pid, p["short_desc"],
                json.dumps(p["highlights"]),
                p["full_desc"],
                json.dumps(["Machine wash gentle", "Warm iron", "Do not bleach"]),
                json.dumps([f"1 x {p['name']}"]),
                json.dumps([{"key": "Material", "value": p["fabric"]}, {"key": "Fit", "value": p["fit"]}])
            ))

            # 3. Inventory
            inventory_rows.append((
                pid, pid, f"MB-SKU-{pid:03d}", 1, 80, 10, "in_stock"
            ))

            # 4. Policies
            policies_rows.append((
                pid, pid, "7 Days Return & Exchange", "6 Months Brand Warranty",
                json.dumps(["Cash on Delivery", "Free Delivery", "100% Authentic Quality"])
            ))

            # 5. Shipping
            shipping_rows.append((
                pid, pid, 0.50, 30, 20, 5, "standard", "box", 0
            ))

            # 6. Tax
            gst = 5.00 if p["cat_id"] in [1, 2, 3] else (12.00 if p["cat_id"] == 4 else 18.00)
            tax_rows.append((
                pid, pid, "standard", gst, "6205", 1
            ))

            # 7. Filters
            filters_rows.append((
                pid, pid, json.dumps([p["occasion"].lower(), p["fabric"].lower(), "premium"]),
                p["fabric"], p["pattern"], "Regular", "Standard", p["fit"],
                p["occasion"], "All Season", p["var1"][1]
            ))

            # 8. Variants (2 variants per product)
            for v_idx, v_info in enumerate([p["var1"], p["var2"]], start=1):
                vid = variant_id_counter
                variant_id_counter += 1

                color_id, color_name, img_url = v_info

                variants_rows.append((
                    vid, pid, p["price"], p["mrp"], 40, v_idx
                ))

                # Pivot to color
                pivots_rows.append((vid, color_id))

                # Variant Image
                images_rows.append((image_id_counter, vid, img_url, 1))
                image_id_counter += 1

                # Sizes
                for sz in p["sizes"]:
                    sizes_rows.append((size_id_counter, vid, sz, 10))
                    size_id_counter += 1

        # Execute Batch Inserts
        cursor.executemany("""
            INSERT INTO products (id, name, category_id, is_variable, is_new, slug, brand, status, mrp, selling_price, cost_price, pricing_mode, video_url)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
        """, products_rows)

        cursor.executemany("""
            INSERT INTO product_descriptions (id, product_id, short_description, highlights, full_description, wash_care, package_contents, specifications)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?);
        """, descriptions_rows)

        cursor.executemany("""
            INSERT INTO product_inventory (id, product_id, sku, manage_stock, stock_quantity, low_stock_threshold, stock_status)
            VALUES (?, ?, ?, ?, ?, ?, ?);
        """, inventory_rows)

        cursor.executemany("""
            INSERT INTO product_policies (id, product_id, return_policy, warranty_period, service_badges)
            VALUES (?, ?, ?, ?, ?);
        """, policies_rows)

        cursor.executemany("""
            INSERT INTO product_shipping (id, product_id, weight, length, width, height, shipping_class, package_type, fragile)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
        """, shipping_rows)

        cursor.executemany("""
            INSERT INTO product_tax (id, product_id, tax_class, gst_rate, hsn_code, tax_included)
            VALUES (?, ?, ?, ?, ?, ?);
        """, tax_rows)

        cursor.executemany("""
            INSERT INTO product_filters (id, product_id, tags, fabric, pattern, sleeve, neck, fit, occasion, season, color_family)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
        """, filters_rows)

        cursor.executemany("""
            INSERT INTO product_variants (id, product_id, price, mrp, stock, sort_order)
            VALUES (?, ?, ?, ?, ?, ?);
        """, variants_rows)

        cursor.executemany("""
            INSERT INTO variant_value_pivot (variant_id, variable_value_id)
            VALUES (?, ?);
        """, pivots_rows)

        cursor.executemany("""
            INSERT INTO variant_images (id, variant_id, image_url, sort_order)
            VALUES (?, ?, ?, ?);
        """, images_rows)

        cursor.executemany("""
            INSERT INTO variant_sizes (id, variant_id, size_name, stock)
            VALUES (?, ?, ?, ?);
        """, sizes_rows)

        # ==========================================
        # 6. CUSTOMER ADDRESSES & SAMPLE ORDERS
        # ==========================================
        cursor.execute("""
            INSERT INTO addresses (id, user_id, full_name, phone, pincode, state, city, house_no, road_area, landmark, address_line1, address_type, is_default)
            VALUES (1, 3, 'Rahul Sharma', '+919876543212', '302001', 'Rajasthan', 'Jaipur', 'Flat 402, Rosewood Heights', 'MI Road', 'Near City Mall', 'Flat 402, Rosewood Heights, MI Road, Near City Mall', 'home', 1);
        """)
        cursor.execute("""
            INSERT INTO addresses (id, user_id, full_name, phone, pincode, state, city, house_no, road_area, landmark, address_line1, address_type, is_default)
            VALUES (2, 3, 'Rahul Sharma', '+919876543212', '302015', 'Rajasthan', 'Jaipur', 'Tower B, Tech Park', 'Malviya Nagar', 'Opp World Trade Park', 'Tower B, Tech Park, Malviya Nagar, Opp World Trade Park', 'office', 0);
        """)

        orders = [
            ("ORD-DEMO-2026-001", 3, 1, "ONLINE", "Paid", "Delivered", 899.00, "rzp_seed_demo_001",
             json.dumps([{"text": "Customer requested fast evening delivery"}]),
             json.dumps([{"status": "Placed", "time": "2026-10-25T10:00:00Z"}, {"status": "Delivered", "time": "2026-10-27T16:00:00Z"}])),

            ("ORD-DEMO-2026-002", 3, 1, "ONLINE", "Paid", "Shipped", 2999.00, "rzp_seed_demo_002",
             json.dumps([]),
             json.dumps([{"status": "Placed", "time": "2026-10-28T14:30:00Z"}, {"status": "Shipped", "time": "2026-10-29T11:00:00Z"}])),

            ("ORD-DEMO-2026-003", 3, 2, "COD", "Pending", "Placed", 2199.00, None,
             json.dumps([]),
             json.dumps([{"status": "Placed", "time": "2026-10-30T09:15:00Z"}])),
        ]
        cursor.executemany("""
            INSERT INTO orders (id, user_id, address_id, payment_method, payment_status, order_status, total_amount, razorpay_order_id, notes, timeline)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
        """, orders)

        order_items = [
            (1, "ORD-DEMO-2026-001", 1, 1, 899.00),
            (2, "ORD-DEMO-2026-002", 5, 1, 2999.00),
            (3, "ORD-DEMO-2026-003", 9, 1, 2199.00),
        ]
        cursor.executemany("""
            INSERT INTO order_items (id, order_id, variant_id, quantity, price_at_purchase)
            VALUES (?, ?, ?, ?, ?);
        """, order_items)

        conn.commit()
        print("\n========================================================")
        print("[SUCCESS] 50 Dummy Products (10 Per Category) Seeded Successfully!")
        print("========================================================")
        print("  Category 1 (Men)         : 10 Products (IDs 1-10)")
        print("  Category 2 (Women)       : 10 Products (IDs 11-20)")
        print("  Category 3 (Kids)        : 10 Products (IDs 21-30)")
        print("  Category 4 (Footwear)    : 10 Products (IDs 31-40)")
        print("  Category 5 (Accessories) : 10 Products (IDs 41-50)")
        print("  Total Variants           : 100 Variants (2 per product)")
        print("--------------------------------------------------------")
        print("  Super Admin : rishbhlamdiwal@gmail.com (Password: Rishbh@12345)")
        print("  Manager     : manager@mababa.store     (Password: Manager@12345)")
        print("  Customer    : customer@mababa.store    (Password: Customer@12345)")
        print("========================================================")

        # Invalidate Redis catalog cache so new products reflect instantly
        try:
            from config.product_cache import invalidate_catalog_cache
            res = invalidate_catalog_cache()
            print(f"[CACHE] Catalog cache invalidated: {res}")
        except Exception as cache_err:
            print(f"[CACHE] Note: Redis cache purge skipped: {cache_err}")

    finally:
        conn.close()

if __name__ == "__main__":
    reset_and_seed_dummy_data()
