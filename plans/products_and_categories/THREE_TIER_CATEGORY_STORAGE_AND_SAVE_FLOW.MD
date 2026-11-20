# 3rd Level Category Storage & Save Architecture Guide

> **Target Database:** SQLite (`E:\django-backend\db.sqlite3`)  
> **Backend Framework:** Django REST Framework (`E:\django-backend`)  
> **Frontend Panel:** Next.js Admin Panel (`E:\admin\admin`)  
> **Document Type:** Technical Architecture & Database Flow  

---

## 1. Core Concept: Adjacency List Pattern

SQLite me 3rd level category save karne ke liye koi alag se "Level 3 Table" ya "Level Column" nahi banaya jata.  
Balki e-commerce industry ka sabse powerful aur reliable pattern **"Self-Referencing Adjacency List"** use hota hai.

Is pattern me:
* Table ek hi hoti hai: **`categories`**
* Har category ke paas ek **`parent_id`** column hota hai jo usi table ke doosre row ki **`id`** ko point karta hai.
* **Level 1 (Department):** Iska koi parent nahi hota $\rightarrow$ `parent_id = NULL`
* **Level 2 (Group / Sub-category):** Iska parent Level 1 hota hai $\rightarrow$ `parent_id = Level 1 ID`
* **Level 3 (Leaf / Sub-subcategory):** Iska parent Level 2 hota hai $\rightarrow$ `parent_id = Level 2 ID`

---

## 2. End-to-End Save Lifecycle: Level 3 Category Kaise Save Hoti Hai?

Jab Admin panel me aap 3rd level category banate hain (e.g. `Men > Topwear > T-Shirts`), toh data frontend se database tak 4 steps me save hota hai:

```
+-----------------------------------------------------------------------------------+
| STEP 1: Admin Panel UI (CategoryFormModal.tsx)                                     |
| Name: "T-Shirts" | Parent: "Topwear" (Level 2 Category, ID: 5)                     |
+-----------------------------------------------------------------------------------+
                                         │
                                         ▼ (HTTP POST /api/admin/categories)
+-----------------------------------------------------------------------------------+
| STEP 2: JSON Payload Sent to Backend API                                          |
| { "name": "T-Shirts", "slug": "t-shirts", "parentId": 5, "sortOrder": 1, ... }     |
+-----------------------------------------------------------------------------------+
                                         │
                                         ▼
+-----------------------------------------------------------------------------------+
| STEP 3: Django Controller (routes/admin/categories/views.py)                      |
| Category.objects.create(name="T-Shirts", parent_id=5, ...)                        |
+-----------------------------------------------------------------------------------+
                                         │
                                         ▼ (SQL INSERT Query)
+-----------------------------------------------------------------------------------+
| STEP 4: SQLite Database (db.sqlite3 -> 'categories' table)                        |
| INSERT INTO categories (id, name, slug, parent_id, sort_order, is_active, ...)    |
| VALUES (28, 'T-Shirts', 't-shirts', 5, 1, 1, ...);                                |
+-----------------------------------------------------------------------------------+
```

---

## 3. Step-by-Step Technical Breakdown

### Step 1: Admin Panel Form ([CategoryFormModal.tsx](file:///e:/admin/admin/src/components/categories/CategoryFormModal.tsx))
Category banate waqt modal me Admin yeh fields bharta hai:
1. **Name:** `"T-Shirts"`
2. **Slug:** Auto-generated `"t-shirts"`
3. **Parent Category Dropdown:** Admin dropdown se `"Topwear"` select karta hai (jiska database ID `5` hai).
4. **Is Active / Show on Home:** Status flags.

Frontend yeh JSON payload backend ko bhejta hai:
```json
POST /api/admin/categories
{
  "name": "T-Shirts",
  "slug": "t-shirts",
  "parentId": 5,
  "description": "Men round neck and polo t-shirts",
  "imageUrl": "/uploads/categories/tshirts.jpg",
  "sortOrder": 1,
  "showOnHome": false,
  "isActive": true
}
```

---

### Step 2: Django Backend API ([routes/admin/categories/views.py](file:///e:/django-backend/routes/admin/categories/views.py))
Backend ka API controller request body ko read karta hai:
```python
def post(self, request):
    body = request.data or {}
    name = body.get("name", "").strip()
    slug_val = body.get("slug") or slugify(name)
    
    # SQLite categories table me record create hota hai
    c = Category.objects.create(
        name=name,
        slug=slug_val,
        description=body.get("description"),
        image_url=body.get("imageUrl"),
        parent_id=body.get("parentId"),  # Yahan 5 save hota hai!
        sort_order=int(body.get("sortOrder") or 0),
        show_on_home=bool(body.get("showOnHome", False)),
        is_active=bool(body.get("isActive", True))
    )
    
    # Redis Cache Invalidation (taaki storefront & admin ko naya data turant mile)
    invalidate_categories_cache()
    invalidate_catalog_cache()
    
    return Response({"success": True, "data": {"id": c.id, "name": c.name}}, status=201)
```

