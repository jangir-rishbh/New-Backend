# Ma Baba Cloth Store — Express.js to Django REST Framework (DRF) Migration Plan

> [!IMPORTANT]
> **Core Principle**: This is a direct architectural migration and reimplementation. The existing Express.js backend (`E:\backend`) remains strictly untouched and read-only. The live PostgreSQL database and production tables will be preserved with zero schema destruction (`managed = False`).

---

## 1. Project Directory Architecture Comparison

The new Django backend directory structure inside `E:\django-backend` directly mirrors the logical structure of your current Express backend so that any developer can navigate it effortlessly:

```mermaid
graph LR
    subgraph Express ["Express.js (E:\backend)"]
        A1[server.js]
        A2[config/]
        A3[db/schema.js]
        A4[middlewares/]
        A5[routes/]
        A6[utils/]
    end

    subgraph Django ["Django DRF (E:\django-backend)"]
        B1[manage.py & config/wsgi.py]
        B2[config/]
        B3[db/models.py]
        B4[middlewares/]
        B5[routes/]
        B6[utils/]
    end

    A1 -.-> B1
    A2 -.-> B2
    A3 -.-> B3
    A4 -.-> B4
    A5 -.-> B5
    A6 -.-> B6
```

### Detailed Structural Mapping:

| Component | Existing Express.js (`E:\backend`) | New Django REST Framework (`E:\django-backend`) | Purpose |
| :--- | :--- | :--- | :--- |
| **Server / App Entry** | `server.js` | `manage.py`, `config/wsgi.py`, `config/urls.py` | App bootstrap, root URL routing, CORS |
| **Dependencies** | `package.json` | `requirements.txt` | Python packages (Django, DRF, psycopg2, upstash-redis, etc.) |
| **Environment** | `.env` | `.env`, `.env.example` | Database URL, Redis, Cloudinary, Razorpay, JWT Secret |
| **CORS & Origins** | `config/origins.js` | `config/origins.py` | Allowed production & preview subdomains |
| **Redis Client** | `config/redis.js` | `config/redis_client.py` | Safe Upstash Redis wrapper with fallback |
| **Product Cache** | `config/productCache.js` | `config/product_cache.py` | Catalog versioning, circular activity log, metrics |
| **Email Service** | `config/email/index.js` | `config/email_service.py` | SMTP OTP dispatch (Mailgun / Gmail) |
| **Database Models** | `db/schema.js` (25 tables) | `db/models.py` (25 Django models) | `managed=False` mapped to existing PostgreSQL tables |
| **JWT Authentication** | `middlewares/authenticate.js` | `middlewares/authenticate.py` | DRF `BaseAuthentication` checking Bearer JWT |
| **Admin Protection** | `middlewares/requireAdmin.js` | `middlewares/require_admin.py` | Real-time database check on `admin_users` table |
| **CSRF Defense** | `middlewares/validateCsrfOrigin.js` | `middlewares/csrf_origin.py` | Validates Origin/Referer on cookie-based routes |
| **JWT & Reset Engine**| `utils/jwt.js` | `utils/jwt_utils.py` | HS256 tokens, 10m resetToken with Redis JTI |
| **Refresh Rotation** | `utils/refreshToken.js` | `utils/refresh_token.py` | Cookie setting, 15s grace window, atomic rotation |
| **OTP Rate Limiting** | `utils/otp/index.js` | `utils/otp_utils.py` | Atomic 30s cooldown & 5-attempt lockout in Redis |
| **Auth Routes** | `routes/auth/` (16 routes) | `routes/auth/` | Signup, Login, OTP, Refresh, Password Reset |
| **Profile Routes** | `routes/profile/` (4 routes) | `routes/profile/` | Profile details, Avatar upload, Change password |
| **Storefront Catalog** | `routes/products/`, `categories/` | `routes/products/`, `categories/` | Product listings, details, category tree |
| **Cart & Wishlist** | `routes/cart/`, `wishlist/` | `routes/cart/`, `wishlist/` | Cart & Wishlist CRUD with attached variants |
| **Addresses** | `routes/addresses/` | `routes/addresses/` | Shipping address CRUD with default toggle |
| **Orders & Payments** | `routes/orders/`, `payment/` | `routes/orders/`, `payment/` | Order creation, timeline, cancel, return, Razorpay |
| **Admin Operations** | `routes/admin/` (49 routes) | `routes/admin/` | Products, variants, orders, users, cache, upload |

---

## 2. Full Audit & Inventory Summary

