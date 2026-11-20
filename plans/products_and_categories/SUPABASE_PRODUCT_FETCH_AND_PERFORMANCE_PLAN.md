# Ma Baba Cloth Store — Supabase Production Product Fetching Architecture, JOINs Analysis & Latency Optimization Plan

**Tariqh (Date):** 01 November 2026  
**Target Projects:**
- Django Backend: `E:\django-backend`
- Customer Storefront: `E:\frontend`
- Admin Panel: `E:\admin\admin`
- Database: Supabase PostgreSQL (`aws-1-ap-southeast-1.pooler.supabase.com:6543`)
- Cache: Upstash Redis (`picked-teal-163274.upstash.io`)

---

## 1. Supabase se Product Fetch hone ka Pura System (Full Architecture)

Jab ek customer browser par category page (`/category/men`) ya home page open karta hai, toh backend tak request kaise travel karti hai:

```mermaid
sequenceDiagram
    autonumber
    actor User as Customer Browser
    participant FE as Next.js Storefront (Vercel)
    participant BE as Django API (Vercel Serverless)
    participant Redis as Upstash Redis (REST API)
    participant Supabase as Supabase PostgreSQL (Singapore)

    User->>FE: Open /category/men
    FE->>BE: GET /api/products?categoryId=1&page=1&limit=12
    BE->>Redis: HTTP POST (GET catalog:version)
    BE->>Redis: HTTP POST (GET listing:v1:<query_hash>)
    alt Cache HIT
        BE->>Redis: HTTP POST (HINCRBY hits)
        BE->>Redis: HTTP POST (LPUSH activity_log)
        BE->>Redis: HTTP POST (LTRIM activity_log)
        BE-->>FE: Return Cached JSON
    else Cache MISS
        BE->>Supabase: 1. SELECT COUNT(*) FROM products
        BE->>Supabase: 2. SELECT * FROM products (LIMIT 12)
        BE->>Supabase: 3. SELECT * FROM product_variants
        BE->>Supabase: 4. SELECT * FROM variant_sizes
        BE->>Supabase: 5. SELECT * FROM variant_images
        BE->>Supabase: 6. SELECT with JOIN (Pivot -> Values -> Variables)
        BE->>Supabase: 7. SELECT * FROM product_descriptions
        BE->>Supabase: 8. SELECT * FROM product_inventory
        BE->>Supabase: 9. SELECT * FROM product_policies
        BE->>Supabase: 10. SELECT * FROM product_shipping
        BE->>Supabase: 11. SELECT * FROM product_tax
        BE->>Supabase: 12. SELECT * FROM product_seo
        BE->>Supabase: 13. SELECT * FROM product_filters
        BE->>Redis: HTTP POST (SETEX listing:v1... TTL=60s)
        BE->>Redis: HTTP POST (LPUSH activity_log)
        BE->>Redis: HTTP POST (LTRIM activity_log)
        BE-->>FE: Return Formatted JSON
    end
    FE-->>User: Render Category Page HTML
```

---

## 2. Supabase se Fetch ke dauran Kaun-Kaun se JOINs aur Tables lage hue hain?

Jab `routes/products/views.py` me `ProductListView` execute hota hai, backend **13 alag-alag tables** se data fetch karta hai:

### A. Core Table Queries:
1. **`products` Table**:
   - `SELECT COUNT(*) FROM products WHERE category_id = 1 AND (status = 'active' OR status IS NULL);` (Pagination count ke liye)
   - `SELECT * FROM products WHERE category_id = 1 AND (status = 'active' OR status IS NULL) ORDER BY id LIMIT 12 OFFSET 0;` (12 products ka batch lene ke liye)

### B. Variant & Multi-Table SQL JOINs:
2. **`product_variants` Table**:
   - `SELECT * FROM product_variants WHERE product_id IN (163, 164, 165, 167, 168, 176) ORDER BY sort_order;`
3. **`variant_sizes` Table**:
   - `SELECT * FROM variant_sizes WHERE variant_id IN (...);`
4. **`variant_images` Table**:
   - `SELECT * FROM variant_images WHERE variant_id IN (...) ORDER BY sort_order;`
5. **Multi-Table SQL JOIN (3 Tables Connected)**:
   - File: `utils/product_helpers.py` (Line 128)
   - Code: `VariantValuePivot.objects.filter(variant_id__in=v_ids).select_related("variable_value__variable")`
   - **Actual SQL Query:**
     ```sql
     SELECT 
         variant_value_pivot.id,
         variant_value_pivot.variant_id,
         variable_values.id,
         variable_values.label,
         variables.id,
         variables.name
     FROM variant_value_pivot
     INNER JOIN variable_values ON (variant_value_pivot.variable_value_id = variable_values.id)
     INNER JOIN variables ON (variable_values.variable_id = variables.id)
     WHERE variant_value_pivot.variant_id IN (...);
     ```
   - **Purpose:** Har variant ka Attribute (jaise Color: Red, Size: XL, Fabric: Cotton) nikalna.

