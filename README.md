# Ma Baba Cloth Store v2 — Backend API (`django-backend`)

This is the central **Backend API server** for the **Ma Baba Cloth Store v2** e-commerce platform, built with **Django 5.1** and **Django REST Framework (DRF)**. It powers both the **Customer Website (`frontend`)** and the **Admin Panel (`new-admin`)** with secure, fast, and reliable data and business logic.

---

## Key Highlights for Clients

- **Single Central System:** Both the storefront website and the admin app connect to one unified API — products, orders, stock, and customer data stay in sync everywhere.
- **Secure Payments & Shipping:** Built-in integrations for online payments (**Razorpay**), Cash on Delivery (**COD**), and courier serviceability, shipment creation, and waybill fetching (**Delhivery**).
- **Fast Performance & Scalability:** **Upstash Redis caching** serves frequently accessed data (dashboard summary, products, categories) in milliseconds.
- **Dual-Database Isolation:** Local testing (**SQLite**) and live production (**Supabase PostgreSQL**) are completely separated so test data never affects the live store.
- **Built-in API Documentation:** Interactive **OpenAPI 3.0 (Swagger UI & ReDoc)** documentation is included for smooth developer handover and future maintenance.

---

## Complete Feature Overview

### 1. Authentication & Security
- User signup, login, and logout
- **OTP Verification:** Email OTP (**SMTP**) and mobile SMS OTP (**2Factor API**) verification and OTP-based login
- **Password Reset Flow:** `Forgot Password` → OTP verification → set new password
- **JWT + Refresh Token** authentication for secure, long-lived sessions
- **Role-Based Admin Guard:** Admin APIs are strictly restricted to authorized admin accounts (`IsAdminUserStrict`)
- `bcrypt` password hashing, CORS/CSRF Origin middleware, and rate limiting (`django-ratelimit`)
- User profile management, profile image upload, and password change

### 2. Catalog & Product Management
- **3-level category tree** and brand management
- Single and **multi-variant products** (colors/variants, sizes, per-variant images, pricing, and stock)
- Product descriptions, inventory, shipping dimensions, and filter metadata
- Dynamic **Variables** and **Attributes** (e.g., Size, Color, Fabric)
- Bulk delete, variant CRUD, and catalog seeding support

### 3. Storefront Shopping APIs
- **Cart:** Add items, update quantities, and remove items
- **Wishlist:** Save favorite products for later
- **Address Book:** Manage multiple delivery addresses and set a default address
- **Orders:** Place orders, view `My Orders`, order detail view, cancel orders, and submit return requests

### 4. Payments & Refund Management
- **Razorpay Integration:** Order creation and payment signature verification
- **Cash on Delivery (COD):** Admin-controlled enable/disable toggle, max order amount limit, and optional COD fee
- **Full & Partial Refunds:** Refunds recorded from the admin panel are automatically factored into net paid revenue on the dashboard

### 5. Delivery, Logistics & Warehouse Engine
- **Delhivery B2C Integration:**
  - Customer pincode serviceability check
  - Estimated delivery date calculation (`TAT` based)
  - Admin shipment creation and **waybill** fetching
  - Switchable Staging (test) and Live environments
- Configurable delivery rules managed via Admin APIs:
  - Warehouse and return address details
  - Dispatch handling days, cutoff hour (e.g., 4 PM IST), and skip-Sundays toggle
  - Flat shipping fee, margin percentage, and minimum shipping fee
  - Free delivery thresholds by minimum order value or minimum quantity

### 6. Media & Image Management
- **Cloudinary Integration:** Direct and signed image uploads
- Image cleanup utility (`image_cleanup.py`) for removing unused/replaced assets

