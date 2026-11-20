# Master Plan: Migrating Express.js Backend to Django REST Framework (DRF)
**Project**: Ma Baba Cloth Store  
**Location**: `E:\django-backend` (New clean directory)  
**Reference Codebase**: `E:\backend` (Read-only, 100% untouched)  

---

## 1. Executive Summary & Core Objective

The goal is to re-implement the complete backend for **Ma Baba Cloth Store** in **Python & Django REST Framework (DRF)**, matching the existing **Node.js + Express.js** backend functionality, directory architecture, database schema, and API contracts with 100% fidelity.

### Strict Non-Negotiable Rules:
1. **Express Backend Untouched**: `E:\backend` will NEVER be edited, deleted, or modified.
2. **Storefront & Admin Untouched**: `E:\frontend` and `E:\admin\admin` remain untouched during migration.
3. **Database Untouched**: Live Supabase PostgreSQL tables will NOT be dropped, renamed, or migrated by Django migrations (`managed = False`).
4. **No Secrets Exposed**: All sensitive credentials remain in `.env` only.
5. **No Mocking / Incomplete Stubs**: All business logic (pricing, inventory, OTP, token rotation, Redis caching, image upload, Razorpay) will be completely implemented.

---

## 2. Directory Architecture Comparison

To fulfill the user's requirement: *"mere current backend ki structure hai vaisi hi muje django backend ki rakhni hai"*:

```text
Existing Express.js Backend (E:\backend)       -->  New Django Backend (E:\django-backend)
─────────────────────────────────────────────      ──────────────────────────────────────────────
server.js                                      -->  manage.py & config/wsgi.py / asgi.py
package.json                                   -->  requirements.txt
.env                                           -->  .env & .env.example
config/origins.js                              -->  config/origins.py (CORS & Preview domains)
config/redis.js                                -->  config/redis_client.py (Upstash REST/Redis)
config/productCache.js                         -->  config/product_cache.py (Versioned cache, metrics)
config/email/index.js                          -->  config/email_service.py (SMTP OTP mailer)
config/cloudinary/index.js                     -->  config/cloudinary_config.py
middlewares/authenticate.js                    -->  middlewares/authenticate.py (DRF JWT Auth class)
middlewares/requireAdmin.js                    -->  middlewares/require_admin.py (Admin DB verification)
middlewares/validateCsrfOrigin.js              -->  middlewares/csrf_origin.py (CSRF validation)
db/schema.js (25 tables)                       -->  db/models.py (25 Django models, managed=False)
utils/jwt.js                                   -->  utils/jwt_utils.py (HS256 access & reset tokens)
utils/refreshToken.js                          -->  utils/refresh_token.py (Cookie, grace window, replay)
utils/otp/index.js                             -->  utils/otp_utils.py (Atomic Redis cooldown & attempts)
routes/auth/                                   -->  routes/auth/ (All 16 authentication endpoints)
routes/products/                               -->  routes/products/ (Storefront product listings & details)
routes/categories/                             -->  routes/categories/ (Category tree & slug lookup)
routes/cart/                                   -->  routes/cart/ (Cart CRUD with attached variants)
routes/wishlist/                               -->  routes/wishlist/ (Wishlist CRUD with attached products)
routes/addresses/                              -->  routes/addresses/ (Address CRUD & default toggling)
routes/orders/                                 -->  routes/orders/ (Order creation, my-orders, cancel, return)
routes/payment/                                -->  routes/payment/ (Razorpay create-order & HMAC verify)
routes/profile/                                -->  routes/profile/ (Profile CRUD, avatar upload, password)
routes/admin/                                  -->  routes/admin/ (All admin products, orders, users, cache)
```

---

## 3. Incremental Execution Roadmap

### Phase 1: Audit & Documentation (Completed)
- Full scan of 123 JavaScript files, 25 DB tables, 54 API endpoints.
- Created `MIGRATION_INVENTORY.md`, `API_COMPATIBILITY_MATRIX.md`, `DATABASE_SCHEMA_MAPPING.md`, `AUTHENTICATION_MIGRATION_PLAN.md`, `REDIS_MIGRATION_PLAN.md`, `MIGRATION_RISKS.md`.

### Phase 2: Django Foundation & Environment Setup
- Verify Python 3.11/3.12 availability.
- Initialize `django-backend` with `manage.py`, `requirements.txt`, `.env.example`, `.gitignore`.
- Set up `config/settings.py` (database connection to Supabase PostgreSQL, CORS headers matching `origins.js`, Upstash Redis configuration, logging).

### Phase 3: Database Models Layer (`db/models.py`)
- Define all 25 models with exact `db_table` names and exact `db_column` mappings.
- Set `managed = False` so Django does not create duplicate or conflicting migrations against the existing database.
- Verify read/write ORM queries against a non-destructive test record.

### Phase 4: Core Security & Utilities Layer
- `utils/jwt_utils.py`: Token signing and verification with `JWT_SECRET`.
- `utils/refresh_token.py`: 384-bit raw token generator, SHA-256 hashing, HttpOnly cookie setter, atomic rotation with 15-second grace window, replay attack detection.
- `utils/otp_utils.py`: Atomic Redis cooldown check (30s) and attempt lockout (5 attempts).
- `middlewares/authenticate.py` & `middlewares/require_admin.py`: DRF authentication and permission classes.
- `middlewares/csrf_origin.py`: CSRF origin verification on cookie-based routes.

### Phase 5: Authentication & Profile APIs
- Implement all 16 endpoints in `routes/auth/` (`signup`, `login`, `login/verify-otp`, `refresh`, `logout`, `send-otp`, `verify-otp`, `send-reset-otp`, `verify-reset-otp`, `reset-password`, etc.).
- Implement all 4 endpoints in `routes/profile/` (`profile/<email>`, `update`, `image`, `change-password`).
- Test with existing user credentials (`rishbhlamdiwal@gmail.com`).

### Phase 6: Storefront Catalog & Caching
- Implement `routes/products/`: public listings with category filtering, normalized query caching, and product detail view.
- Implement `routes/categories/`: category tree building with nested children and product counts.
- Implement `config/product_cache.py`: catalog versioning (`incr`), metric tracking, circular activity log.

### Phase 7: Customer Operations (Cart, Wishlist, Addresses, Orders, Payment)
- Implement `routes/cart/`: fetch with attached variants, add/increment, update, delete.
- Implement `routes/wishlist/`: fetch with attached products, add, delete.
- Implement `routes/addresses/`: CRUD with default address toggle logic.
- Implement `routes/payment/`: Razorpay order creation and HMAC-SHA256 signature verification.
- Implement `routes/orders/`: order creation (COD & Razorpay), my-orders with shipment timeline, cancellation & return.

### Phase 8: Admin Management APIs
- Implement `routes/admin/products/`: full CRUD, variant management, catalog seeding, bulk delete.
- Implement `routes/admin/categories/`, `brands/`, `variables/`.
- Implement `routes/admin/orders/`: status updates, payment status, notes, shipment, COD, refunds.
- Implement `routes/admin/users/`: customer list, role upgrade/downgrade, status toggle.
- Implement `routes/admin/upload/`: Cloudinary image upload.
- Implement `routes/admin/cache/`: activity log, metrics, connection status, settings update, clear-all, clear-product.

### Phase 9: Automated Testing & Verification
- Comprehensive test suite covering all 54 endpoints.
- Verifying JSON responses match Express backend format byte-for-byte.
- Testing auth rotation, grace window, and replay protection.

### Phase 10: Final Handover & Reporting
- Detailed migration report with exact run commands and testing instructions.

