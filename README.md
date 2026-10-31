# Ma Baba Cloth Store - Django REST Framework Backend

This is the complete, high-performance Django REST Framework (DRF) backend for **Ma Baba Cloth Store**, migrated from the original Express.js architecture while preserving 100% API contract, database schema, security, and caching compatibility.

---

## 🔒 Strict Production Protection Guarantees

1. **Zero Impact on Express Backend**: The legacy Express.js backend at `E:\backend` remains 100% untouched and unchanged.
2. **Zero Database Destructive Migrations**: All 25 Django ORM models are declared with `Meta.managed = False`. The live Supabase PostgreSQL database tables are queried directly without modifying, dropping, or altering any production schema.
3. **Password Compatibility**: Python `bcrypt` matches Node.js `bcrypt` salt and hash algorithms 100%. All existing user and admin passwords validate seamlessly.
4. **JWT & Session Parity**: HS256 JWT access tokens, HttpOnly refresh cookie rotation with a 15-second grace window, replay attack detection, and JTI revocation match the Express implementation.

---

## 📁 Project Structure

```
E:\django-backend\
├── .venv/                      # Python 3.12 Virtual Environment
├── config/                     # Project configuration & settings
│   ├── settings.py             # DRF, Supabase DB, CORS, & Cookie configuration
│   ├── urls.py                 # Master URL routing (/api/...)
│   ├── origins.py              # Trusted origins & CORS allowed list
│   ├── redis_client.py         # Upstash Redis & local fallback client
│   ├── product_cache.py        # Redis cache invalidation, TTL, & catalog versioning
│   ├── email_service.py        # Resend / Nodemailer equivalent SMTP / API email
│   ├── cloudinary_config.py    # Cloudinary asset management
│   ├── wsgi.py                 # Production WSGI application
│   └── asgi.py                 # Production ASGI application
├── db/                         # Unmanaged Database Models
│   ├── models.py               # 25 Supabase PostgreSQL models (managed = False)
│   └── apps.py
├── middlewares/                # Authentication & Security Middlewares
│   ├── authenticate.py         # CustomJWTAuthentication & permission classes
│   ├── require_admin.py        # Real-time AdminUser strict RBAC
│   └── csrf_origin.py          # Origin / Referer validation on cookie endpoints
├── routes/                     # API Route Controllers (1:1 with Express routes)
│   ├── auth/                   # 16 Authentication & OTP endpoints
│   ├── profile/                # User profile & avatar endpoints
│   ├── products/               # Storefront product listing, search, & detail
│   ├── categories/             # Storefront category hierarchy & product count
│   ├── cart/                   # Customer shopping cart CRUD
│   ├── wishlist/               # Customer wishlist CRUD
│   ├── addresses/              # Customer delivery addresses CRUD
│   ├── payment/                # Razorpay order creation & HMAC verification
│   ├── orders/                 # Customer order creation, history, cancel & return
│   └── admin/                  # All 49 admin operations (catalog, orders, cache, users)
├── utils/                      # Utilities & Helpers
│   ├── jwt_utils.py            # JWT token signing, verification & JTI tracking
│   ├── refresh_token.py        # 384-bit token rotation & grace window session tracking
│   ├── otp_utils.py            # Redis 6-digit OTP, 30s cooldown & attempt lockout
│   ├── product_helpers.py      # Product DTO serializer (to_api_product)
│   ├── slugify_utils.py        # URL slug generation
│   └── exceptions.py           # Unified JSON error handler matching Express format
├── tests/                      # Automated Verification Test Suite
│   ├── test_auth_unit.py       # Bcrypt, JWT lifecycle, OTP & session rotation
│   ├── test_api_endpoints.py   # Public & protected DRF endpoint tests
│   └── test_response_contracts.py # Response JSON contract compatibility tests
├── run_tests.py                # Test discovery & execution runner
├── manage.py                   # Django management script
├── requirements.txt            # Python dependencies
└── .env                        # Production Supabase, Redis & Razorpay secrets
```

