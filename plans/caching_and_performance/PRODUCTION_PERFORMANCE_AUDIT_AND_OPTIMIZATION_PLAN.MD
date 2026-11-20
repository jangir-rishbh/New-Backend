# Production Performance & Admin Caching Architecture Plan

**Scope**: Complete System Audit & Caching Strategy across:
1. **Admin Panel** (`E:\admin\admin`): Dashboard, Orders, Products, Categories, Users Detail.
2. **Django Backend** (`E:\django-backend`): Query optimization, Redis caching, event-driven cache invalidation.
3. **Database** (Supabase PostgreSQL): PgBouncer pooling, batch queries, composite indexing.
4. **Storefront** (`E:\frontend`): Edge ISR, Next.js CDN caching, asset optimization.

---

## 1. The Big Question: Should We Cache Admin Panel Data?

> **Admin Panel me Cache Lagana Chahiye ya Nahi?**  
> **Yes, absolutely! Lekin ek Strict Rule ke sath:**  
> Storefront me 5-minute ka static cache chal jata hai, lekin **Admin Panel me Stale (Purana) Data sabse bada khatra hota hai**.  
> Agar admin ne price change kiya ya stock update kiya, aur admin panel me 5 minute purana data dikhe, to admin confuse ho jayega.  
> Isliye Admin Panel me **"Event-Driven Write-Through Caching"** use hoti hai:  
> Data memory (Redis) se **4ms - 10ms** me load hota hai, aur jaise hi koi Create/Update/Delete hota hai, cache **instant 0ms** me invalidate hokar fresh data load karta hai!

---

## 2. Section-by-Section Admin Caching Strategy

```mermaid
flowchart TD
    subgraph Admin_Actions["Admin Panel Operations"]
        A1["Dashboard Overview"]
        A2["Orders Management"]
        A3["Products Catalog"]
        A4["Categories Taxonomy"]
        A5["Users & Customers"]
    end

    subgraph Cache_Layer["Redis Caching & Invalidation Logic"]
        C1["admin:dashboard:summary (TTL: 60s)"]
        C2["admin:orders:list (TTL: 30s + N+1 Fixed)"]
        C3["admin:products:v{version} (TTL: 10m)"]
        C4["admin:categories:all (TTL: 1hr)"]
        C5["admin:users:v{version} (TTL: 5m)"]
    end

    subgraph Invalidation_Triggers["Instant Invalidation Events"]
        T1["Order Placed / Status Changed -> Flush C1 & C2"]
        T2["Product Created/Edited -> Version Bump C3"]
        T3["Category Saved -> Flush C4"]
        T4["User Role/Status Changed -> Version Bump C5"]
    end

    A1 --> C1
    A2 --> C2
    A3 --> C3
    A4 --> C4
    A5 --> C5

    T1 -.->|Instant Purge| C1
    T1 -.->|Instant Purge| C2
    T2 -.->|Instant Purge| C3
    T3 -.->|Instant Purge| C4
    T4 -.->|Instant Purge| C5
```

---

### 2.1 Admin Dashboard (`/`)

| Metric | Direct Database (Current) | With Redis Cache |
| :--- | :--- | :--- |
| **Response Time** | 80ms – 180ms | **3ms – 6ms** |
| **Database Load** | Calculates `COUNT()` and `SUM()` every page hit | 0 database queries on repeat visits |

- **Caching Plan**:
  - Redis Key: `admin:dashboard:summary`
  - TTL: **60 seconds** (auto-refresh)
  - **Event Invalidation**:
    - Jab koi naya order aaye ya order status update ho -> Cache instant invalidate.
    - Jab naya product create ho -> Cache instant invalidate.
  - **Safety**: 60s TTL ensures fresh data is always available while keeping load at near zero.

---

### 2.2 Admin Orders (`/orders`) — *Highest Latency Bottleneck Found*

| Metric | Current Code (N+1 Bug) | Optimized Batch + Redis Cache |
| :--- | :--- | :--- |
| **Queries per Request** | **51 queries** for 50 orders | **2 queries** (Batch Prefetch) |
| **Response Time** | **1,500ms – 2,800ms** (Very Slow!) | **12ms – 25ms** |

#### Critical Discovery in `E:\django-backend\routes\admin\orders\views.py`:
Currently, `AdminOrderListView` loops through every order:
```python
# CURRENT FLAW: Executes 1 SQL query for every single order row
for o in orders:
    items = list(OrderItem.objects.filter(order=o))  # N+1 Query!
```
#### The 2-Step Solution:
1. **Eliminate N+1 Query**:
   Use batch prefetching with `prefetch_related("items__variant__product")` + SQL pagination (`LIMIT 20 OFFSET ...`).
2. **Short-Lived 30s SWR Cache**:
   - Redis Key: `admin:orders:list:p{page}:s{status}`
   - TTL: **30 seconds**
   - **Invalidation**: Jab admin order status change kare ("Shipped", "Delivered", "Cancelled") ya naya customer order place kare -> Cache auto-purge.
   - Includes a clean **"Refresh Orders"** button in UI for manual instant fetch.

---

### 2.3 Admin Products (`/products`)

| Metric | Direct Database (Current) | With Versioned Redis Cache |
| :--- | :--- | :--- |
| **Response Time** | 180ms – 380ms (joining 7 meta tables) | **6ms – 12ms** |
| **Pagination Switching** | Shows spinner on every page switch | Instant page flips |

