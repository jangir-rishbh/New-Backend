# Single Product Architecture & Implementation Plan (Updated)

---

## 1. Executive Summary & Core Objective

In our ecommerce fashion catalog, when **Single Product** mode is selected, the product form must adapt dynamically without unnecessary complexity:
* **Single Colour**: Exactly one colour is selected from the Category's linked `Colour` variable.
* **Available Sizes**: Checkable size pills dynamically populated from the Category's linked `Size` variable (e.g. S, M, L, XL, XXL).
* **Size-wise Inventory & Pricing Table**: Replaces separate pricing/stock inputs with a comprehensive table:
  $$\text{Columns: Size} \mid \text{SKU} \mid \text{MRP} \mid \text{Selling Price} \mid \text{Cost Price} \mid \text{Stock} \mid \text{[Dynamic Measurement Columns]} \mid \text{Action}$$
* **Category-Managed Size Measurements Control**: Dynamic measurement columns (e.g., *Chest (inch)*, *Length (inch)*, *Shoulder (inch)* for Topwear; *Waist (inch)*, *Inseam (inch)* for Bottomwear) managed at the Category level and displayed beside Stock.
* **Product Media**: Single product image gallery (Front, Back, Side, Angles) for the chosen colour.
* **Tags & Filters**: Category-linked Master Attributes (Fabric, Fit, Pattern, Neck Type, Sleeve Type, Occasion) loaded dynamically.
* **Scope**: Active **ONLY** when Single Product type is selected. (Variable Product flow will be addressed separately later).

---

## 2. Dynamic Attribute Architecture: Two Distinct Controls

As requested by the user, we distinguish between **two different types of category attributes**:

### Control 1: Category Measurement Columns Control (For Size Table)
* **What it is**: Attributes that change **per size** (Size Chart Dimensions).
* **Examples**:
  * *Topwear (T-Shirts/Shirts)*: `Chest (inch)`, `Length (inch)`, `Shoulder (inch)`, `Sleeve Length (inch)`
  * *Bottomwear (Jeans/Trousers)*: `Waist (inch)`, `Inseam (inch)`, `Hip (inch)`, `Rise (inch)`
  * *Footwear*: `Foot Length (cm)`, `Insole (cm)`
* **Where it is managed**:
  * In Category L3 Edit (`CategoryFormModal.tsx`), we provide a dedicated control: **"Size Table Measurement Columns"**.
  * Admin checks which measurement fields apply to this category.
  * When adding a product in this category, these fields automatically appear as columns beside `Stock` in the Size Table!

### Control 2: Category Product Specifications Control (For Tags & Filters)
* **What it is**: Attributes that apply to the **entire product** regardless of size.
* **Examples**: `Fabric`, `Fit`, `Pattern`, `Neck Type`, `Sleeve Type`, `Sole Material`, `Occasion`.
* **Where it is managed**:
  * In Category L3 Edit under **"Applicable Attributes"**.
  * In Product Form under **"Tags & Filters"**, where admin selects 1 value (e.g. *Fabric: 100% Cotton*, *Neck: Round Neck*).

---

## 3. Single Product Form UI & Layout

### A. Basic Information & Product Colour
- Product Name, URL Slug (Auto-slug button), Category 3-level path, Brand, Product Type (Single Product).
- **Product Colour**: Single selection from category colour palette with swatches and custom colour input.

### B. Available Sizes Selector
- Size pills loaded from Category's Size variable (e.g. S, M, L, XL, XXL).
- Clicking checks/unchecks sizes and automatically populates the Size Table.

### C. Size-wise Inventory & Pricing Table (With Dynamic Measurement Columns)
- **Columns**: `Size` | `SKU` | `MRP (₹)` | `Selling Price (₹)` | `Cost Price (₹)` | `Stock` | `[Dynamic Category Measurement Columns...]` | `Action`
- **Quick Bulk Fill**: Fill MRP, Selling Price, Cost Price, Stock across all sizes in 1 click.
- **Summary**: Total Stock, Total Cost Value, Selling Price range.

### D. Product Media (Single Colour Gallery)
- Standard image gallery (Front, Back, Side, Angles) for this single colour.

### E. Tags & Filters (Category Dynamic Master Attributes)
- Dynamic chips/dropdowns for category-linked attributes (`Fabric`, `Fit`, `Pattern`, `Neck Type`, `Sleeve Type`, `Occasion`).

---

## 4. Technical Architecture & Database Persistence

1. `products` table:
   - `is_variable`: `False` (Single Product).
   - `selling_price`: Minimum selling price across sizes.
   - `mrp`: Base MRP.
   - `cost_price`: Base Cost Price.
   - `stock`: Auto-summed total stock.
   - `sku`: Base SKU.
2. `product_variants` & `variant_sizes` tables:
   - Each size row from the table is synced to `product_variants` with its specific `price`, `mrp`, `stock`, `cost_price`, and SKU.
   - Allows buyers to purchase different sizes at different prices seamlessly through existing checkout flow.
3. Measurement Columns (`size_measurements`):
   - Stored in product specifications/inventory metadata JSON per size (e.g. `{"S": {"Chest (inch)": "38", "Length (inch)": "27"}}`).
   - Powers the storefront Size Chart.
4. `product_filters` table:
   - Stores product-level attributes (`fabric`, `fit`, `pattern`, `neck`, `sleeve`, `occasion`).

---

## 5. Step-by-Step Implementation Roadmap

* **Phase 1**: Types & State Definitions (SingleProductSizeRow with measurements, costPrice, etc.).
* **Phase 2**: Category Measurements Control in `CategoryFormModal.tsx` & Backend schema/API.
* **Phase 3**: Single Product Colour & Sizes Selectors (`SingleProductColourPicker.tsx`, `SingleProductSizeSelector.tsx`).
* **Phase 4**: Size-wise Table Component (`SingleProductSizePricingTable.tsx`) with dynamic measurement columns and Quick Bulk Fill.
* **Phase 5**: Dynamic Tags & Filters (`CategoryAttributesChips.tsx`) replacing hardcoded chips.
* **Phase 6**: `ProductFormModal` Integration (active only for Single Product) & Django Backend sync.
* **Phase 7**: TypeScript check (`npx tsc --noEmit`) & End-to-end testing.
