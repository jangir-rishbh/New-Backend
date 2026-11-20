# Subcategory L3 Variables & Advanced Variable System Architecture Plan

> **Goal:** Subcategory L3 (Leaf Category) ke edit modal me Category-specific Variables select karne ka option dena, Advanced Variable Management Form (Type, Unit System, Display Type, Color Hex Code, Reordering) build karna, aur Variables Table me **"Categories Used"** column aur full statistics provide karna.

---

## 1. Executive Summary & Flow Architecture

E-commerce systems (jaise Myntra, Amazon, Shopify) me har category ke liye alag attributes hote hain:
- **T-Shirts (L3):** `Clothing Size` (S, M, L, XL), `Colour`
- **Sneakers (L3):** `Footwear Size` (UK 6, 7, 8, 9, 10), `Colour`
- **Jeans / Trousers (L3):** `Men Waist Size` (28, 30, 32, 34), `Colour`, `Inseam Length`

Agar sabhi categories ke liye saare variables global ho jayein, to product add karte samay seller ko Footwear Size T-Shirt me bhi dikhta hai jo catalog me chaos create karta hai. 

Is problem ka solution hai:
1. **Category $\leftrightarrow$ Variable Mapping (`category_variables`):** L3 Subcategory ke edit me Admin choose karega ki is category me kaun-se variables use honge.
2. **Variable Table with "Categories Used":** Har variable ke aage count dikhega ki yeh kitni categories me link hai (e.g. `Clothing Size` $\rightarrow$ 12 Categories).
3. **Advanced Add/Edit Variable Form:** Type (Size/Colour/etc.), Unit/Size System (UK/India, US, EU), Display Type (Buttons/Dropdown/Swatches), aur Values me **Color Hex Code** aur **Individual Add/Edit/Delete/Reorder** support.

---

## 2. Database Schema Changes (SQLite)

### A. New Junction Table: `category_variables`
```sql
CREATE TABLE IF NOT EXISTS category_variables (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    category_id INTEGER NOT NULL REFERENCES categories(id) ON DELETE CASCADE,
    variable_id INTEGER NOT NULL REFERENCES variables(id) ON DELETE CASCADE,
    is_required INTEGER DEFAULT 0,
    sort_order INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(category_id, variable_id)
);

CREATE INDEX IF NOT EXISTS idx_cat_var_cat ON category_variables(category_id);
CREATE INDEX IF NOT EXISTS idx_cat_var_var ON category_variables(variable_id);
```

### B. Upgrades to Existing Table: `variables`
```sql
ALTER TABLE variables ADD COLUMN variable_type TEXT DEFAULT 'custom'; 
-- Values: 'size', 'color', 'material', 'fit', 'custom'

ALTER TABLE variables ADD COLUMN unit_system TEXT DEFAULT NULL;
-- Values: 'UK / India', 'US', 'EU', 'Standard (S, M, L)', 'Inches', 'CM', NULL

ALTER TABLE variables ADD COLUMN display_type TEXT DEFAULT 'buttons';
-- Values: 'buttons', 'dropdown', 'color_swatch', 'radio'

ALTER TABLE variables ADD COLUMN is_active INTEGER DEFAULT 1;

ALTER TABLE variables ADD COLUMN created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP;
```

### C. Upgrades to Existing Table: `variable_values`
```sql
ALTER TABLE variable_values ADD COLUMN value TEXT DEFAULT NULL;
-- Slug or identifier (e.g. 'black', 'uk-8', 'cotton')

ALTER TABLE variable_values ADD COLUMN color_hex TEXT DEFAULT NULL;
-- Hex Code for Color Type (e.g. '#000000', '#FFFFFF', '#1E3A8A')
```

---

## 3. Add / Edit Variable Form (Fields & Specifications)

Admin jab **"+ Add Variable"** ya existing variable ke **"Edit"** par click karega:

| Field Name | Type / UI Control | Options / Values | Example |
| :--- | :--- | :--- | :--- |
| **Variable Name** | Text Input (`required`) | String (2-50 chars) | `"Men Footwear Size"`, `"Colour"` |
| **Variable Type** | Dropdown Select (`required`) | `Size`, `Colour`, `Material`, `Fit`, `Style`, `Custom` | `"Size"` |
| **Unit / Size System** | Text Input + Suggestions | `UK / India`, `US`, `EU`, `Standard (S, M, L)`, `Inches (Waist)`, `CM`, `None` | `"UK / India"` |
| **Display Type** | Segmented / Select | `Buttons (Pills)`, `Dropdown`, `Color Swatches`, `Radio` | `"Buttons"` |
| **Status** | Toggle Switch / Segmented | `Active` (1), `Inactive` (0) | `Active` |

### Dynamic Values Manager (Add, Edit, Delete & Reorder)
Har value item ke liye ek interactive list/table hogi:
1. **Drag / Move Handle (Reorder):** Up `↑` / Down `↓` buttons ya drag handle se sort order change hoga.
2. **Label:** Text input (e.g. `"Black"`, `"UK 8"`, `"XL"`).
3. **Value / Slug:** Auto-generated ya manual (e.g. `"black"`, `"uk-8"`).
4. **Color Hex Picker (Colour Type hone par):**
   - Clickable native Color Picker `<input type="color">`.
   - Text Hex Input (e.g. `#000000`, `#FFFFFF`).
   - Round color circle preview!
   - Common apparel quick chips (Black, White, Navy, Red, Olive, Beige, Grey).
5. **Delete Row:** `🗑️` button (at least 1 value required).
6. **Add Value Button:** `+ Add Another Value` button at the bottom.

---

## 4. Subcategory L3 Edit Modal: "Select Variables" Feature

Jab Admin **Categories** page par kisi **Level 3 (Leaf Category)** ko Edit ya Add karta hai:
- Category Form Modal me jab Level 3 detect hoga, ek dedicated card aayega: **"Assigned Variables (Sizes, Colors, Attributes)"**.
- Wahan available variables checkable badges ke roop me dikhenge (e.g. `[✓ Clothing Size]`, `[✓ Colour]`, `[Men Footwear Size]`).
- Save karne par `variableIds` backend ko pass hoga aur `category_variables` me store ho jayega.

---

## 5. Variables Table: "Categories Used" & Statistics

Table columns:
- **Variable Name:** e.g. `Clothing Size`
- **Type & Unit:** e.g. `Size • Standard (S, M, L)`
- **Values:** e.g. `S, M, L, XL, XXL` (badge format with color swatches)
- **Count:** e.g. `5`
- **Categories Used:** e.g. `12 Categories` badge with hover preview
- **Status:** `Active / Inactive`
- **Actions:** Edit & Delete

---

## 6. Expert Suggestions & Recommendations

1. **Smart Defaults by Category Group:**
   Topwear group ke naye L3 items ko by default `Clothing Size` + `Colour` suggest karein, jisse seller/admin ko manually har baar select na karna pade.
2. **Product Form Smart Filtering:**
   Product add karte samay Category chunne ke baad sirf wahi variables auto-load hon jo us L3 category me assigned hain. Isse product creation 10x fast aur error-free ho jata hai.
3. **Color Hex Presets:**
   Apparel ke standard colors ke 1-click presets provide karein (Black `#000000`, White `#FFFFFF`, Navy `#001F3F`, etc.).
4. **Quick Reordering:**
   Drag-and-drop ke sath `↑` / `↓` buttons rakhein taaki mobile/touch devices par smooth experience rahe.
