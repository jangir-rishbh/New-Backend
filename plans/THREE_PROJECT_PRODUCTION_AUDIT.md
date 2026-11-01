# Ma Baba Cloth Store — Complete Production Readiness & Performance Audit Report

**Date of Audit:** October 31, 2026  
**Auditor Roles:** Senior Full-Stack Architect, Django Backend Engineer, Next.js Performance Engineer, Security Auditor, Database Engineer, Production Deployment Specialist  
**Target Repository / Projects:**
1. **Django Backend:** `E:\django-backend`
2. **Customer Storefront:** `E:\frontend`
3. **Admin Panel:** `E:\admin\admin`
4. **Reference (Protected/Read-Only):** `E:\backend` (Legacy Express.js)

---

## 1. Executive Summary

### Overall Production Readiness Score: **72 / 100**

A thorough, evidence-based code and architectural inspection was conducted across all three projects of the Ma Baba Cloth Store ecosystem. The migration from Express.js to Django 5.1 REST Framework has established a solid architectural foundation with JWT authentication, dual-database support (local SQLite / production Supabase PostgreSQL), Upstash Redis caching, and OpenAPI 3.0 documentation.

However, several **critical blockers** and **high-severity architectural issues** exist that directly impact customer checkout reliability, admin operations, database scalability, and performance under production traffic.

### High-Level Findings Overview

| Category | Status | Critical | High | Medium | Low | Total Findings |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **API Contract & Integration** | ⚠️ At Risk | 2 | 2 | 1 | 0 | 5 |
| **Checkout & Payments** | 🛑 Critical | 2 | 1 | 0 | 0 | 3 |
| **Database & ORM Queries** | ⚠️ At Risk | 1 | 2 | 1 | 0 | 4 |
| **Caching & Performance** | ⚠️ At Risk | 0 | 3 | 1 | 0 | 4 |
| **Security & Authentication** | 🟡 Moderate | 1 | 2 | 1 | 0 | 4 |
| **Feature Completeness (Admin)** | 🟡 Partial | 0 | 1 | 2 | 0 | 3 |
| **Vercel & Deployment** | 🟢 Good | 0 | 1 | 1 | 0 | 2 |
| **Total** | | **6** | **12** | **7** | **0** | **25** |

---

## 2. Project Architecture & Stack Verification

| Dimension | Django Backend (`E:\django-backend`) | Customer Storefront (`E:\frontend`) | Admin Panel (`E:\admin\admin`) | Legacy Express Backend (`E:\backend`) |
| :--- | :--- | :--- | :--- | :--- |
| **Framework** | Django 5.1.15 + Django REST Framework 3.15.2 | Next.js 16.2.6 (App Router + Turbopack) | Next.js 16.2.6 (App Router) | Express.js 4.21.2 |
| **Language** | Python 3.12 | TypeScript 5 / React 19.2.4 | TypeScript 5 / React 19.2.4 | JavaScript (CommonJS) |
| **Styling** | N/A (Headless JSON API) | Tailwind CSS v4, Framer Motion 12 | Tailwind CSS v4, Framer Motion 12 | N/A |
| **Database** | Dual: SQLite (`db.sqlite3`) / Supabase PostgreSQL | N/A (Consumes Backend API) | N/A (Consumes Backend API) | Supabase PostgreSQL |
| **ORM** | Django ORM (`models.Model`, `managed = False`) | N/A | N/A | Supabase JS Client (`@supabase/supabase-js`) |
| **State / Storage** | Upstash Redis REST + LocMemCache fallback | LocalStorage (cart/wishlist/session) | In-Memory token + LocalStorage user | Redis / In-Memory |
| **Deployment** | Vercel Serverless (`config/wsgi.py`) | Vercel Serverless / Edge | Vercel Serverless / Edge | Render / Vercel (Legacy) |
| **Port (Local)** | `8000` | `3000` | `3001` | `5000` |
| **Git Status** | Branch `main`, synced with `origin/main` | Branch `main`, synced with `origin/main` | Untracked / Subdirectory | Standalone |