During the comprehensive scan of `E:\backend`, the following were inventoried and verified:
- **Total JavaScript Files Checked**: 123 files
- **Total Existing PostgreSQL Tables**: 25 tables (`categories`, `brands`, `products`, `product_variants`, `variant_sizes`, `profiles`, `admin_users`, `user_details`, `cart`, `wishlist`, `orders`, `variables`, `variable_values`, `addresses`, `order_items`, `variant_images`, `variant_value_pivot`, `product_descriptions`, `product_inventory`, `product_policies`, `product_shipping`, `product_tax`, `product_seo`, `product_filters`, `refresh_tokens`)
- **Total Active Endpoints**: **54 unique API endpoints** (16 Auth, 4 Profile, 4 Storefront, 4 Cart, 3 Wishlist, 5 Addresses, 5 Orders, 2 Payment, 49 Admin operations).
- **Core Security Controls**:
  1. *P0*: Single-use password reset tokens cryptographically signed with Redis JTI replay invalidation.
  2. *P1*: Restricted CORS/CSRF origin validation blocking untrusted `*.vercel.app` domains.
  3. *P1*: Atomic OTP 30s resend cooldown preventing unstored OTP emails.
  4. *P2*: Immediate session invalidation on password change across all devices.
  5. *P2*: Atomic refresh token rotation with a 15-second grace window for concurrent requests.

---

## 3. Step-by-Step Migration Roadmap

```mermaid
flowchart TD
    Step1["Step 1: Audit & Documentation (Completed)"] --> Step2["Step 2: Django Project Foundation & Settings"]
    Step2 --> Step3["Step 3: Database Models (db/models.py, managed=False)"]
    Step3 --> Step4["Step 4: Utilities, JWT, Refresh Token & OTP Engine"]
    Step4 --> Step5["Step 5: Authentication & Profile APIs"]
    Step5 --> Step6["Step 6: Storefront Catalog & Upstash Redis Caching"]
    Step6 --> Step7["Step 7: Cart, Wishlist, Addresses, Orders & Razorpay"]
    Step7 --> Step8["Step 8: Complete Admin Operations Suite"]
    Step8 --> Step9["Step 9: Automated Parity Testing (All 54 Endpoints)"]
    Step9 --> Step10["Step 10: Final Verification & Handover Report"]
```

### Phase Details:

#### Step 1: Audit & Documentation (DONE)
- Generated inside `E:\django-backend/`:
  - `MIGRATION_INVENTORY.md`
  - `API_COMPATIBILITY_MATRIX.md`
  - `DATABASE_SCHEMA_MAPPING.md`
  - `AUTHENTICATION_MIGRATION_PLAN.md`
  - `REDIS_MIGRATION_PLAN.md`
  - `MIGRATION_RISKS.md`
  - `MIGRATION_MASTER_PLAN.md`

#### Step 2: Django Foundation & Settings
- Create `manage.py`, `requirements.txt`, `.gitignore`, `.env.example`.
- Configure `config/settings.py` for Supabase PostgreSQL connection using `psycopg2` or `psycopg`.
- Set up CORS headers in Django matching `config/origins.js`.
- Set up logging, exception handlers, and response formatters to match `{ success: true/false, message, data }`.

#### Step 3: Database Models Layer (`db/models.py`)
- Re-create all 25 tables as Django models with exact `db_table` and `db_column` mappings.
- Use `managed = False` so Django will never attempt to run schema-altering migrations on live database tables.

#### Step 4: Security & Utility Services
- `utils/jwt_utils.py`: Generate and verify access tokens using `JWT_SECRET`.
- `utils/refresh_token.py`: Implement the 384-bit token generator, SHA-256 hash, HttpOnly cookie logic, and 15-second grace window atomic rotation.
- `utils/otp_utils.py`: Implement atomic Redis cooldown checks and 5-attempt limit using Lua scripts.
- `middlewares/authenticate.py`: Custom DRF authentication class.
- `middlewares/require_admin.py`: Strict admin authorization with real-time `admin_users` table validation.

#### Step 5: Authentication & Profile APIs
- Implement all 16 endpoints in `routes/auth/`.
- Implement all 4 endpoints in `routes/profile/` (including avatar upload to Cloudinary).
- Verify with live test account (`rishbhlamdiwal@gmail.com`).

#### Step 6: Storefront Catalog & Upstash Redis Caching
- Implement `routes/products/` and `routes/categories/`.
- Implement `config/product_cache.py`: catalog versioning, activity buffer, and metrics.

#### Step 7: Customer Operations (Cart, Wishlist, Addresses, Orders & Razorpay)
- Implement `routes/cart/` with attached variants and product data.
- Implement `routes/wishlist/`.
- Implement `routes/addresses/` with default address toggling.
- Implement `routes/payment/` with Razorpay order creation and HMAC signature verification.
- Implement `routes/orders/` (order creation, order history, cancel, return).

#### Step 8: Admin Management Operations
- Products & Variants management.
- Categories, Brands, and Variables management.
- Orders management (status update, timeline, shipment, COD, refund).
- Users management (roles, status toggle, customer details).
- Cache management (status, metrics, settings update, flush).

#### Step 9 & 10: Automated Testing & Handover
- Automated API test suite ensuring 100% parity with Express responses.
- Clear instructions to run the Django server (e.g. on port 8000) alongside Express without conflicts.