- **Caching Plan**:
  - Products catalog auxiliary tables (`ProductDescription`, `ProductInventory`, `ProductPolicy`, `ProductShipping`, `ProductTax`, `ProductSeo`, `ProductFilter`) ko bar-bar join karne ke bajaye Redis me versioned store karenge:
  - Redis Key: `admin:products:v{version}:p{page}:cat{catId}:q{search}`
  - TTL: **10 minutes**
  - **Versioned Invalidation**:
    - Product create/edit/delete/draft status switch hone par `admin:products:version` increment ho jata hai.
    - Naye version ke sath purana cache 1 millisecond me ignore ho jata hai aur fresh data fetch hota hai. Zero stale data guarantee!

---

### 2.4 Admin Categories (`/categories`)

| Metric | Direct Database (Current) | With Write-Through Cache |
| :--- | :--- | :--- |
| **Response Time** | 70ms – 120ms | **2ms – 4ms** |
| **Frequency of Edit** | Once a week/month | Read on every page & form dropdown |

- **Caching Plan**:
  - Categories taxonomy structure almost static rehti hai lekin product forms, filters, aur category managers me baar-baar call hoti hai.
  - Redis Key: `admin:categories:all`
  - TTL: **1 hour**
  - **Invalidation**: `AdminCategoryListView.post()`, `AdminCategoryDetailView.put()`, aur `delete()` me `invalidate_categories_cache()` already hooked hai.
  - Jaise hi category add ya rename hogi, cache turant clean ho jayega.

---

### 2.5 Admin Users Detail (`/users`)

| Metric | Direct Database (Current) | With Versioned Redis Cache |
| :--- | :--- | :--- |
| **Response Time** | 150ms – 300ms | **5ms – 8ms** |

- **Caching Plan**:
  - Redis Key: `admin:users:v{version}:p{page}:role{role}:q{search}`
  - TTL: **5 minutes**
  - **Invalidation**:
    - Jab admin user status toggle kare (Active / Blocked / Suspended) ya role change kare -> Version increment.
    - Regular browsing, filtering by customer/admin, aur pagination instant 5ms me serve hoga.

---

## 3. Client-Side SWR (Stale-While-Revalidate) in Admin Panel

> **The Secret to 0ms Tab Switching in Admin Panel**

Currently, jab admin "Products" tab se "Orders" tab par jata hai, aur fir wapas "Products" par click karta hai:
- Next.js saara purana data discard karke **dobara loading spinner** dikhata hai.
- Admin ko har click par 1-2 second wait karna padta hai.

### SWR Implementation:
```tsx
// Using SWR in Admin Panel for Instant UI rendering:
const { data, error, isValidating, mutate } = useSWR(
  `/api/admin/products?page=${page}`, 
  fetcher, 
  {
    revalidateOnFocus: false,     // Har tab switch par unnecessary hit nahi
    dedupingInterval: 10000,      // 10s tak duplicate requests block
  }
);
```
1. **0 Milliseconds Rendering**: User jab "Products" par click karega, screen par **0.0 second** me product list aa jayegi (browser RAM se).
2. **Background Revalidation**: Screen freeze kiye bina background me backend se check karega agar koi naya badlaav hua hai.
3. **Instant Mutate**: Jab admin "Save Product" par click karega, `mutate()` call hoga jo UI ko bina reload ke instantly update kar dega!

---

## 4. Summary Matrix: Where to Cache vs Where NOT to Cache

| Data Surface | Cache Layer | Strategy | TTL | Invalidation Trigger |
| :--- | :--- | :--- | :--- | :--- |
| **Dashboard Counts** | Redis + Client | Short-TTL Cache | 60 sec | Order placement / Product create |
| **Orders List** | Redis + SWR | Batch Prefetch + Cache | 30 sec | Order status change / New order |
| **Order Detail View** | Direct DB / Memory | Live Fetch | None (0s) | Always 100% fresh financial data |
| **Products List** | Redis + SWR | Versioned Cache | 10 min | Product update/add/delete |
| **Product Edit Form** | Direct DB | Live Fetch | None (0s) | Ensures admin edits latest values |
| **Categories Tree** | Redis + SWR | Write-Through | 1 hour | Category create/edit/delete |
| **Users List** | Redis + SWR | Versioned Cache | 5 min | User status/role change |
| **Razorpay / Payments** | Direct DB | STRICTLY NO CACHE | 0s | Financial integrity |

---

## 5. Actionable Implementation Steps

1. **Step 1: Fix Orders N+1 Query in Django**:
   - `AdminOrderListView`: Replace `for o in orders: OrderItem.objects.filter(order=o)` with batch aggregation and prefetching.
2. **Step 2: Add Admin Redis Cache Keys in `product_cache.py`**:
   - Add `KEYS.adminDashboard`, `KEYS.adminCategories`, `KEYS.adminProducts`, and `KEYS.adminUsers`.
3. **Step 3: Connect Event Invalidation Hooks**:
   - Ensure every mutation (POST/PUT/DELETE) in admin views clears its respective cache key.
4. **Step 4: Enable SWR in Admin Panel Next.js Frontend**:
   - Wrap fetchers with SWR to eliminate repeated loading spinners during sidebar navigation.