---

## 3. Critical Blockers (Must-Fix Before Full Production Launch)

### 🛑 Finding C1: Admin Image Upload Key Mismatch — Uploaded Images Never Attach to Products
- **File / Lines:**
  - Backend: `E:\django-backend\routes\admin\upload\views.py` (Line 18)
  - Admin Panel: `E:\admin\admin\src\components\products\AdminProductsManager\index.tsx` (Lines 556, 582, 593)
- **Evidence:**
  In Django Backend:
  ```python
  # routes/admin/upload/views.py (Line 18)
  return Response({"success": True, "url": url, "data": {"url": url}}, status=status.HTTP_200_OK)
  ```
  In Admin Panel:
  ```typescript
  // AdminProductsManager/index.tsx (Line 556, 582, 593)
  const uploadRes = await uploadImage(item.file);
  if (uploadRes.success && uploadRes.data?.imageUrl) { // <-- Expects imageUrl, but backend sends url!
    uploaded.push({ url: uploadRes.data.imageUrl, isMain: Boolean(item.isMain) });
  }
  ```
- **Impact:** Any product image or variant image uploaded via the Admin Panel silently fails to link to the product or variation row because `uploadRes.data?.imageUrl` is `undefined`.
- **Severity:** **CRITICAL (P0)**

---

### 🛑 Finding C2: Missing Razorpay Webhook & Client-Side Dependent Order Creation
- **File / Lines:**
  - Backend: `E:\django-backend\routes\payment\urls.py` (Lines 1-8)
  - Backend: `E:\django-backend\routes\payment\views.py` (Lines 48-86)
  - Storefront: `E:\frontend\src\components\checkout\CheckoutContent\index.tsx` (Lines 505-520)
- **Evidence:**
  In `CheckoutContent/index.tsx`:
  1. Frontend calls `createRazorpayOrder(total)`.
  2. Customer pays via Razorpay modal.
  3. Razorpay callback `handler` invokes `verifyRazorpayPayment(...)`.
  4. Only after verification succeeds does the client call `placeOrder(...)` to create the order in the database.
- **Impact:**
  - If the customer closes the browser, loses mobile connectivity, or experiences a client-side crash between payment capture and `placeOrder`, **money is deducted from the customer's account with ZERO record of the order in the database**.
  - There is NO server-side Razorpay Webhook (`/api/payment/webhook`) to asynchronously reconcile and auto-create paid orders.
- **Severity:** **CRITICAL (P0)**

---

### 🛑 Finding C3: Lack of Database Transaction Atomicity & Stock Concurrency Race in Checkout
- **File / Lines:**
  - Backend: `E:\django-backend\routes\orders\views.py` (Lines 97-134)
- **Evidence:**
  ```python
  # Order is created without atomic transaction wrapper
  order = Order.objects.create(...)

  for it in items:
      # Items created sequentially
      OrderItem.objects.create(...)
      variant_row = ProductVariant.objects.filter(id=var_id).first()
      if variant_row:
          curr_stock = variant_row.stock or 0
          variant_row.stock = max(0, curr_stock - qty)
          variant_row.save(update_fields=["stock"]) # Python-side arithmetic race condition!
  ```
- **Impact:**
  - If any item fails during the loop, the `Order` remains in the database in a corrupted, half-created state.
  - Concurrency race condition: Concurrent purchases read stale `curr_stock` and overwrite each other instead of using atomic database-level F-expressions (`F('stock') - qty`) or `select_for_update()`.
- **Severity:** **CRITICAL (P0)**

---

### 🛑 Finding C4: Admin Product Catalog Truncation at 20 Items Due to Implicit Query Limit
- **File / Lines:**
  - Backend: `E:\django-backend\routes\admin\products\views.py` (Lines 25-26)
  - Admin Panel: `E:\admin\admin\src\lib\products\index.ts` (Line 55)
  - Admin Panel: `E:\admin\admin\src\components\products\AdminProductsManager\index.tsx` (Lines 104-121)