### C. Extra Metadata Tables (7 Additional Queries):
Listing page par sirf card dikhana hota hai, lekin backend har product ke liye 7 tables se data le raha hai:
6. **`product_descriptions`**: Short & full description, highlights, wash care, package contents.
7. **`product_inventory`**: SKU, manage stock, low stock alert.
8. **`product_policies`**: Return policy, warranty period, service badges.
9. **`product_shipping`**: Package weight, dimensions (length, width, height), shipping class.
10. **`product_tax`**: HSN code, GST rate, tax inclusion.
11. **`product_seo`**: Meta title, meta description, canonical URL, keywords.
12. **`product_filters`**: Tags, fabric, pattern, sleeve, neck, fit, occasion, season, color family.

---

## 3. Cache lage hone ke baad bhi Der (Slow Loading) kyo lag rahi hai? (Root Causes)

Aapne Upstash Redis cache aur Next.js ISR dono lagaya hua hai, fir bhi load hone me time lagne ke **6 mukhya reasons (bottlenecks)** hain:

### Bottleneck 1: Ek request par 13 Sequential Database Queries (N+1 Problem)
- Django backend in 13 queries ko **ek ke baad ek (sequentially)** run karta hai (parallel nahi).
- Supabase Singapore (`ap-southeast-1`) me hosted hai. Agar ek query ka network round-trip time (RTT) 120ms hai:
  $$\text{Database Time} = 13 \text{ queries} \times 120\text{ms} = 1,560\text{ms} \approx 1.6 \text{ seconds!}$$
- Sirf database se data laane me hi 1.5 se 2 seconds lag jate hain.

### Bottleneck 2: Overfetching — Listing me Unnecessary Metadata
- Customer jab Category grid ya Homepage dekh raha hota hai, toh card par sirf **Image, Name, Price, MRP, Rating, aur Stock** dikhta hai.
- Card ko `wash_care`, `package_contents`, `shipping_dimensions`, `hsn_code`, `gst_rate`, aur `seo_keywords` ki bilkul zaroorat nahi hoti (ye sab sirf **Product Details Page** par chahiye).
- Listing me ye 7 tables fetch karne se database par 7 faltu queries execute hoti hain aur JSON payload bada ho jata hai.

### Bottleneck 3: Upstash Redis REST API ka Overhead (5 HTTP Calls per Cache Hit!)
- `config/redis_client.py` me Upstash Redis **REST HTTP client** ke zariye use ho raha hai (`https://picked-teal-163274.upstash.io`).
- Jab cache **HIT** hota hai, tab bhi backend ye sequential HTTP calls karta hai:
  1. `redis_client.get(KEYS.catalogVersion)` (HTTP call 1 -> ~100ms)
  2. `redis_client.get(cache_key)` (HTTP call 2 -> ~100ms)
  3. `redis_client.hincrby(KEYS.metrics, "hits", 1)` (HTTP call 3 -> ~100ms)
  4. `redis_client.lpush(KEYS.activityList, ...)` (HTTP call 4 -> ~100ms)
  5. `redis_client.ltrim(KEYS.activityList, 0, 499)` (HTTP call 5 -> ~100ms)
- **Result:** Cache HIT hone ke baad bhi sirf Redis se baat karne me **400ms se 500ms** lag jate hain!

### Bottleneck 4: Django me `CONN_MAX_AGE = 0` (No Connection Pooling)
- `config/settings.py` me `CONN_MAX_AGE` configure nahi hai.
- Har incoming HTTP request par Django Supabase PostgreSQL se **naya TCP connection aur SSL handshake** banata hai aur request khatam hote hi close kar deta hai.
- Naya SSL handshake banane me hi 200ms extra waste hote hain.

### Bottleneck 5: Cross-Region Latency & Vercel Cold Starts
- Agar Vercel deployment US East (`iad1`) me chal raha hai aur Supabase Singapore (`ap-southeast-1`) me hai, toh half-the-globe data travel hone me latency double ho jati hai.
- Vercel Serverless Function jab cold-start hota hai (kisi user ne thodi der baad visit kiya), toh Python container initialize hone me 2–3 seconds lagte hain.

### Bottleneck 6: 6 Product vs 8 Product ka Sach
- Database me Men category ke andar **total 16 products** hain.
- Unme se **sirf 6 products ka `status = 'active'`** hai (`suit`, `suit 2`, `suit 3`, `suit 4`, `suit 5`, `suit 11`).
- Baaki products (`suit 6`, `suit 7`, `suit 8`, etc.) database me **`status = 'draft'`** hain!
- Backend storefront API sirf `active` products ko allow karta hai (`qs.filter(status="active")`). Isliye frontend par 6 products hi dikh rahe the.

---

## 4. Agar 1,000 ya 10,000 Products ho toh Kaise Manage hoga?

Agar catalog me 1,000 se 50,000 products aa jayein, toh system smoothly chalne ke liye ye 4 architectural rules follow hone chahiye:

1. **Strict Server-Side Pagination (Offset / Keyset):**
   - Kabhi bhi `Product.objects.all()` bina `LIMIT` aur `OFFSET` ke nahi chalana.
   - Har request sirf 12 items ka slice mangegi (`LIMIT 12 OFFSET (page-1)*12`). Database ko 1,000 products me se sirf 12 rows padhni padengi.
2. **Infinite Scroll with IntersectionObserver:**
   - Frontend par poore 1,000 products ek saath download nahi honge. Pehle 12 load honge. Jab customer scroll karke neeche pahuchega, tab agle 12 load honge.
3. **Composite Database Indexing:**
   - Supabase me index hona zaroori hai: `(category_id, status, id DESC)`. Isse 10 lakh rows me bhi 12 rows dhoondhna sirf 2 milliseconds me ho jata hai.
4. **Cache Partitioning by Page:**
   - Har page ka alag cache key banta hai (jaise `listing:v1:cat=1&page=1`, `listing:v1:cat=1&page=2`). Page 1 hamesha hot memory me rehta hai.

---

## 5. Hamara Step-by-Step Optimization Plan (Fastest Loading ke liye)

### Step 1: Listing Query ko "Lean" banana (13 Queries ko 2 Queries me badalna)
- **Problem:** Listing me 7 metadata tables (`shipping`, `tax`, `seo`, etc.) fetch ho rahe hain.
- **Solution:** `routes/products/views.py` me listing ke liye sirf card fields fetch karo:
  - Query 1: `Product` slice (id, name, price, mrp, category_id, is_new, is_variable, rating_cache).
  - Query 2: In 12 products ke `variants` aur unki pehli `image`.
  - **7 faltu queries Listing se gayab!** Response time 1.6s se seedha **~250ms** ho jayega.
  - Detail page (`/api/products/<id>`) par poori metadata fetch hoti rahegi.

### Step 2: Upstash Activity Logging ko Non-Blocking banana
- **Problem:** Cache hit par 3 unnecessary HTTP calls (`hincrby`, `lpush`, `ltrim`) critical user path ko block karte hain.
- **Solution:** Cache hit hone par data turant return karo. Activity logging ko background me ya batch mode me run karo, taaki customer ko Redis logging ke liye wait na karna pade.
- Cache hit response time 500ms se ghatkar **< 50ms** ho jayega.

### Step 3: Django Database Connection Pooling Enable karna
- `config/settings.py` me Supabase connection settings update karo:
  ```python
  DATABASES["default"]["CONN_MAX_AGE"] = 600  # 10 minutes connection reuse
  DATABASES["default"]["OPTIONS"]["sslmode"] = "require"
  DATABASES["default"]["OPTIONS"]["connect_timeout"] = 5
  ```
- Har request par naya connection aur SSL handshake nahi banega, connection reuse hoga.

### Step 4: Supabase PostgreSQL me Performance Indexes add karna
- Supabase SQL Editor me ye indexes run karna recommended hai:
  ```sql
  -- Fast category + status filtering
  CREATE INDEX IF NOT EXISTS idx_products_category_status_id 
  ON products(category_id, status, id DESC);

  -- Fast variant lookup by product
  CREATE INDEX IF NOT EXISTS idx_product_variants_product_sort 
  ON product_variants(product_id, sort_order);

  -- Fast image lookup by variant
  CREATE INDEX IF NOT EXISTS idx_variant_images_variant_sort 
  ON variant_images(variant_id, sort_order);
  ```

### Step 5: Vercel Region Alignment
- Frontend aur Django Backend dono ko Supabase ke paas deploy karo:
  - Supabase Region: **Singapore (`ap-southeast-1`)**
  - Vercel Function Region: **Singapore (`sin1`)** ya **Mumbai (`bom1`)**
  - Isse cross-region ping latency 250ms se ghatkar **15ms–30ms** reh jayegi.

---

## 6. Summary Comparison (Pehle vs Baad me)

| Metric | Current (Abhi) | After Optimization (Plan ke baad) |
| :--- | :--- | :--- |
| **Listing SQL Queries** | 13 sequential queries | **2 fast queries** |
| **Fetched Metadata** | 7 unnecessary tables (SEO, Tax, Shipping, etc.) | **Sirf Card UI zaroori fields** |
| **Cache Hit Latency** | ~400ms – 600ms (5 HTTP calls to Upstash) | **~30ms – 50ms** |
| **Cache Miss Latency** | ~2.5s – 3.5s | **~300ms – 400ms** |
| **DB Connection Overhead**| Har request par naya SSL handshake | **Connection pooling (CONN_MAX_AGE = 600)** |
| **1000 Products Scalability**| Fail ho sakta tha bina limits ke | **Progressive Infinite Scroll (12 per batch)** |
| **Draft Products Issue**| Draft products frontend par silently hide the | **Admin me clear status toggle + count** |

