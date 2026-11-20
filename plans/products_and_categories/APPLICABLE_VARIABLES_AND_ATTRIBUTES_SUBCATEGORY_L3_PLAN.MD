# Applicable Variables & Applicable Attributes in Subcategory L3: Architecture Plan

> **Goal:** Subcategory Level 3 (Leaf Category, e.g. T-Shirts, Sneakers, Jeans) ke Edit/Add modal me do distinct configuration sections create karna:
> 1. **Applicable Variables (Variant Options):** Jo product variants, inventory SKUs aur color photos create karte hain (e.g. Size, Colour, Footwear Size).
> 2. **Applicable Attributes (Product Specifications):** Master attributes jo dropdown list se select honge aur product specifications/filters banenge (e.g. Fabric, Fit, Pattern, Neck Type, Sleeve Type, Sole Material).

---

## 1. Variables vs Attributes: Clear Separation

| Criteria | **Applicable Variables (Variant Matrix)** | **Applicable Attributes (Specifications & Filters)** |
| :--- | :--- | :--- |
| **Source Section** | Admin Panel $\rightarrow$ **Variables** (`/variables`) | Admin Panel $\rightarrow$ **Product Attributes** (`/attributes`) |
| **Examples** | `Clothing Size` (S, M, L), `Colour` (Black, Red), `Footwear Size` (UK 7, 8, 9) | `Fabric` (Cotton, Denim), `Fit` (Slim, Regular), `Pattern` (Solid, Printed), `Neck Type` (Round, Polo) |
| **Impact on Product** | **Alag-alag SKUs & Stock:** Red-M, Black-L alag inventory aur photos generate karte hain. | **Poore Product ki Detail:** Ek T-shirt ka fabric Cotton hai aur neck Round hai (SKU change nahi hota). |
| **UI Selection Mode** | Interactive selection cards/pills with checkmarks. | Searchable Multi-Select Dropdown with interactive removable tags/chips. |
| **Database Table** | `category_variables` | `category_attributes` (New Table) |

---

## 2. Database Schema Design (SQLite)

### Junction Table: `category_attributes`
```sql
CREATE TABLE IF NOT EXISTS category_attributes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    category_id INTEGER NOT NULL REFERENCES categories(id) ON DELETE CASCADE,
    attribute_id INTEGER NOT NULL REFERENCES attributes(id) ON DELETE CASCADE,
    is_required INTEGER DEFAULT 0,
    sort_order INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(category_id, attribute_id)
);

CREATE INDEX IF NOT EXISTS idx_cat_attr_cat ON category_attributes(category_id);
CREATE INDEX IF NOT EXISTS idx_cat_attr_attr ON category_attributes(attribute_id);
```

---

## 3. Subcategory L3 Edit Modal UI Redesign (`CategoryFormModal.tsx`)

In Level 3 Category Form:
1. **Section 1: 🧩 Applicable Variables (Variant Options)**
   - Checkable cards: `Clothing Size`, `Colour`, `Men Footwear Size`, `Men Waist Size`.
2. **Section 2: 🏷️ Applicable Attributes (Product Specifications & Filters)**
   - Searchable Dropdown List with multi-select checkboxes:
     - `Fabric (Cotton, Denim, Linen...)`
     - `Fit (Slim Fit, Regular Fit...)`
     - `Pattern (Solid, Printed...)`
     - `Neck Type (Round Neck, V-Neck...)`
     - `Sleeve Type (Full Sleeve, Half Sleeve...)`
     - `Sole Material (Rubber, EVA...)`
     - `Occasion (Casual, Formal, Party...)`
   - Selected items shown as removable tag pills (`[Fabric ✕]`, `[Fit ✕]`).

---

## 4. Backend APIs & Synchronization

- `GET /api/admin/categories`: Returns both `variableIds` and `attributeIds` with details.
- `PUT /api/admin/categories/:id`: Automatically syncs `category_variables` and `category_attributes`.
- `GET /api/admin/attributes`: Returns `categoriesUsedCount` showing how many categories use Fabric, Fit, etc.
