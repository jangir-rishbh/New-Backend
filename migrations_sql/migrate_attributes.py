import sqlite3

def run_migration():
    conn = sqlite3.connect('E:/django-backend/db.sqlite3')
    cur = conn.cursor()

    # 1. Create attributes table
    cur.execute('''
    CREATE TABLE IF NOT EXISTS attributes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL UNIQUE,
        slug TEXT NOT NULL UNIQUE,
        input_type TEXT DEFAULT 'select',
        display_type TEXT DEFAULT 'dropdown',
        allow_custom INTEGER DEFAULT 1,
        is_active INTEGER DEFAULT 1,
        sort_order INTEGER DEFAULT 0,
        created_at TEXT DEFAULT NULL
    )
    ''')
    cur.execute('CREATE INDEX IF NOT EXISTS idx_attr_slug ON attributes(slug)')
    print("attributes table ensured.")

    # 2. Create attribute_values table
    cur.execute('''
    CREATE TABLE IF NOT EXISTS attribute_values (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        attribute_id INTEGER NOT NULL REFERENCES attributes(id) ON DELETE CASCADE,
        label TEXT NOT NULL,
        value TEXT NOT NULL,
        sort_order INTEGER DEFAULT 0,
        is_active INTEGER DEFAULT 1,
        created_at TEXT DEFAULT NULL
    )
    ''')
    cur.execute('CREATE INDEX IF NOT EXISTS idx_attr_val_attr ON attribute_values(attribute_id)')
    print("attribute_values table ensured.")

    # 3. Seed default apparel master attributes
    default_attributes = [
        {
            "name": "Fabric",
            "slug": "fabric",
            "input_type": "select",
            "display_type": "dropdown",
            "allow_custom": 1,
            "values": ["Cotton", "Denim", "Linen", "Polyester", "Silk", "Rayon", "Wool", "Georgette", "Chiffon"]
        },
        {
            "name": "Fit",
            "slug": "fit",
            "input_type": "select",
            "display_type": "chips",
            "allow_custom": 0,
            "values": ["Slim Fit", "Regular Fit", "Relaxed Fit", "Loose / Oversized", "Skinny"]
        },
        {
            "name": "Pattern",
            "slug": "pattern",
            "input_type": "select",
            "display_type": "dropdown",
            "allow_custom": 1,
            "values": ["Solid / Plain", "Printed", "Striped", "Checked", "Floral", "Colorblocked", "Graphic"]
        },
        {
            "name": "Neck Type",
            "slug": "neck-type",
            "input_type": "select",
            "display_type": "dropdown",
            "allow_custom": 1,
            "values": ["Round Neck", "V-Neck", "Polo Collar", "Mandarin Collar", "Hooded", "Crew Neck"]
        },
        {
            "name": "Sleeve Type",
            "slug": "sleeve-type",
            "input_type": "select",
            "display_type": "buttons",
            "allow_custom": 0,
            "values": ["Full Sleeve", "Half Sleeve", "Sleeveless", "3/4th Sleeve", "Short Sleeve"]
        },
        {
            "name": "Sole Material",
            "slug": "sole-material",
            "input_type": "select",
            "display_type": "dropdown",
            "allow_custom": 1,
            "values": ["Rubber", "EVA", "TPR", "Phylon", "Leather", "Polyurethane (PU)"]
        },
        {
            "name": "Occasion",
            "slug": "occasion",
            "input_type": "select",
            "display_type": "chips",
            "allow_custom": 1,
            "values": ["Casual", "Formal", "Party", "Sports / Activewear", "Festive", "Daily Wear"]
        }
    ]

    for attr in default_attributes:
        cur.execute("SELECT id FROM attributes WHERE slug = ?", (attr["slug"],))
        existing = cur.fetchone()
        if not existing:
            cur.execute("""
            INSERT INTO attributes (name, slug, input_type, display_type, allow_custom, is_active)
            VALUES (?, ?, ?, ?, ?, 1)
            """, (attr["name"], attr["slug"], attr["input_type"], attr["display_type"], attr["allow_custom"]))
            attr_id = cur.lastrowid
            print(f"Created attribute: {attr['name']} (ID: {attr_id})")

            for idx, val in enumerate(attr["values"]):
                val_slug = val.lower().replace(" ", "-").replace("/", "-")
                cur.execute("""
                INSERT INTO attribute_values (attribute_id, label, value, sort_order, is_active)
                VALUES (?, ?, ?, ?, 1)
                """, (attr_id, val, val_slug, idx))
            print(f" - Seeded {len(attr['values'])} values for {attr['name']}")

    conn.commit()
    print("Attributes database migration and seed completed successfully!")

if __name__ == '__main__':
    run_migration()