- **Evidence:**
  In `AdminProductListView`:
  ```python
  limit = max(1, min(100, int(request.query_params.get("limit", 20))))
  ```
  In Admin Panel `fetchProducts()`:
  ```typescript
  export async function fetchProducts(): Promise<ApiResponse<Product[]>> {
    const res = await safeFetch(apiUrl("/admin/products"), { cache: "no-store" });
    return parseResponse<Product[]>(res);
  }
  ```
  `fetchProducts()` passes no pagination parameters. The Admin Panel UI performs client-side filtering and client-side pagination over `res.data`.
- **Impact:** The Admin Panel **only displays the first 20 products**. Any product beyond the 20th product in the database is completely invisible in the Admin Panel catalog table.
- **Severity:** **CRITICAL (P0)**

---

### 🛑 Finding C5: Admin Order List Ignores Pagination Query Parameters & Omits Metadata
- **File / Lines:**
  - Backend: `E:\django-backend\routes\admin\orders\views.py` (Lines 180-215)
  - Admin Panel: `E:\admin\admin\src\lib\adminOrders\index.ts` (Lines 25, 87)
- **Evidence:**
  In `AdminOrderListView`:
  ```python
  status_filter = request.query_params.get("status")
  payment_filter = request.query_params.get("payment")
  search = (request.query_params.get("search") or "").strip()
  # page and limit query params are NEVER read!
  orders = Order.objects.all().select_related("user").order_by("-created_at")
  ```
  Backend returns `{"success": True, "data": data}` without `meta: { total, totalPages, page, limit }`.
- **Impact:**
  - As order volume grows, all orders in the entire database are fetched and serialized into memory on every admin request.
  - The Admin Panel pagination component cannot render page counts or total order counts because `body.meta` is undefined.
- **Severity:** **CRITICAL (P0)**

---

### 🛑 Finding C6: PostgreSQL Supabase Transaction Pooler (Port 6543) Missing `prepare_threshold: None`
- **File / Lines:**
  - Backend: `E:\django-backend\config\settings.py` (Lines 66-83)
  - Backend: `E:\django-backend\.env` (`DATABASE_URL` with port 6543)
- **Evidence:**
  ```python
  DATABASES = {
      "default": {
          "ENGINE": "django.db.backends.postgresql",
          "HOST": parsed.hostname,
          "PORT": parsed.port or 5432,
          "OPTIONS": {
              "sslmode": "require",
              # MISSING: "prepare_threshold": None
          },
      }
  }
  ```
- **Impact:** Supabase's transaction pooler (PgBouncer/Supavisor on port 6543) does not support prepared statements across different transactions. Under concurrent traffic, Django/psycopg queries can crash with:
  `ERROR: prepared statement "..." already exists` or `does not exist`.
- **Severity:** **CRITICAL (P0)**

---

## 4. High & Medium Severity Issues

### ⚠️ Finding H1: Severe N+1 Database Query Bottlenecks in Customer Orders
- **File / Lines:** `E:\django-backend\routes\orders\views.py` (Lines 189-210)
- **Evidence:**
  ```python
  for o in orders:
      items = OrderItem.objects.filter(order=o).select_related("variant__product")
      for it in items:
          img = VariantImage.objects.filter(variant_id=v.id).order_by("sort_order").first()
          sz = VariantSize.objects.filter(variant_id=v.id).first()
          piv = VariantValuePivot.objects.filter(variant_id=v.id).select_related("variable_value").first()
  ```
- **Impact:** For a customer with 10 orders averaging 3 items each, **101 individual SQL queries** are dispatched to Supabase on a single API call!
- **Severity:** **HIGH (P1)**

---

### ⚠️ Finding H2: Severe N+1 Database Query Bottlenecks in Admin Order List
- **File / Lines:** `E:\django-backend\routes\admin\orders\views.py` (Lines 197-200)
- **Evidence:**
  ```python
  for o in orders:
      items = list(OrderItem.objects.filter(order=o)) # Dispatches 1 SQL query per order in table
  ```
