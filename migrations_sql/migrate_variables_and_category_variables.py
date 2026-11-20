import sqlite3

def run_migration():
    conn = sqlite3.connect('E:/django-backend/db.sqlite3')
    cur = conn.cursor()

    # 1. Create category_variables junction table
    cur.execute('''
    CREATE TABLE IF NOT EXISTS category_variables (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        category_id INTEGER NOT NULL REFERENCES categories(id) ON DELETE CASCADE,
        variable_id INTEGER NOT NULL REFERENCES variables(id) ON DELETE CASCADE,
        is_required INTEGER DEFAULT 0,
        sort_order INTEGER DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(category_id, variable_id)
    )
    ''')
    cur.execute('CREATE INDEX IF NOT EXISTS idx_cat_var_cat ON category_variables(category_id)')
    cur.execute('CREATE INDEX IF NOT EXISTS idx_cat_var_var ON category_variables(variable_id)')
    print("category_variables table ensured.")

    # 2. Check and add columns to variables table
    cur.execute('PRAGMA table_info(variables)')
    var_cols = [c[1] for c in cur.fetchall()]
    print('Existing variables columns:', var_cols)

    if 'variable_type' not in var_cols:
        cur.execute("ALTER TABLE variables ADD COLUMN variable_type TEXT DEFAULT 'custom'")
        print('Added variable_type to variables')
    if 'unit_system' not in var_cols:
        cur.execute("ALTER TABLE variables ADD COLUMN unit_system TEXT DEFAULT NULL")
        print('Added unit_system to variables')
    if 'display_type' not in var_cols:
        cur.execute("ALTER TABLE variables ADD COLUMN display_type TEXT DEFAULT 'buttons'")
        print('Added display_type to variables')
    if 'is_active' not in var_cols:
        cur.execute("ALTER TABLE variables ADD COLUMN is_active INTEGER DEFAULT 1")
        print('Added is_active to variables')
    if 'created_at' not in var_cols:
        cur.execute("ALTER TABLE variables ADD COLUMN created_at TEXT DEFAULT NULL")
        print('Added created_at to variables')

    # 3. Check and add columns to variable_values table
    cur.execute('PRAGMA table_info(variable_values)')
    val_cols = [c[1] for c in cur.fetchall()]
    print('Existing variable_values columns:', val_cols)

    if 'value' not in val_cols:
        cur.execute("ALTER TABLE variable_values ADD COLUMN value TEXT DEFAULT NULL")
        print('Added value to variable_values')
    if 'color_hex' not in val_cols:
        cur.execute("ALTER TABLE variable_values ADD COLUMN color_hex TEXT DEFAULT NULL")
        print('Added color_hex to variable_values')

    # 4. Normalize existing variable data
    # Variable 1: Size
    cur.execute("""
    UPDATE variables 
    SET variable_type = 'size', unit_system = 'Standard (S, M, L)', display_type = 'buttons', is_active = 1
    WHERE id = 1
    """)

    # Variable 2: Colour
    cur.execute("""
    UPDATE variables 
    SET variable_type = 'color', unit_system = NULL, display_type = 'color_swatch', is_active = 1
    WHERE id = 2
    """)

    # Variable 4: Size shoes -> Men Footwear Size
    cur.execute("""
    UPDATE variables 
    SET name = 'Men Footwear Size', variable_type = 'size', unit_system = 'UK / India', display_type = 'buttons', is_active = 1
    WHERE id = 4
    """)

    # Let's add 'Men Waist Size' if not exists
    cur.execute("SELECT id FROM variables WHERE name = 'Men Waist Size'")
    waist_var = cur.fetchone()
    if not waist_var:
        cur.execute("""
        INSERT INTO variables (name, variable_type, unit_system, display_type, is_active)
        VALUES ('Men Waist Size', 'size', 'Inches', 'buttons', 1)
        """)
        waist_id = cur.lastrowid
        for idx, sz in enumerate(['28', '30', '32', '34', '36', '38']):
            cur.execute("""
            INSERT INTO variable_values (variable_id, label, value, sort_order)
            VALUES (?, ?, ?, ?)
            """, (waist_id, sz, sz, idx))
        print("Created Men Waist Size variable with values.")

    # Populate color hex codes for Variable 2
    color_map = {
        'black': '#000000',
        'white': '#FFFFFF',
        'red': '#EF4444',
        'blue': '#3B82F6',
        'yellow': '#EAB308',
        'green': '#22C55E',
        'grey': '#6B7280',
        'sky blue': '#38BDF8',
        'pink': '#EC4899',
        'mahroom': '#800000',
        'maroon': '#800000',
    }
    cur.execute("SELECT id, label FROM variable_values WHERE variable_id = 2")
    for val_id, lbl in cur.fetchall():
        key = lbl.strip().lower()
        hex_code = color_map.get(key, '#64748B')
        cur.execute("UPDATE variable_values SET color_hex = ?, value = ? WHERE id = ?", (hex_code, key, val_id))

    # Link some L3 categories to variables as initial seed
    # E.g. Find all Level 3 subcategories under Topwear (Men) and link to Size (1) and Colour (2)
    cur.execute("""
    SELECT c.id FROM categories c
    JOIN categories p ON c.parent_id = p.id
    WHERE p.name IN ('Topwear', 'T-Shirts & Polos', 'Casual & Formal Shirts', 'Sweaters & Cardigans')
    """)
    topwear_leaf_ids = [r[0] for r in cur.fetchall()]
    for cat_id in topwear_leaf_ids:
        cur.execute("INSERT OR IGNORE INTO category_variables (category_id, variable_id) VALUES (?, 1)", (cat_id,))
        cur.execute("INSERT OR IGNORE INTO category_variables (category_id, variable_id) VALUES (?, 2)", (cat_id,))

    # Find Footwear leaf categories and link to Footwear Size (4) and Colour (2)
    cur.execute("""
    SELECT c.id FROM categories c
    JOIN categories p ON c.parent_id = p.id
    WHERE p.name LIKE '%Footwear%' OR c.name LIKE '%Sneakers%' OR c.name LIKE '%Shoes%'
    """)
    footwear_leaf_ids = [r[0] for r in cur.fetchall()]
    for cat_id in footwear_leaf_ids:
        cur.execute("INSERT OR IGNORE INTO category_variables (category_id, variable_id) VALUES (?, 4)", (cat_id,))
        cur.execute("INSERT OR IGNORE INTO category_variables (category_id, variable_id) VALUES (?, 2)", (cat_id,))

    # Find Bottomwear leaf categories and link to Men Waist Size and Colour (2)
    cur.execute("SELECT id FROM variables WHERE name = 'Men Waist Size'")
    w_row = cur.fetchone()
    if w_row:
        w_id = w_row[0]
        cur.execute("""
        SELECT c.id FROM categories c
        JOIN categories p ON c.parent_id = p.id
        WHERE p.name LIKE '%Bottomwear%' OR c.name LIKE '%Jeans%' OR c.name LIKE '%Trousers%'
        """)
        bottomwear_leaf_ids = [r[0] for r in cur.fetchall()]
        for cat_id in bottomwear_leaf_ids:
            cur.execute("INSERT OR IGNORE INTO category_variables (category_id, variable_id) VALUES (?, ?)", (cat_id, w_id))
            cur.execute("INSERT OR IGNORE INTO category_variables (category_id, variable_id) VALUES (?, 2)", (cat_id,))

    conn.commit()
    print("Database migration & seed completed successfully!")

if __name__ == '__main__':
    run_migration()