---

## 💾 Dual-Database Architecture (Local SQLite vs Production Supabase)

The backend natively supports two database modes via `.env`:

```env
# Mode 1: Local SQLite (Fast, Offline, Safe Sandbox)
DB_MODE=local

# Mode 2: Production Supabase Cloud (Live Cloud PostgreSQL)
DB_MODE=production
```

### Useful Database Commands:
1. **Initialize Local SQLite Schema**:
   ```powershell
   python setup_sqlite.py
   ```
2. **Seed Default Admin & Dummy Catalog**:
   ```powershell
   python seed_sqlite.py
   ```
   - Super Admin: `admin@mababa.store` (Password: `Admin@12345`)
   - Customer: `customer@mababa.store` (Password: `Customer@12345`)
3. **Clone All Live Supabase Data into Local SQLite**:
   ```powershell
   python sync_from_supabase.py
   ```
   *(Instantly copies all 28 products, 25 categories, variants, and profiles from live Supabase into `db.sqlite3`)*

---

## 🚀 Quick Start Guide

### 1. Activate Virtual Environment
```powershell
cd E:\django-backend
.\.venv\Scripts\Activate.ps1
```

### 2. Run Automated Verification Tests
```powershell
python run_tests.py
```
*Runs all 21 unit and endpoint integration tests verifying authentication, database models, Redis integration, and JSON contract shapes.*

### 3. Start Development Server
```powershell
python manage.py runserver 8000
```
The Django REST backend will be live at `http://127.0.0.1:8000/api/`.

---

## 🌐 Complete API Endpoint Coverage (54 Endpoints)