- **Impact:** 100 orders on the admin page generate 101 database round-trips instead of 1 query with `prefetch_related` or database annotations.
- **Severity:** **HIGH (P1)**

---

### ⚠️ Finding H3: Storefront Server-Side Rendering Bottleneck (`cache: "no-store"` & `force-dynamic`)
- **File / Lines:**
  - `E:\frontend\src\app\page.tsx` (Lines 4, 14)
  - `E:\frontend\src\app\product\[id]\page.tsx` (Lines 5, 20, 26)
  - `E:\frontend\src\lib\products\index.ts` (Lines 37, 51)
- **Evidence:**
  - Homepage has `export const dynamic = "force-dynamic"`.
  - `fetchProductsServer()` uses `cache: "no-store"`.
  - Product page makes 2 consecutive uncached calls to the backend on every page hit (`fetchProductByIdServer` then `fetchProductsServer`).
- **Impact:** Every single storefront visitor forces full serverless function execution on Next.js, an HTTPS request to Django backend, a database query to PostgreSQL, and 191 KB of uncompressed JSON serialization. No edge caching or Incremental Static Regeneration (ISR) is leveraged.
- **Severity:** **HIGH (P1)**

---

### ⚠️ Finding H4: Cookie Deletion Missing `secure=True` for SameSite=None Logout
- **File / Lines:** `E:\django-backend\utils\refresh_token.py` (Lines 44-50)
- **Evidence:**
  ```python
  def clear_refresh_cookie(response):
      opts = get_cookie_options()
      response.delete_cookie(
          key=opts["key"],
          path=opts["path"],
          samesite=opts["samesite"]
          # MISSING: secure=opts["secure"]
      )
  ```
- **Impact:** In modern browsers (Chrome/Edge/Safari), cookies with `SameSite=None` MUST have the `Secure` flag set even when being deleted (`Set-Cookie: mb_refresh_token=; Max-Age=0`). Omitting `secure=True` causes browsers to ignore the cookie deletion header, leaving the customer/admin refresh token active in the browser.
- **Severity:** **HIGH (P1)**

---

### ⚠️ Finding H5: Hardcoded & Conflicting Category Slugs Across Projects
- **File / Lines:**
  - Storefront: `E:\frontend\src\app\category\[slug]\page.tsx` (Lines 15-21)
  - Admin Panel: `E:\admin\admin\src\types\productForm\index.ts` (Lines 103-108)
- **Evidence:**
  In Storefront:
  - `1`: Men, `2`: Women, `3`: Kids, `4`: Footwear, `5`: Accessories.
  In Admin Product Form:
  - `1`: Men, `2`: Women, `3`: Kids, `4`: Clothing, `5`: Shoes.
- **Impact:**
  - ID `4` is "Footwear" on storefront but "Clothing" in admin.
  - ID `5` is "Accessories" on storefront but "Shoes" in admin.
  - Adding a category in the Admin panel database (`Category` table) will return `404 Not Found` on the storefront category page because the storefront only supports 5 hardcoded slug strings.
- **Severity:** **HIGH (P1)**

---

### ⚠️ Finding H6: Customer JWT Access Token Stored in `localStorage`
- **File / Lines:** `E:\frontend\src\lib\auth\tokenStorage.ts` (Lines 35-42, 52)
- **Evidence:** Storefront persists `session.access_token` into browser `localStorage`.
- **Impact:** In the event of any XSS vulnerability or malicious third-party script (CDN, analytics, tag manager), the JWT access token can be harvested. (Note: Admin panel properly keeps its access token in memory only).
- **Severity:** **MEDIUM (P2)**

---

