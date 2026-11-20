import sqlite3
import os

db_path = os.path.join(os.path.dirname(__file__), "..", "db.sqlite3")
conn = sqlite3.connect(db_path)
cursor = conn.cursor()

# 1. Add scope column to attributes if not exists
cursor.execute("PRAGMA table_info(attributes)")
cols = [c[1] for c in cursor.fetchall()]
if "scope" not in cols:
    print("Adding scope column to attributes table...")
    cursor.execute("ALTER TABLE attributes ADD COLUMN scope TEXT DEFAULT 'product'")
    conn.commit()
    print("scope column added.")
else:
    print("scope column already exists.")

# Ensure existing attributes have scope = 'product'
cursor.execute("UPDATE attributes SET scope = 'product' WHERE scope IS NULL OR scope = ''")
conn.commit()

# 2. Seed standard size measurement attributes
measurements = [
    ("Chest (inch)", "chest-inch", "text", "text", 1),
    ("Length (inch)", "length-inch", "text", "text", 2),
    ("Shoulder (inch)", "shoulder-inch", "text", "text", 3),
    ("Sleeve Length (inch)", "sleeve-length-inch", "text", "text", 4),
    ("Waist (inch)", "waist-inch", "text", "text", 5),
    ("Inseam (inch)", "inseam-inch", "text", "text", 6),
    ("Hip (inch)", "hip-inch", "text", "text", 7),
    ("Foot Length (cm)", "foot-length-cm", "text", "text", 8),
]

for name, slug, in_type, disp_type, s_order in measurements:
    cursor.execute("SELECT id FROM attributes WHERE slug = ?", (slug,))
    row = cursor.fetchone()
    if not row:
        print(f"Inserting measurement attribute: {name} ({slug})")
        cursor.execute(
            """
            INSERT INTO attributes (name, slug, input_type, display_type, allow_custom, is_active, sort_order, scope)
            VALUES (?, ?, ?, ?, 1, 1, ?, 'size_measurement')
            """,
            (name, slug, in_type, disp_type, s_order)
        )
    else:
        cursor.execute("UPDATE attributes SET scope = 'size_measurement' WHERE slug = ?", (slug,))

conn.commit()

# 3. Automatically link standard measurements to Topwear L3 categories (T-Shirts, Shirts, Polos)
topwear_slugs = ['t-shirts', 'casual-shirts', 'formal-shirts', 'polos', 'sweatshirts', 'hoodies']
cursor.execute("SELECT id, name, slug FROM categories WHERE parent_id IS NOT NULL")
cats = cursor.fetchall()

# Find IDs for Chest, Length, Shoulder
cursor.execute("SELECT id, slug FROM attributes WHERE scope = 'size_measurement'")
meas_attr_map = {r[1]: r[0] for r in cursor.fetchall()}

chest_id = meas_attr_map.get("chest-inch")
length_id = meas_attr_map.get("length-inch")
shoulder_id = meas_attr_map.get("shoulder-inch")
waist_id = meas_attr_map.get("waist-inch")
inseam_id = meas_attr_map.get("inseam-inch")

for c_id, c_name, c_slug in cats:
    c_slug_lower = (c_slug or '').lower()
    c_name_lower = (c_name or '').lower()
    
    # Topwear
    if any(k in c_slug_lower or k in c_name_lower for k in ['t-shirt', 'shirt', 'polo', 'top', 'hoodie', 'jacket']):
        for attr_id in [chest_id, length_id, shoulder_id]:
            if attr_id:
                cursor.execute(
                    "INSERT OR IGNORE INTO category_attributes (category_id, attribute_id, is_required, sort_order) VALUES (?, ?, 0, 0)",
                    (c_id, attr_id)
                )
    # Bottomwear
    elif any(k in c_slug_lower or k in c_name_lower for k in ['jean', 'trouser', 'pant', 'track', 'short', 'skirt']):
        for attr_id in [waist_id, length_id, inseam_id]:
            if attr_id:
                cursor.execute(
                    "INSERT OR IGNORE INTO category_attributes (category_id, attribute_id, is_required, sort_order) VALUES (?, ?, 0, 0)",
                    (c_id, attr_id)
                )

conn.commit()
print("Migration completed successfully!")
conn.close()