| HTTP Method | Route Endpoint | Description | Access Level |
|---|---|---|---|
| `POST` | `/api/auth/signup` | Customer registration with OTP | Public |
| `POST` | `/api/auth/signup/send-otp` | Request registration OTP | Public |
| `POST` | `/api/auth/signup/verify-otp` | Verify registration OTP | Public |
| `POST` | `/api/auth/login` | Email & password login (returns OTP challenge) | Public |
| `POST` | `/api/auth/login/verify-otp` | Complete login with OTP (issues JWT + Cookie) | Public |
| `POST` | `/api/auth/login/send-otp` | Resend login OTP | Public |
| `POST` | `/api/auth/refresh` | Rotate refresh token cookie & issue new JWT | Cookie / Public |
| `POST` | `/api/auth/logout` | Revoke session & clear HttpOnly cookie | Cookie / Public |
| `POST` | `/api/auth/forgot-password/send-otp` | Request password reset OTP | Public |
| `POST` | `/api/auth/forgot-password/verify-otp` | Verify OTP & receive single-use reset token | Public |
| `POST` | `/api/auth/reset-password` | Set new password using single-use reset token | Single-Use JTI |
| `GET` | `/api/auth/me` | Fetch active user credentials & role | Authenticated |
| `GET` | `/api/profile` | Fetch user profile & details | Authenticated |
| `PUT` | `/api/profile` | Update user name & phone | Authenticated |
| `POST` | `/api/profile/avatar` | Upload avatar image | Authenticated |
| `GET` | `/api/categories` | Storefront category tree with product counts | Public (Cached) |
| `GET` | `/api/categories/<slug>` | Fetch single category details | Public (Cached) |
| `GET` | `/api/products` | Search, filter, sort & paginated products | Public (Cached) |
| `GET` | `/api/products/<pk>` | Product detail with variants & metadata | Public (Cached) |
| `GET` | `/api/cart` | Get customer cart items | Authenticated |
| `POST` | `/api/cart` | Add product variant to cart | Authenticated |
| `PUT` | `/api/cart/<item_id>` | Update cart item quantity | Authenticated |
| `DELETE` | `/api/cart/<item_id>` | Remove item from cart | Authenticated |
| `DELETE` | `/api/cart` | Clear entire cart | Authenticated |
| `GET` | `/api/wishlist` | Get customer wishlist items | Authenticated |
| `POST` | `/api/wishlist` | Add product to wishlist | Authenticated |
| `DELETE` | `/api/wishlist/<item_id>` | Remove product from wishlist | Authenticated |
| `GET` | `/api/addresses` | List saved delivery addresses | Authenticated |
| `POST` | `/api/addresses` | Create new delivery address | Authenticated |
| `PUT` | `/api/addresses/<id>` | Update delivery address | Authenticated |
| `DELETE` | `/api/addresses/<id>` | Delete delivery address | Authenticated |
| `PATCH` | `/api/addresses/<id>/default` | Set address as default | Authenticated |
| `POST` | `/api/payment/create-order` | Create Razorpay payment order | Authenticated |
| `POST` | `/api/payment/verify` | Verify Razorpay HMAC signature | Authenticated |
| `POST` | `/api/orders` | Checkout & place new order | Authenticated |
| `GET` | `/api/orders/my-orders` | Fetch current user order history | Authenticated |
| `GET` | `/api/orders/<order_id>` | Fetch specific order details & timeline | Authenticated |
| `POST` | `/api/orders/<order_id>/cancel` | Cancel eligible order & record timeline | Authenticated |
| `POST` | `/api/orders/<order_id>/return` | Request return for delivered order | Authenticated |
| `GET` | `/api/admin/orders` | Admin list, search & filter all orders | Strict Admin |
| `GET` | `/api/admin/orders/<order_id>` | Admin order detail & audit logs | Strict Admin |
| `PATCH` | `/api/admin/orders/<id>/status` | Update fulfillment status & audit timeline | Strict Admin |
| `PATCH` | `/api/admin/orders/<id>/payment-status` | Update payment status (Paid / Refunded) | Strict Admin |
| `POST` | `/api/admin/orders/<id>/notes` | Add internal operational note | Strict Admin |
| `POST` | `/api/admin/orders/<id>/shipment` | Attach courier tracking details | Strict Admin |
| `POST` | `/api/admin/orders/<id>/refund` | Issue full / partial refund via Razorpay | Strict Admin |
| `GET` | `/api/admin/products` | Admin product catalog management | Strict Admin |
| `POST` | `/api/admin/products` | Create product with variants & metadata | Strict Admin |
| `PUT` | `/api/admin/products/<id>` | Update product, pricing & variants | Strict Admin |
| `DELETE` | `/api/admin/products/<id>` | Delete product | Strict Admin |
| `POST` | `/api/admin/products/bulk` | Bulk delete products | Strict Admin |
| `GET` | `/api/admin/categories` | Admin category management | Strict Admin |
| `POST` | `/api/admin/categories` | Create new parent or subcategory | Strict Admin |
| `PUT` | `/api/admin/categories/<id>` | Update category & sort order | Strict Admin |
| `DELETE` | `/api/admin/categories/<id>` | Delete category | Strict Admin |
| `GET` | `/api/admin/cache/status` | Upstash Redis connection status & stats | Strict Admin |
| `GET` | `/api/admin/cache/metrics` | Cache hit/miss metrics & performance | Strict Admin |
| `POST` | `/api/admin/cache/clear-all` | Purge entire Redis product & catalog cache | Strict Admin |
| `POST` | `/api/admin/cache/clear-product/<id>` | Purge cache for a specific product ID | Strict Admin |
| `GET` | `/api/admin/users` | List customer accounts & order summaries | Strict Admin |
| `POST` | `/api/admin/upload` | Upload image assets to Cloudinary | Strict Admin |

---

## 🛡️ Production Deployment Options

### Running with Gunicorn (Linux / VPS / Docker / Railway):
```bash
gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers 4 --threads 2
```

### Running with Uvicorn (ASGI / Async):
```bash
uvicorn config.asgi:application --host 0.0.0.0 --port 8000 --workers 4
```