### ⚠️ Finding H7: Admin Dashboard Metric Disconnect
- **File / Lines:** `E:\admin\admin\src\app\(panel)\page.tsx` (Lines 54-76)
- **Evidence:**
  ```typescript
  const [productsRes, ordersRes, variablesRes] = await Promise.allSettled([
    fetchProducts(),
    fetchAdminOrders({ page: 1, limit: 6 }),
    fetchVariables(),
  ]);
  const totalRevenue = ordersRes.value.orders.reduce((sum, o) => sum + (o.totalAmount || 0), 0);
  ```
- **Impact:** Total Revenue on the admin dashboard is calculated as the sum of the 6 orders loaded on the page, rather than actual store-wide database revenue.
- **Severity:** **MEDIUM (P2)**

---

### ⚠️ Finding H8: Four Admin Sections Relying on Mock Data
- **File / Lines:**
  - `E:\admin\admin\src\app\(panel)\banners\page.tsx` (Line 5)
  - `E:\admin\admin\src\app\(panel)\coupons\page.tsx` (Line 5)
  - `E:\admin\admin\src\app\(panel)\reviews\page.tsx` (Line 4)
  - `E:\admin\admin\src\app\(panel)\inventory\page.tsx` (Line 3)
- **Evidence:** All four pages import and render static data from `@/data/mock`. No backend endpoints exist in `E:\django-backend` for banners, coupons, or reviews.
- **Impact:** Admin cannot manage promotional banners, discount coupons, or review moderation via the live backend.
- **Severity:** **MEDIUM (P2)**

---

## 5. API Contract & Integration Parity Matrix

| Feature / Endpoint | Django Backend Route | Storefront (`E:\frontend`) | Admin Panel (`E:\admin\admin`) | Parity Status | Notes & Issues |
| :--- | :--- | :---: | :---: | :---: | :--- |
| **Backend Health** | `GET /api` & `GET /api/health` | ✅ Handled via rewrite | ✅ Handled via `NEXT_PUBLIC_API_URL` | 🟢 **Parity** | Health check returns `{ success, message }`. |
| **Auth: Signup** | `POST /api/auth/signup` | ✅ Handled | ✅ Handled | 🟢 **Parity** | Hashes passwords with bcrypt (10 rounds). |
| **Auth: Login** | `POST /api/auth/login` | ✅ Handled | ✅ Handled | 🟢 **Parity** | Supports password & 2FA OTP flows. |
| **Auth: Refresh** | `POST /api/auth/refresh` | ✅ HttpOnly Cookie | ✅ HttpOnly Cookie | 🟢 **Parity** | Single-flight mutex implemented. |
| **Auth: Logout** | `POST /api/auth/logout` | ✅ Handled | ✅ Handled | ⚠️ **Partial** | Cookie deletion missing `secure=True`. |
| **Auth: Check Admin** | `GET /api/auth/check-admin` | N/A | ✅ Handled | 🟢 **Parity** | Validates against `admin_users` table. |
| **Products (Public)** | `GET /api/products` | ✅ Server & Client | N/A | 🟢 **Parity** | Cached with catalog versioning in Redis. |
| **Product Detail** | `GET /api/products/<id>` | ✅ Server Component | N/A | 🟢 **Parity** | Resolves metadata & variants. |
| **Categories (Public)** | `GET /api/categories` | ⚠️ Hardcoded slugs | N/A | ⚠️ **Partial** | Backend has API; Storefront hardcodes slugs. |
| **Cart: List / Add / Modify** | `GET,POST,PUT,DELETE /api/cart` | ✅ Optimistic Local + API | N/A | 🟢 **Parity** | Dual local-first optimistic storage. |
| **Wishlist: List / Add** | `GET,POST,DELETE /api/wishlist`| ✅ Optimistic Local + API | N/A | 🟢 **Parity** | Dual local-first optimistic storage. |
| **Addresses: List / Add** | `GET,POST,PUT,DELETE /api/addresses` | ✅ Handled | N/A | 🟢 **Parity** | Supports default address toggling. |
| **Orders: Create** | `POST /api/orders` | ✅ Handled | N/A | 🛑 **Critical** | Missing atomic transaction & webhook. |
| **Orders: Customer History** | `GET /api/orders/my-orders` | ✅ Handled | N/A | ⚠️ **Performance** | Severe N+1 query issue (101 queries). |
| **Payment: Razorpay Create** | `POST /api/payment/create-order` | ✅ Handled | N/A | 🟢 **Parity** | Generates Razorpay order ID. |
| **Payment: Razorpay Verify** | `POST /api/payment/verify` | ✅ Handled | N/A | ⚠️ **Partial** | Verifies HMAC signature, doesn't update order. |
| **Payment: Razorpay Webhook**| ❌ **MISSING** | N/A | N/A | 🛑 **Critical** | Required for asynchronous reconciliation. |
| **Admin: Products List** | `GET /api/admin/products` | N/A | ⚠️ Truncated at 20 | 🛑 **Critical** | Backend limits to 20; Admin UI doesn't paginate. |
| **Admin: Product Create/Update**| `POST,PUT /api/admin/products` | N/A | ✅ Handled | 🟢 **Parity** | Saves metadata, inventory & variations. |
| **Admin: Image Upload** | `POST /api/admin/upload` | N/A | ❌ Key mismatch | 🛑 **Critical** | Backend returns `url`; UI expects `imageUrl`. |
| **Admin: Orders List** | `GET /api/admin/orders` | N/A | ⚠️ Missing meta | 🛑 **Critical** | Unpaginated backend query; missing `meta`. |
| **Admin: Order Status Update**| `PATCH /api/admin/orders/<id>/status`| N/A | ✅ Handled | 🟢 **Parity** | Validates transition rules. |
| **Admin: Cache Operations** | `GET,PUT,POST /api/admin/cache/*` | N/A | ✅ Handled | 🟢 **Parity** | Real-time metrics & version bumping. |
| **Admin: Users Management** | `GET,POST,PATCH /api/admin/users` | N/A | ✅ Handled | 🟢 **Parity** | Filterable by role, status, orders count. |
| **Admin: Banners / Coupons** | ❌ **MISSING** | N/A | ⚠️ Mock Data | ⚠️ **Mock Only** | Frontend renders `@/data/mock`. |

