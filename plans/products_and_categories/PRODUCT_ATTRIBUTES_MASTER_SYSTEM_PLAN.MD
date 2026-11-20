# Product Attributes Master System Architecture & Implementation Plan

> **Goal:** Admin Panel me **"Product Attributes"** ka master management system create karna (Sidebar link, Management Page `/attributes`, aur Add/Edit Attribute Form with dynamic values, input type, display type, allow custom value, status).

---

## 1. Concept: Product Variables vs Product Attributes

| Feature | **Product Variables (Variants)** | **Product Attributes (Specifications)** |
| :--- | :--- | :--- |
| **Example** | `Size` (S, M, L), `Colour` (Black, Red), `Shoe Size` (UK 8, 9) | `Fabric` (Cotton), `Fit` (Slim), `Pattern` (Solid), `Neck Type` (Round), `Sleeve Type` (Full) |
| **Inventory Impact** | **SKU & Stock Change:** Har variant ka alag SKU, stock aur alag photo hoti hai. | **No Stock Impact:** Ye poore product ki specification hoti hai. |
| **Customer Experience** | Size & Color select karke Cart me add karta hai. | Product Details tab me **Specifications Table** dekhta hai aur catalog me filter karta hai. |

---

## 2. Database Schema (SQLite)

### Table 1: `attributes` (Master Attributes)
```sql
CREATE TABLE IF NOT EXISTS attributes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,          -- e.g. 'Fabric', 'Fit', 'Pattern', 'Neck Type'
    slug TEXT NOT NULL UNIQUE,          -- e.g. 'fabric', 'fit', 'pattern', 'neck-type'
    input_type TEXT DEFAULT 'select',   -- 'select', 'multiselect', 'text', 'buttons'
    display_type TEXT DEFAULT 'dropdown',-- 'dropdown', 'chips', 'badges'
    allow_custom INTEGER DEFAULT 1,     -- 1 = Yes, 0 = No
    is_active INTEGER DEFAULT 1,        -- 1 = Active, 0 = Inactive
    sort_order INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_attr_slug ON attributes(slug);
```

### Table 2: `attribute_values` (Preset Master Values)
```sql
CREATE TABLE IF NOT EXISTS attribute_values (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    attribute_id INTEGER NOT NULL REFERENCES attributes(id) ON DELETE CASCADE,
    label TEXT NOT NULL,                -- e.g. 'Cotton', 'Denim', 'Linen', 'Silk', 'Rayon'
    value TEXT NOT NULL,                -- e.g. 'cotton', 'denim', 'linen', 'silk', 'rayon'
    sort_order INTEGER DEFAULT 0,
    is_active INTEGER DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_attr_val_attr ON attribute_values(attribute_id);
```

---

## 3. Default Seed Data (Apparel Master Attributes)

1. **Fabric:** Cotton, Denim, Linen, Polyester, Silk, Rayon, Wool, Georgette, Chiffon
2. **Fit:** Slim Fit, Regular Fit, Relaxed Fit, Loose / Oversized, Skinny
3. **Pattern:** Solid / Plain, Printed, Striped, Checked, Floral, Colorblocked, Graphic
4. **Neck Type:** Round Neck, V-Neck, Polo Collar, Mandarin Collar, Hooded, Crew Neck
5. **Sleeve Type:** Full Sleeve, Half Sleeve, Sleeveless, 3/4th Sleeve, Short Sleeve
6. **Sole Material:** Rubber, EVA, TPR, Phylon, Leather, Polyurethane (PU)
7. **Occasion:** Casual, Formal, Party, Sports / Activewear, Festive, Daily Wear

---

## 4. Admin Panel UI & Routing

1. **Sidebar Navigation Item:**
   - Link: `/attributes`
   - Label: `Product Attributes`
   - Icon: `Tags`
2. **Management Page (`/attributes`):**
   - Header with Search bar & `+ Add Attribute` button
   - Data Table: Attribute Name, Type, Values (with preview badges), Status, Actions (Edit, Delete)
3. **Add/Edit Attribute Form Modal:**
   - Attribute Name *
   - Input Type * (Dropdown / Select, Multi-Select, Text Input, Buttons / Chips)
   - Display Type (Dropdown, Chips / Pills, Badges)
   - Allow Custom Value (Yes / No toggle)
   - Status (Active / Inactive)
   - Dynamic Values Manager (Add, Edit, Delete, Reorder `↑` `↓`)