---

### Step 3: SQLite Database Me Row Storage (`db.sqlite3`)
SQLite database me actual record aise save hota hai:

```sql
INSERT INTO categories (
    name, 
    slug, 
    description, 
    image_url, 
    parent_id, 
    sort_order, 
    show_on_home, 
    is_active, 
    created_at
) VALUES (
    'T-Shirts', 
    't-shirts', 
    'Men round neck and polo t-shirts', 
    '/uploads/categories/tshirts.jpg', 
    5,              -- <<== Pointing to Level 2 (Topwear)
    1, 
    0, 
    1, 
    CURRENT_TIMESTAMP
);
```

Database is naye record ko ek unique ID deta hai (e.g. `id = 28`).

---

## 4. Database Rows Me 3-Level Relationship Table

SQLite table me Level 1, Level 2 aur Level 3 rows aapas me kaise link hoti hain:

| `id` | `name` | `slug` | `parent_id` | Role / Level | Explanation |
|:---:|:---|:---|:---:|:---:|:---|
| **1** | **Men** | `men` | **NULL** | **Level 1 (Department)** | Iska koi parent nahi hai (`NULL`), isliye yeh Top-level Root Category hai. |
| **5** | **Topwear** | `topwear` | **1** | **Level 2 (Group)** | Iska `parent_id = 1` hai, matlab yeh **Men** ke andar aati hai. |
| **28** | **T-Shirts** | `t-shirts` | **5** | **Level 3 (Leaf)** | Iska `parent_id = 5` hai, matlab yeh **Topwear** ke andar aati hai. |
| **29** | **Polos** | `polos` | **5** | **Level 3 (Leaf)** | Iska bhi `parent_id = 5` hai, matlab yeh bhi **Topwear** ke andar aati hai. |
| **30** | **Casual Shirts** | `casual-shirts`| **5** | **Level 3 (Leaf)** | Yeh bhi **Topwear** ke andar hai. |

---

## 5. Backend "Level" Aur "Path" Kaise Calculate Karta Hai?

Database table me koi `level` ya `path` column nahi hota.  
Jab Django API categories fetch karti hai, toh wo `parent_id` ko trace karke dynamic calculation karti hai:

```python
# Django me Level & Breadcrumb Path calculate karne ka code:
chain = [c.name]
curr = c
lvl = 1

while curr.parent_id and curr.parent_id in cat_map:
    curr = cat_map[curr.parent_id]  # Parent par jump karta hai
    chain.append(curr.name)
    lvl += 1

# Result for Category #28 (T-Shirts):
# chain = ['T-Shirts', 'Topwear', 'Men']
# lvl = 3
# path = "Men > Topwear > T-Shirts"
```

Is tarah backend frontend ko ready-to-use data bhejta hai:
```json
{
  "id": 28,
  "name": "T-Shirts",
  "slug": "t-shirts",
  "parentId": 5,
  "level": 3,
  "path": "Men > Topwear > T-Shirts",
  "parentName": "Topwear"
}
```

---

## 6. Add Product Flow Me 3rd Level Category Kaise Save Hoti Hai?

Jab aap naya product add karte hain:
1. **Category Selection Wizard:**
   - Column 1: `Men` (ID: 1)
   - Column 2: `Topwear` (ID: 5)
   - Column 3: `T-Shirts` (ID: 28) $\rightarrow$ User ispar click karta hai.
2. **Product Save:**
   - Product table (`products`) me sirf Leaf Category ki ID save hoti hai:
     ```sql
     INSERT INTO products (name, price, stock, category_id, ...)
     VALUES ('Navy Blue Cotton T-Shirt', 499, 50, 28, ...);
     ```
3. **Fayda:**
   - Product ko Level 1 ya Level 2 ki alag se ID store karne ki zaroorat nahi padti!
   - Database me sirf `category_id = 28` store hota hai. Kyunki `28` se `5` (Topwear) aur `5` se `1` (Men) automatic nikal aata hai!

---

## 7. Summary / Key Takeaways

1. **Table Name:** SQLite me sirf ek table hai: `categories`.
2. **Core Link:** 3rd level category ke row me `parent_id` hamesha **Level 2 category ki ID** hoti hai.
3. **No Redundancy:** Database me `level` ya `path` ka static column nahi hota, yeh runtime par `parent_id` se dynamically compute hota hai.
4. **Product Integration:** Product table me sirf Level 3 ki ID (`category_id`) store hoti hai.