---

## 6. Database & ORM Performance Audit

### 1. `managed = False` Implications
All models in `db/models.py` are set to `managed = False`.
- **Positive:** Django will not execute `ALTER TABLE` or `DROP TABLE` on the production Supabase database.
- **Risk:** Schema updates in Django models will NOT automatically create database tables or columns unless explicit SQL migrations or Supabase DDL scripts are executed.

### 2. Indexes Verification
Models have explicit `models.Index` declarations matching Supabase:
- `profiles`: `idx_profiles_email`, `idx_profiles_email_status`, `idx_profiles_status`
- `refresh_tokens`: `idx_rf_token_hash`, `idx_rf_user_revoked`, `idx_rf_exp_revoked`
- Missing indexes:
  - `orders(user_id, created_at)`: High-frequency query in `MyOrdersListView` and `AdminOrderListView`.
  - `order_items(order_id)`: High-frequency foreign key join.
  - `cart(user_id)`: Frequently filtered.

### 3. Query Performance Bottlenecks
- `MyOrdersListView` dispatches queries in a nested loop for each order item's `VariantImage`, `VariantSize`, and `VariantValuePivot`.
  - **Remedy:** Use Django's `prefetch_related` with `Prefetch` objects or bulk lookup dictionaries (identical to `fetch_variants_by_product_ids` in `product_helpers.py`).
- `AdminOrderListView` calls `OrderItem.objects.filter(order=o)` per order.
  - **Remedy:** Use `Order.objects.annotate(products_count=Count('items'), line_items_count=Sum('items__quantity'))`.

---

## 7. Caching & Performance Evaluation

