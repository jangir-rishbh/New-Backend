import sqlite3

def run_migration():
    conn = sqlite3.connect('E:/django-backend/db.sqlite3')
    cur = conn.cursor()

    # 1. Create category_attributes table
    cur.execute('''
    CREATE TABLE IF NOT EXISTS category_attributes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        category_id INTEGER NOT NULL REFERENCES categories(id) ON DELETE CASCADE,
        attribute_id INTEGER NOT NULL REFERENCES attributes(id) ON DELETE CASCADE,
        is_required INTEGER DEFAULT 0,
        sort_order INTEGER DEFAULT 0,
        created_at TEXT DEFAULT NULL,
        UNIQUE(category_id, attribute_id)
    )
    ''')
    cur.execute('CREATE INDEX IF NOT EXISTS idx_cat_attr_cat ON category_attributes(category_id)')
    cur.execute('CREATE INDEX IF NOT EXISTS idx_cat_attr_attr ON category_attributes(attribute_id)')
    print("category_attributes table ensured.")

    # 2. Lookup attribute IDs by slug
    cur.execute("SELECT slug, id FROM attributes")
    attr_map = dict(cur.fetchall())
    print("Available attributes map:", attr_map)

    fabric_id = attr_map.get("fabric")
    fit_id = attr_map.get("fit")
    pattern_id = attr_map.get("pattern")
    neck_id = attr_map.get("neck-type")
    sleeve_id = attr_map.get("sleeve-type")
    sole_id = attr_map.get("sole-material")
    occasion_id = attr_map.get("occasion")

    # 3. Seed initial mappings for Topwear L3 (T-Shirts, Polos, Shirts, Sweaters)
    cur.execute("""
    SELECT c.id, c.name FROM categories c
    JOIN categories p ON c.parent_id = p.id
    WHERE p.name IN ('Topwear', 'T-Shirts & Polos', 'Casual & Formal Shirts', 'Sweaters & Cardigans')
    """)
    topwear_leafs = cur.fetchall()
    topwear_attrs = [a for a in [fabric_id, fit_id, pattern_id, neck_id, sleeve_id, occasion_id] if a]

    for cat_id, cat_name in topwear_leafs:
        for a_id in topwear_attrs:
            cur.execute("""
            INSERT OR IGNORE INTO category_attributes (category_id, attribute_id)
            VALUES (?, ?)
            """, (cat_id, a_id))
    print(f"Mapped {len(topwear_leafs)} Topwear L3 categories to attributes {topwear_attrs}")

    # 4. Seed initial mappings for Bottomwear L3 (Jeans, Trousers, Shorts, Track Pants)
    cur.execute("""
    SELECT c.id, c.name FROM categories c
    JOIN categories p ON c.parent_id = p.id
    WHERE p.name LIKE '%Bottomwear%' OR c.name LIKE '%Jeans%' OR c.name LIKE '%Trousers%'
    """)
    bottomwear_leafs = cur.fetchall()
    bottomwear_attrs = [a for a in [fabric_id, fit_id, pattern_id, occasion_id] if a]

    for cat_id, cat_name in bottomwear_leafs:
        for a_id in bottomwear_attrs:
            cur.execute("""
            INSERT OR IGNORE INTO category_attributes (category_id, attribute_id)
            VALUES (?, ?)
            """, (cat_id, a_id))
    print(f"Mapped {len(bottomwear_leafs)} Bottomwear L3 categories to attributes {bottomwear_attrs}")

    # 5. Seed initial mappings for Footwear L3 (Sneakers, Shoes, Sandals)
    cur.execute("""
    SELECT c.id, c.name FROM categories c
    JOIN categories p ON c.parent_id = p.id
    WHERE p.name LIKE '%Footwear%' OR c.name LIKE '%Sneakers%' OR c.name LIKE '%Shoes%'
    """)
    footwear_leafs = cur.fetchall()
    footwear_attrs = [a for a in [sole_id, occasion_id, fit_id] if a]

    for cat_id, cat_name in footwear_leafs:
        for a_id in footwear_attrs:
            cur.execute("""
            INSERT OR IGNORE INTO category_attributes (category_id, attribute_id)
            VALUES (?, ?)
            """, (cat_id, a_id))
    print(f"Mapped {len(footwear_leafs)} Footwear L3 categories to attributes {footwear_attrs}")

    conn.commit()
    print("category_attributes migration & seed completed successfully!")

if __name__ == '__main__':
    run_migration()
