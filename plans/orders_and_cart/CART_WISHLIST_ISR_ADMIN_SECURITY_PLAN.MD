# Implementation Plan: Cart/Wishlist Optimistic UI, Static ISR & Admin Security

This plan outlines the architecture and execution steps for implementing:
1. **Local-First & Optimistic UI for Cart & Wishlist** (Next.js storefront with `localStorage` + debounced server sync).
2. **Static Public Pages with ISR** (`/about`, `/terms`, `/privacy`, `/blog`, `/faq`) while maintaining `no-store` / Redis-versioned dynamic catalog pages.
3. **Admin Security Hardening & Redis-Backed Rate Limiting** (Guarding `/api/auth/check-admin`, admin login endpoints, and all `/api/admin/*` routes against brute-force).

---

## 1. High-Level Architecture

```mermaid
flowchart TD
    subgraph Frontend_Storefront ["Next.js Storefront (E:/frontend)"]
        subgraph LocalFirst_State ["Local-First & Optimistic UI"]
            CartUI["Cart & Wishlist UI"]
            LocalStorageStore[("Browser LocalStorage<br/>ma_baba_local_cart<br/>ma_baba_local_wishlist")]
            DebounceSync["Debounced Sync Engine (500ms)<br/>- Batch rapid quantity +/-<br/>- Optimistic rollback on error<br/>- Guest-to-User auto-merge"]
        end

        subgraph ISR_Pages ["Static Pages & ISR"]
            StaticRoutes["/about, /terms, /privacy, /faq (revalidate: 86400)<br/>/blog (revalidate: 3600)"]
            DynamicCatalog["Catalog Routes (/, /product/:id, /category/:slug)<br/>STRICTLY: force-dynamic + cache: 'no-store'"]
        end
    end

    subgraph Backend_Security ["Django Backend (E:/django-backend)"]
        subgraph Admin_Security ["Admin Rate Limiting & Auth"]
            AdminLoginLimit["/api/auth/login & OTP (5/m)<br/>/api/auth/check-admin (10/m)"]
            AdminApiLimit["/api/admin/* (60/m read, 10/m mutations)"]
            RedisLimiter[("Redis Cache / Fallback<br/>Persistent Rate Limiting Keys")]
        end
    end

    CartUI <-->|Instant Read/Write| LocalStorageStore
    CartUI -->|Debounced Sync| DebounceSync
    DebounceSync -->|HTTP Sync| Backend_Security
    AdminLoginLimit --> RedisLimiter
    AdminApiLimit --> RedisLimiter
```

---

## 2. Step-by-Step Implementation Phases

### Phase 1: Cart & Wishlist Sync (Local-First & Optimistic UI)

#### Objective
Enable instant feedback for all cart and wishlist actions. Even when network is slow or offline, items update immediately. When rapid clicks occur (e.g., clicking `+` 5 times), UI increments smoothly while a single debounced sync request is sent to the backend.

#### Proposed Changes
1. **Create Storage & Sync Helpers** (`src/lib/cart/cartStorage.ts` & `src/lib/wishlist/wishlistStorage.ts`):
   - Storage keys: `ma_baba_local_cart` and `ma_baba_local_wishlist`.
   - Provide synchronous read, write, add, remove, and quantity update methods.
   - Maintain temporary negative IDs or UUIDs for locally added items until backend sync assigns a database ID.