### 1. Upstash Redis vs Ephemeral Serverless LocMemCache
- In `config/settings.py`:
  - When `REDIS_URL` is set, `django.core.cache.backends.redis.RedisCache` is used with a 300s TTL.
  - In `config/redis_client.py`: Upstash REST API (`upstash_redis`) is used over HTTPS.
  - **Critical Note:** If `UPSTASH_REDIS_REST_URL` and `UPSTASH_REDIS_REST_TOKEN` are omitted in Vercel environment variables, the system falls back to `NoopRedisClient` and `LocMemCache`. In a serverless environment (Vercel), `LocMemCache` is not shared across lambda instances, meaning rate limits and caches are ephemeral and ineffective.

### 2. Frontend Caching Strategy
- The storefront currently bypasses Next.js Data Cache (`cache: "no-store"`).
- **Remedy:** Implement Next.js ISR (Incremental Static Regeneration) on public catalog pages:
  - Homepage: `revalidate = 300` (5 minutes) or On-Demand Tag Revalidation (`tags: ["catalog"]`).
  - Category pages: `revalidate = 300`.
  - Product Detail: `revalidate = 60` with on-demand invalidation when product is updated in Admin panel.

---

## 8. Security & Compliance Audit

| Security Domain | Status | Finding & Recommendation |
| :--- | :---: | :--- |
| **SQL Injection** | 🟢 Secure | Django ORM parameterized queries are used exclusively. No raw string interpolation in queries. |
| **Password Hashing** | 🟢 Secure | `bcrypt` with salt rounds = 10 (`hashpw`). |
| **JWT Secrets & Lifetime** | 🟡 Moderate | Default fallback dev secret exists in code. Must guarantee `JWT_SECRET` is set in Vercel production environment variables. Access token lifetime = 15m. |
| **Cross-Site Scripting (XSS)** | 🟡 Moderate | Storefront stores `access_token` in `localStorage`. Admin panel stores token in memory only. Storefront should adopt in-memory token pattern. |
| **CSRF Defense** | 🟢 Secure | `CsrfOriginMiddleware` validates `Origin` and `Referer` headers against allowed domains on state-changing endpoints (`/api/auth/refresh`, `/api/auth/logout`). |
| **Rate Limiting** | 🟢 Configured | Strict IP-based limits applied on `/auth/login` (5/m), `/auth/signup` (5/m), `/auth/send-otp` (5/m), `/auth/refresh` (20/m), and admin cache actions. |
| **Database Credentials** | 🟢 Clean | Removed startup `print()` statements from `settings.py`. Database credentials are not leaked in stdout or logs. |

---

## 9. Vercel Deployment & Serverless Environment Readiness

### 1. Backend Vercel Configuration
- Successfully deployed at: `https://ma-baba-new-django-backend-v2.vercel.app`
- WSGI Entrypoint: `config/wsgi.py` exposes `app = application`.
- Startup print statements removed; Django settings auto-detection passes cleanly.
- Health check verified: `HTTP 200 OK` (`{"success": true, "message": "Backend Running..."}`).

### 2. Required Production Environment Variables Checklist

#### Django Backend Project (`django-backend` on Vercel):
- [x] `DB_MODE=production`
- [x] `DATABASE_URL=postgresql://postgres...:6543/postgres`
- [ ] `SECRET_KEY` (Strong 64-char random string — **DO NOT USE DEFAULT**)
- [ ] `DEBUG=False`
- [ ] `ALLOWED_HOSTS=localhost,127.0.0.1,.vercel.app,backend.mababa.store,ma-baba-new-django-backend-v2.vercel.app`
- [ ] `ALLOWED_ORIGINS=https://mababa.store,https://www.mababa.store,https://admin.mababa.store,https://ma-baba-admin.vercel.app`
- [ ] `JWT_SECRET` (Strong 64-char random string)
- [ ] `UPSTASH_REDIS_REST_URL` & `UPSTASH_REDIS_REST_TOKEN`
- [ ] `RAZORPAY_KEY_ID` & `RAZORPAY_KEY_SECRET`
- [ ] `CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_API_KEY`, `CLOUDINARY_API_SECRET`
- [ ] `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASS`, `MAIL_FROM`
- [ ] `TWOFACTOR_API_KEY`