### 7. Admin Dashboard, Inventory & Cache Control
- **Dashboard Summary API:** Single consolidated SQL aggregation returning product count, order count, net paid revenue, variable count, user count, low-stock count (stock ≤ 5), and the latest 6 orders
- **Order Workflow APIs:** Accept/reject orders, update order & payment status, add internal notes, manage shipments, fetch waybills, handle COD, and record refunds
- **Inventory APIs:** Stock listing and quick quantity updates
- **User Management APIs:** Customer listing and detailed profile views
- **Redis Cache Management:** Cache status, metrics, TTL settings, key stats, activity log, and selective/full cache clearing (`All`, `Product`, `Categories`, `Homepage`)
- **Storefront Revalidation:** Webhook trigger to refresh Next.js ISR cache when catalog data changes

---

## Third-Party Services & Hosting Considerations

For live production deployment, the client will need accounts for the following services (most offer free tiers or pay-as-you-go pricing):

| Service | Purpose |
| --- | --- |
| **Supabase (PostgreSQL)** | Production database |
| **Cloudinary** | Product & profile image hosting and optimization |
| **Razorpay** | Online payment gateway |
| **Delhivery** | Courier serviceability, shipments, and waybills |
| **Upstash Redis** | Fast caching and performance |
| **SMTP Email Server** | Email OTP and transactional emails |
| **2Factor API** | Mobile SMS OTP verification |

---

## Tech Stack

- **Framework:** Django 5.1, Django REST Framework
- **Databases:** SQLite (Local Dev) / PostgreSQL via Supabase (Production)
- **Caching:** Upstash Redis / Redis
- **Security:** JWT (`pyjwt`), `bcrypt`, `django-cors-headers`, `django-ratelimit`
- **API Docs:** `drf-spectacular` (OpenAPI 3.0)
- **Integrations:** `razorpay`, `cloudinary`, `requests`, `python-dotenv`

---

## Main API Groups

| Path | Description |
| --- | --- |
| `/api/health/` | Server & database health check |
| `/api/docs/` | Swagger UI (interactive API docs) |
| `/api/redoc/` | ReDoc API documentation |
| `/api/auth/` | Signup, login, OTP, password reset, refresh token, profile |
| `/api/products/` | Product listing & detail endpoints |
| `/api/categories/` | Category tree & detail endpoints |
| `/api/cart/` & `/api/wishlist/` | Cart and wishlist management |
| `/api/addresses/` | Saved customer addresses |
| `/api/orders/` | Place order, list, detail, cancel, return |
| `/api/payment/` | Razorpay order creation & verification |
| `/api/delivery/` | Pincode check & public delivery config |
| `/api/admin/` | Dashboard, products, orders, inventory, users, brands, categories, variables, attributes, delivery settings, uploads, cache |

---

## Local Setup (Developer Quick Start)

1. Activate the virtual environment:
   ```powershell
   .\.venv\Scripts\Activate.ps1
   ```
2. Install dependencies (if setting up fresh):
   ```powershell
   pip install -r requirements.txt
   ```
3. Configure environment variables in `.env` (never commit or share real secret keys):
   - Core: `DEBUG`, `SECRET_KEY`, `PORT`, `ALLOWED_HOSTS`, `ALLOWED_ORIGINS`, `DB_MODE`, `DATABASE_URL`
   - Auth: `JWT_SECRET`, `JWT_EXPIRES_IN`, `REFRESH_TOKEN_EXPIRES_DAYS`
   - Cache: `UPSTASH_REDIS_REST_URL`, `UPSTASH_REDIS_REST_TOKEN`
   - Media & Payments: `CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_API_KEY`, `CLOUDINARY_API_SECRET`, `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`
   - OTP & Email: `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASS`, `MAIL_FROM`, `TWOFACTOR_API_KEY`
   - Delivery & Revalidation: `DELHIVERY_PINCODE_BASE_URL`, `DELHIVERY_API_TOKEN`, `DELHIVERY_TEST_MODE`, `STOREFRONT_REVALIDATE_URL`, `STOREFRONT_REVALIDATE_SECRET`
4. Run system check and start the server:
   ```powershell
   python manage.py check
   python manage.py runserver 8000
   ```
5. Verify in browser: `http://127.0.0.1:8000/api/health/` and `http://127.0.0.1:8000/api/docs/`
