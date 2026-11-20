# ORM Models Architecture & 100% Database Coverage Report

**Date:** November 4, 2026  
**Scope:** Django Backend ORM (`E:\django-backend`) & Express Drizzle ORM (`E:\backend`)  
**Status:** ✅ **100% Match Verified (All 25 Tables Defined in Both ORMs)**

---

## 1. Quick Answer (Seedha Jawab)

### Q1: ORM Model ki saari files kahan hain?
Aapke project me **2 alag-alag ORM systems** hain (Active Django backend aur Cloud sync ke liye Drizzle ORM). Unki files yahan hain:

1. **Active Django ORM File:**
   - [`E:\django-backend\db\models.py`](file:///E:/django-backend/db/models.py) (447 lines)  
     *(Yeh aapke running Django server `localhost:8000` ka primary ORM model file hai jisme saari Python classes define hain)*
2. **Drizzle ORM (Supabase PostgreSQL):**
   - [`E:\backend\db\schema.js`](file:///E:/backend/db/schema.js) (357 lines)  
     *(Drizzle Kit migrations aur Supabase Cloud connection ke liye use hota hai)*
3. **Drizzle ORM (Local SQLite):**
   - [`E:\backend\db\schema.sqlite.js`](file:///E:/backend/db/schema.sqlite.js) (331 lines)  
     *(Express backend me local SQLite connect karne ke liye tha)*
4. **Local DB Initialization SQL:**
   - [`E:\django-backend\setup_sqlite.py`](file:///E:/django-backend/setup_sqlite.py) (326 lines)  
     *(Raw SQL schema create karne ki file)*

---

### Q2: Kya ORM Model ke andar saari tables ka code hai?
**HAAN, BILKUL!** Database ki **100% saari 25 tables** ka code dono ORMs ke andar perfectly defined hai:

```
Total SQLite Tables    : 25
Total Supabase Tables  : 25
Total Django Models    : 25  (0 Missing)
Total Drizzle Tables   : 25  (0 Missing)
Parity Difference      : 0 (100% Exact Match)
```

---

## 2. Complete 25 Tables ORM Coverage Matrix

Neeche har ek database table ka uske corresponding **Django ORM Model Class** aur **Drizzle ORM Variable** ke sath mapping di gayi hai:

| # | Database Table (`db_table`) | Django ORM Model (`db/models.py`) | Drizzle ORM Object (`db/schema.js`) | Module / Purpose |
| :-: | :--- | :--- | :--- | :--- |
| **1** | `categories` | `Category` (Line 4) | `categories` (Line 4) | Product Category taxonomy & hierarchy |
| **2** | `brands` | `Brand` (Line 27) | `brands` (Line 17) | Brand names, slugs & logos |
| **3** | `products` | `Product` (Line 43) | `products` (Line 26) | Base products (price, mrp, status, slug) |
| **4** | `product_variants` | `ProductVariant` (Line 67) | `productVariants` (Line 45) | SKU variations, stock & variant pricing |
| **5** | `variant_sizes` | `VariantSize` (Line 84) | `variantSizes` (Line 56) | Size options (`38`, `40`, `M`, `L`, `XL`) |
| **6** | `variant_images` | `VariantImage` (Line 276) | `variantImages` (Line 196) | Cloudinary image gallery per variant |
| **7** | `variant_value_pivot` | `VariantValuePivot` (Line 290) | `variantValuePivot` (Line 207) | Variant-to-Attribute Value many-to-many |
| **8** | `variables` | `Variable` (Line 254) | `variables` (Line 141) | Global attributes (`Color`, `Size`, `Fit`) |
| **9** | `variable_values` | `VariableValue` (Line 263) | `variableValues` (Line 146) | Specific attribute values |
| **10**| `product_descriptions` | `ProductDescription` (Line 304) | `productDescriptions` (Line 220) | Highlights, specifications, wash-care |
| **11**| `product_inventory` | `ProductInventory` (Line 322) | `productInventory` (Line 235) | SKU tracking, low-stock threshold |
| **12**| `product_policies` | `ProductPolicy` (Line 340) | `productPolicies` (Line 249) | Return rules, warranty, service badges |
| **13**| `product_shipping` | `ProductShipping` (Line 355) | `productShipping` (Line 260) | Dimensions (L/W/H), weight, shipping class |
| **14**| `product_tax` | `ProductTax` (Line 374) | `productTax` (Line 275) | GST rate, HSN commodity codes |
| **15**| `product_seo` | `ProductSeo` (Line 390) | `productSeo` (Line 287) | Meta title, description, keywords array |
| **16**| `product_filters` | `ProductFilter` (Line 406) | `productFilters` (Line 299) | Fabric, pattern, sleeve, fit filters |
| **17**| `profiles` | `Profile` (Line 98) | `profiles` (Line 72) | Customer & Admin user auth accounts |
| **18**| `admin_users` | `AdminUser` (Line 126) | `adminUsers` (Line 85) | Super Admin role permissions |
| **19**| `user_details` | `UserDetail` (Line 144) | `userDetails` (Line 96) | Avatar, gender, DOB personal profile |
| **20**| `addresses` | `Address` (Line 187) | `addresses` (Line 155) | Shipping and billing address book |
| **21**| `cart` | `Cart` (Line 160) | `cart` (Line 108) | Active shopping cart items per user |
| **22**| `wishlist` | `Wishlist` (Line 174) | `wishlist` (Line 116) | Saved wishlist product items |
| **23**| `orders` | `Order` (Line 213) | `orders` (Line 124) | Order header, total, Razorpay payment ID |
| **24**| `order_items` | `OrderItem` (Line 238) | `orderItems` (Line 178) | Purchased order line items & quantity |
| **25**| `refresh_tokens` | `RefreshToken` (Line 427) | `refreshTokens` (Line 333) | JWT rotation & secure token storage |

---

## 3. Architecture Details: Django ORM (`models.py`)

Aapke active Django backend me ORM models ko is tarah design kiya gaya hai:

```mermaid
flowchart TD
    subgraph DjangoORM ["Django ORM (db/models.py)"]
        direction TB
        M1["managed = False"] -->|Direct DB Binding| M2["db_table = 'categories' / 'products'"]
        M3["UniversalListField"] -->|Dual DB Support| M4["SQLite (JSON string) & Postgres (ARRAY text)"]
    end
    
    subgraph Storage ["Dual Database Switch (settings.py)"]
        direction LR
        S1["DB_MODE='local' --> SQLite db.sqlite3"]
        S2["DB_MODE='production' --> Supabase Postgres"]
    end
    
    DjangoORM --> Storage
```

### Key Technical Patterns in `models.py`:
1. **`managed = False`:**  
   Sabhi 25 models me `class Meta: managed = False` set hai. Iska faayda yeh hai ki Django tables ko khud alter nahi karta, jisse Supabase aur SQLite dono ke sath zero schema conflict hota hai.
2. **`UniversalListField` (Dual Array Compatibility):**  
   PostgreSQL me array column `text[]` hota hai aur SQLite me JSON string `["item1", "item2"]`.  
   Django backend ne custom [`utils/fields.py`](file:///E:/django-backend/utils/fields.py) ke zariye `UniversalListField` banaya hai jo dono database modes me bina error ke chalta hai.
3. **Foreign Key Relations:**  
   Saare relationships properly configured hain:
   - `Product.category` -> `ForeignKey(Category)`
   - `ProductVariant.product` -> `ForeignKey(Product, on_delete=CASCADE)`
   - `VariantImage.variant` -> `ForeignKey(ProductVariant, on_delete=CASCADE)`
   - `ProductPolicy.product` -> `OneToOneField(Product, on_delete=CASCADE)`

---

## 4. Drizzle ORM (`backend/db/schema.js`)

Legacy Express backend aur Drizzle migrations ke liye `schema.js` me saare 25 tables define hain:
- Dialect: `PostgreSQL`
- Schema syntax: `pgTable("table_name", { ... })`
- Tables exported: Saari 25 tables (`categories`, `products`, `orders`, etc.) `module.exports` me export ki gayi hain.

---

## 5. Verification Summary

- **Missing Tables:** **0** (Koi table missing nahi hai)
- **Active Backend Model File:** [`E:\django-backend\db\models.py`](file:///E:/django-backend/db/models.py)
- **Drizzle Cloud Schema File:** [`E:\backend\db\schema.js`](file:///E:/backend/db/schema.js)
- **Database Parity:** SQLite, Supabase, Django ORM, aur Drizzle ORM chaaron me exact 25 tables match karti hain.