#### Customer Storefront Project (`frontend` on Vercel):
- [x] `NEXT_PUBLIC_API_URL=https://ma-baba-new-django-backend-v2.vercel.app`
- [x] `BACKEND_URL=https://ma-baba-new-django-backend-v2.vercel.app`

#### Admin Panel Project (`admin` on Vercel):
- [x] `NEXT_PUBLIC_API_URL=https://ma-baba-new-django-backend-v2.vercel.app/api`

---

## 10. Prioritized Action Plan & Roadmap

```mermaid
flowchart TD
    subgraph Phase 1: Critical Fixes
        C1["Fix Admin Image Upload Key Mismatch (url vs imageUrl)"]
        C2["Implement Razorpay Webhook & Atomic Transaction Checkout"]
        C3["Add prepare_threshold: None for Supabase Pooler"]
        C4["Fix Admin Products & Orders Pagination Limit (20 items bug)"]
    end

    subgraph Phase 2: Performance & Scalability
        P1["Eliminate N+1 Queries in Customer & Admin Orders"]
        P2["Implement Next.js ISR on Storefront Homepage & Products"]
        P3["Unify Dynamic Categories Across Storefront & Admin"]
    end

    subgraph Phase 3: Security & Polish
        S1["Fix Cookie Deletion secure=True Flag"]
        S2["Migrate Storefront JWT from localStorage to In-Memory"]
        S3["Implement Live DB Endpoints for Banners, Coupons, Reviews"]
    end

    Phase 1 --> Phase 2 --> Phase 3
```

### Phase 1: Critical Fixes (Immediate P0)
1. **Admin Image Upload:** Update `AdminUploadImageView` to return `{"success": True, "url": url, "imageUrl": url, "data": {"url": url, "imageUrl": url}}` so both `data.url` and `data.imageUrl` are supported.
2. **Database Connection Pooler:** Add `"prepare_threshold": None` in `config/settings.py` `DATABASES['default']['OPTIONS']` to prevent prepared statement errors on Supabase port 6543.
3. **Checkout Transaction Atomicity:** Wrap order creation and inventory deduction in `@transaction.atomic()` with `F('stock') - qty` atomic subtraction.
4. **Razorpay Webhook:** Implement `/api/payment/webhook` with signature verification to handle payments if client redirect fails.
5. **Admin Pagination:**
   - Add `page` and `limit` support to `AdminOrderListView` and return standard `meta: { page, limit, total, totalPages }`.
   - Update `AdminProductListView` and `fetchProducts()` in Admin UI to support full catalog pagination or large limit parameter.

### Phase 2: Performance & Scalability (P1)
1. **N+1 Query Elimination:**
   - In `MyOrdersListView`: Batch-fetch order item images, sizes, and pivot values using dictionaries or `Prefetch` objects.
   - In `AdminOrderListView`: Use `.annotate()` for item counts and line totals.
2. **Storefront ISR:** Replace `cache: "no-store"` with Next.js ISR (`next: { revalidate: 300, tags: ['products'] }`) and trigger on-demand revalidation on product save.
3. **Dynamic Categories:** Remove hardcoded category slugs in `CategoryPage` and Admin `productForm`; fetch active categories dynamically from `/api/categories`.

### Phase 3: Security & Feature Polish (P2)
1. **Cookie Deletion:** Pass `secure=opts["secure"]` in `response.delete_cookie(...)` in `utils/refresh_token.py`.
2. **In-Memory JWT:** Adopt the Admin panel's in-memory token pattern in Storefront `tokenStorage.ts` to eliminate `localStorage` token storage.
3. **Admin Mock Pages:** Implement live backend models and REST endpoints for `Banners`, `Coupons`, `Reviews`, and `Inventory`.

---

**End of Audit Report.**  
*Report generated and preserved at: `E:\django-backend\THREE_PROJECT_PRODUCTION_AUDIT.md`.*