2. **Refactor `CartProvider`** ([CartProvider/index.tsx](file:///E:/frontend/src/components/providers/CartProvider/index.tsx)):
   - **Instant Hydration**: Initialize immediately from `localStorage` on mount (zero loading flicker).
   - **Optimistic Actions**:
     - `addToCart(variantId, quantity, product)`: Update local state immediately, then queue sync.
     - `updateQuantity(itemId, newQuantity)`: Update UI immediately; debounce server sync by **500ms**.
     - `removeFromCart(itemId)`: Immediately filter item out of local state; sync delete to server.
     - **Rollback on Error**: If the server rejects the request (e.g., stock unavailable), revert to the previous state snapshot and display a toast alert.
     - **Guest-to-User Merge**: When user logs in (`auth-change`), automatically push any guest items in `localStorage` to `/api/cart` and fetch the consolidated cart.
3. **Refactor `WishlistProvider`** ([WishlistProvider/index.tsx](file:///E:/frontend/src/components/providers/WishlistProvider/index.tsx)):
   - Instant local toggle for wishlist items.
   - Debounced/background server sync to `/api/wishlist`.
4. **Update Cart Page & Product Details**:
   - Update [src/app/cart/page.tsx](file:///E:/frontend/src/app/cart/page.tsx) and [ProductDetails/index.tsx](file:///E:/frontend/src/components/products/ProductDetails/index.tsx) to leverage the provider's optimistic functions directly.

---

### Phase 2: Static Pages & Incremental Static Regeneration (ISR)

#### Objective
Implement pre-rendered static public pages with ISR so they serve instantly from edge/cache without touching the database, while guaranteeing that dynamic catalog routes stay strictly `no-store`.

#### Proposed Changes
1. **Create Static Pages with ISR**:
   - `/about` ([src/app/about/page.tsx](file:///E:/frontend/src/app/about/page.tsx)):
     - Company story, craft heritage of Ma Baba Cloth Store, quality guarantee.
     - `export const revalidate = 86400;` (Regenerates at most once per 24 hours).
   - `/terms` ([src/app/terms/page.tsx](file:///E:/frontend/src/app/terms/page.tsx)):
     - Terms of service, ordering policies, shipping terms.
     - `export const revalidate = 86400;` (24 hours).
   - `/privacy` ([src/app/privacy/page.tsx](file:///E:/frontend/src/app/privacy/page.tsx)):
     - Privacy policy, data handling, cookie policy.
     - `export const revalidate = 86400;` (24 hours).
   - `/faq` ([src/app/faq/page.tsx](file:///E:/frontend/src/app/faq/page.tsx)):
     - Frequently asked questions (sizing, delivery, payments, returns).
     - `export const revalidate = 86400;` (24 hours).
   - `/blog` ([src/app/blog/page.tsx](file:///E:/frontend/src/app/blog/page.tsx)):
     - Fashion styling tips, seasonal collection previews, fabric care guides.
     - `export const revalidate = 3600;` (1 hour).
2. **Verify Dynamic Catalog Isolation**:
   - Confirm [src/app/page.tsx](file:///E:/frontend/src/app/page.tsx), [src/app/product/[id]/page.tsx](file:///E:/frontend/src/app/product/[id]/page.tsx), and [src/app/category/[slug]/page.tsx](file:///E:/frontend/src/app/category/[slug]/page.tsx) retain `export const dynamic = "force-dynamic"` and `{ cache: "no-store" }`.

---

### Phase 3: Admin Panel Security & Redis-Backed Rate Limiting

#### Objective
Harden admin endpoints and login flows against brute-force attacks, credential stuffing, and unauthorized resource exhaustion using Redis-backed rate limits.

#### Proposed Changes
1. **Redis Rate-Limiting Configuration** ([django-backend/config/settings.py](file:///E:/django-backend/config/settings.py)):
   - Configure a persistent cache backend for rate limiting. When `UPSTASH_REDIS_REST_URL` or standard Redis is available, rate-limit counters are shared and persisted in Redis.
   - Configure `RATELIMIT_CACHE_BACKEND` or custom Redis rate-limit validator.
2. **Protect Admin Authentication & Discovery Endpoints** ([routes/auth/views.py](file:///E:/django-backend/routes/auth/views.py)):
   - Apply `@ratelimit(key='ip', rate='10/m', method='GET', block=True)` to `CheckAdminView` (`/api/auth/check-admin`).
   - Ensure `LoginSendVerifyOtpView`, `LoginSendEmailOtpView`, and `LoginSendMobileOtpView` are strictly capped at `5/m`.
3. **Protect Admin-Specific Management Routes** ([routes/admin/urls.py](file:///E:/django-backend/routes/admin/urls.py) & [middlewares/require_admin.py](file:///E:/django-backend/middlewares/require_admin.py)):
   - Add rate-limiting decorator / permission class to `/api/admin/*`:
     - Standard admin operations: `60/m` per IP or admin user ID.
     - Critical mutation endpoints (e.g. `/api/admin/cache/clear-all`): `10/m`.
4. **Standardized 429 Response Handling**:
   - Ensure rate limit breaches return HTTP 429 Too Many Requests with JSON payload `{ "success": false, "code": "RATE_LIMIT_EXCEEDED", "message": "Too many requests. Please wait before trying again." }` and `Retry-After` header.

---

## 3. Verification & Testing Strategy

1. **Cart & Wishlist Test**:
   - Test adding items offline / unauthenticated -> confirm stored in `localStorage`.
   - Test rapid clicking on quantity increment (`+`) -> confirm UI updates immediately without lag and network tab fires only 1 debounced request.
   - Test login with items in guest cart -> confirm items are preserved and synced to backend.
2. **ISR & Static Pages Test**:
   - Run Next.js build or route check -> verify `/about`, `/terms`, `/privacy`, `/blog`, `/faq` are generated as static (○) with revalidate timestamps.
   - Verify catalog routes (`/`, `/product/:id`) remain dynamic (ƒ) with `no-store`.
3. **Admin Security Test**:
   - Send 11 rapid requests to `/api/auth/check-admin` -> verify 11th request receives HTTP 429.
   - Send rapid requests to `/api/admin/cache/clear-all` -> verify rate limiting triggers.
   - Run backend test suite (`pytest` / `test_api_endpoints.py`) to ensure 100% existing tests remain passing.

---

## 4. User Approval Request

Please review this plan. Once approved, I will begin implementing Phase 1, Phase 2, and Phase 3, followed by comprehensive verification.
