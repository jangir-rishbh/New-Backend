# Ma Baba Cloth Store — Migration Inventory

**Source Backend**: Node.js + Express.js (`E:\backend`)  
**Target Backend**: Python + Django REST Framework (`E:\django-backend`)  
**Database**: Supabase PostgreSQL (Public Schema, 25 Existing Tables)  
**Caching**: Upstash Redis (REST / RESP Compatible)  
**Status**: Comprehensive Pre-Migration Audit Complete  

---

## 1. Application Overview & Entry Points

- **Entry Point**: `server.js` (Express 5.2.1, HTTP listener, Swagger UI at `/api-docs`, Health endpoints at `/api` and `/api/health`).
- **Core Router**: `routes/index.js` (Mounts auth, profile, and security validation middlewares).
- **Sub-Routers**:
  1. `/api/auth` -> `routes/auth/` & `routes/profile/`
  2. `/api/products` -> `routes/products/index.js`
  3. `/api/categories` -> `routes/categories/index.js`
  4. `/api/cart` -> `routes/cart/index.js` (Protected by `authenticate`)
  5. `/api/wishlist` -> `routes/wishlist/index.js` (Protected by `authenticate`)
  6. `/api/orders` -> `routes/orders/index.js` (Protected by `authenticate`)
  7. `/api/addresses` -> `routes/addresses/index.js` (Protected by `authenticate`)
  8. `/api/payment` -> `routes/payment/index.js` (Protected by `authenticate`)
  9. `/api/admin` -> `routes/admin/index.js` (Protected by `requireAdmin`)

---

## 2. Complete Inventory of Existing Endpoints (54 Endpoints)

### A. Authentication & User Account (`/api/auth`)
| # | Method | Path | Auth Required | Description |
|---|---|---|---|---|
| 1 | POST | `/api/auth/signup` | Public | Customer account registration |
| 2 | POST | `/api/auth/login` | Public | Step 1 login (password verification or OTP requirement check) |
| 3 | POST | `/api/auth/login/verify-otp` | Public | Step 3 login (verify OTP, issue JWT + HttpOnly refresh cookie) |
| 4 | POST | `/api/auth/login/send-verify-otp` | Public | Send verification OTP to email |
| 5 | POST | `/api/auth/login/verify-email` | Public | Verify customer email address |
| 6 | POST | `/api/auth/login/send-email-otp` | Public | Send login OTP to registered email |
| 7 | POST | `/api/auth/login/send-mobile-otp` | Public | Send login OTP to mobile via 2Factor SMS |
| 8 | POST | `/api/auth/logout` | CSRF/Cookie | Invalidate refresh token session & clear cookie |
| 9 | POST | `/api/auth/refresh` | CSRF/Cookie | Silent refresh token rotation with 15s grace window |
| 10 | GET | `/api/auth/check-admin` | Bearer Token | Verify whether the authenticated user has admin status |
| 11 | POST | `/api/auth/check-email` | Public | Check if email already registered |
| 12 | POST | `/api/auth/send-otp` | Public | Generic email OTP dispatch with atomic 30s cooldown |
| 13 | POST | `/api/auth/verify-otp` | Public | Verify generic email OTP (5 attempts limit) |
| 14 | POST | `/api/auth/send-reset-otp` | Public | Send password reset OTP with atomic cooldown |
| 15 | POST | `/api/auth/verify-reset-otp` | Public | Verify reset OTP & issue cryptographically signed resetToken |
| 16 | POST | `/api/auth/reset-password` | Single-use Token | Reset password using valid `resetToken` (all sessions revoked) |

### B. User Profile (`/api/auth/profile`)
| # | Method | Path | Auth Required | Description |
|---|---|---|---|---|
| 17 | GET | `/api/auth/profile/:email` | Authenticated (Owner/Admin) | Fetch full user profile & user details |
| 18 | PUT | `/api/auth/profile/:email` | Authenticated (Owner/Admin) | Update full name, phone, gender, dob |
| 19 | POST | `/api/auth/profile/:email/image` | Authenticated (Owner/Admin) | Upload profile picture to Cloudinary & update DB |
| 20 | POST | `/api/auth/profile/:email/change-password` | Authenticated (Owner/Admin) | Change password & revoke all active refresh sessions |

### C. Public Storefront Catalog (`/api/products` & `/api/categories`)
| # | Method | Path | Auth Required | Description |
|---|---|---|---|---|
| 21 | GET | `/api/products` | Public (Cached) | List active products, category filtering, variants & metadata |
| 22 | GET | `/api/products/:id` | Public (Cached) | Single product details with full variants and metadata |
| 23 | GET | `/api/categories` | Public (Cached) | Nested category hierarchy tree + flat list with product counts |
| 24 | GET | `/api/categories/:slug` | Public | Category details by slug with active child subcategories |

### D. Cart Management (`/api/cart`)
| # | Method | Path | Auth Required | Description |
|---|---|---|---|---|
| 25 | GET | `/api/cart/:userId` | Authenticated (Owner/Admin) | Fetch user cart items with attached variant/product data |
| 26 | POST | `/api/cart` | Authenticated (Owner/Admin) | Add product variant to cart (or increment quantity) |
| 27 | PUT | `/api/cart/:id` | Authenticated (Owner/Admin) | Update cart item quantity (auto-remove if quantity < 1) |
| 28 | DELETE | `/api/cart/:id` | Authenticated (Owner/Admin) | Remove specific item from cart |

### E. Wishlist Management (`/api/wishlist`)
| # | Method | Path | Auth Required | Description |
|---|---|---|---|---|
| 29 | GET | `/api/wishlist/:userId` | Authenticated (Owner/Admin) | Fetch user wishlist items with attached product data |
| 30 | POST | `/api/wishlist` | Authenticated (Owner/Admin) | Add item to wishlist (prevents duplicate) |
| 31 | DELETE | `/api/wishlist/:id` | Authenticated (Owner/Admin) | Remove item from wishlist |

### F. Customer Addresses (`/api/addresses`)
| # | Method | Path | Auth Required | Description |
|---|---|---|---|---|
| 32 | GET | `/api/addresses` | Authenticated (Owner/Admin) | List user shipping addresses (default first) |
| 33 | POST | `/api/addresses` | Authenticated (Owner/Admin) | Create new shipping address |
| 34 | PUT | `/api/addresses/:id` | Authenticated (Owner/Admin) | Update existing address |
| 35 | DELETE | `/api/addresses/:id` | Authenticated (Owner/Admin) | Delete shipping address |
| 36 | PATCH | `/api/addresses/:id/default` | Authenticated (Owner/Admin) | Set specific address as default (unsets others) |

### G. Customer Orders (`/api/orders`)
| # | Method | Path | Auth Required | Description |
|---|---|---|---|---|
| 37 | POST | `/api/orders` | Authenticated (Owner/Admin) | Create order (COD or post-Razorpay verification) |
| 38 | GET | `/api/orders/my-orders` | Authenticated | Fetch paginated orders of current authenticated user |
| 39 | GET | `/api/orders/:id` | Authenticated (Owner/Admin) | Fetch order detail with items and shipment timeline |
| 40 | POST | `/api/orders/:id/cancel` | Authenticated (Owner/Admin) | Cancel pending/processing order & restore inventory |
| 41 | POST | `/api/orders/:id/return` | Authenticated (Owner/Admin) | Request return for delivered order |

### H. Payments Integration (`/api/payment`)
| # | Method | Path | Auth Required | Description |
|---|---|---|---|---|
| 42 | POST | `/api/payment/create-order` | Authenticated | Create Razorpay order with currency INR and receipt |
| 43 | POST | `/api/payment/verify` | Authenticated | Verify Razorpay HMAC-SHA256 payment signature |

### I. Admin Operations (`/api/admin`)
| # | Method | Path | Auth Required | Description |
|---|---|---|---|---|
| 44 | GET | `/api/admin` | Admin | Health check and admin root status |
| 45 | GET | `/api/admin/products` | Admin | List products with pagination, search, category & stock filters |
| 46 | POST | `/api/admin/products` | Admin | Create single or variable product with full metadata |
| 47 | GET | `/api/admin/products/:id` | Admin | Get complete product for editing |
| 48 | PUT | `/api/admin/products/:id` | Admin | Update product, variants, and metadata tables |
| 49 | DELETE | `/api/admin/products/:id` | Admin | Delete product (cascades variants, invalidates cache) |
| 50 | DELETE | `/api/admin/products/bulk` | Admin | Bulk delete multiple products by IDs |
| 51 | POST | `/api/admin/products/seed/catalog`| Admin | Seed initial catalog items |
| 52 | GET | `/api/admin/products/:productId/variants` | Admin | List all variants for a product |
| 53 | POST | `/api/admin/products/:productId/variants` | Admin | Add variant to product |
| 54 | PUT | `/api/admin/products/:productId/variants` | Admin | Replace all variants of product |
| 55 | PUT | `/api/admin/products/:productId/variants/:variantId` | Admin | Update single variant |
| 56 | DELETE | `/api/admin/products/:productId/variants/:variantId` | Admin | Delete single variant |
| 57 | GET | `/api/admin/categories` | Admin | List categories with children |
| 58 | GET | `/api/admin/categories/:id` | Admin | Get single category |
| 59 | POST | `/api/admin/categories` | Admin | Create category (auto-generates slug) |
| 60 | PUT | `/api/admin/categories/:id` | Admin | Update category |
| 61 | DELETE | `/api/admin/categories/:id` | Admin | Delete category (safely reassigns children to null) |
| 62 | GET | `/api/admin/brands` | Admin | List all brands |
| 63 | POST | `/api/admin/brands` | Admin | Create brand |
| 64 | PUT | `/api/admin/brands/:id` | Admin | Update brand |
| 65 | DELETE | `/api/admin/brands/:id` | Admin | Delete brand |
| 66 | GET | `/api/admin/variables` | Admin | List variable attributes (Color, Size, etc.) and values |
| 67 | POST | `/api/admin/variables` | Admin | Create variable attribute |
| 68 | PUT | `/api/admin/variables/:id` | Admin | Update variable attribute and its values |
| 69 | DELETE | `/api/admin/variables/:id` | Admin | Delete variable attribute |
| 70 | GET | `/api/admin/orders` | Admin | List orders with filters (status, payment, date) |
| 71 | GET | `/api/admin/orders/export` | Admin | Export orders to CSV/JSON |
| 72 | GET | `/api/admin/orders/:id` | Admin | Get single order detail for admin inspection |
| 73 | PATCH | `/api/admin/orders/:id/status` | Admin | Update order status & append to timeline |
| 74 | PATCH | `/api/admin/orders/:id/payment-status` | Admin | Update payment status (Paid, Failed, Refunded) |
| 75 | POST | `/api/admin/orders/:id/notes` | Admin | Add internal admin note to order |
| 76 | POST | `/api/admin/orders/:id/shipment` | Admin | Add tracking number, carrier & shipment info |
| 77 | POST | `/api/admin/orders/:id/cod` | Admin | Mark COD order as paid |
| 78 | POST | `/api/admin/orders/:id/refund` | Admin | Process order refund |
| 79 | GET | `/api/admin/users` | Admin | List customer & admin accounts with pagination |
| 80 | POST | `/api/admin/users` | Admin | Create new user / admin account |
| 81 | GET | `/api/admin/users/:id` | Admin | Get detailed user info, orders history, address list |
| 82 | PATCH | `/api/admin/users/:id/status` | Admin | Toggle user status (active / suspended) |
| 83 | PATCH | `/api/admin/users/:id/role` | Super Admin | Change user role (customer, admin, super_admin) |
| 84 | DELETE | `/api/admin/users/:id` | Super Admin | Delete user account |
| 85 | POST | `/api/admin/upload` | Admin | Upload images to Cloudinary (returns secure_url) |
| 86 | GET | `/api/admin/cache/status` | Admin | Inspect Redis connection & latency |
| 87 | GET | `/api/admin/cache/metrics` | Admin | Get cache hit/miss counts and hit-rate percentage |
| 88 | GET | `/api/admin/cache/settings` | Admin | Get active TTL settings for product, listings, categories |
| 89 | PUT | `/api/admin/cache/settings` | Admin | Update TTL configurations dynamically |
| 90 | POST | `/api/admin/cache/clear-all` | Admin | Invalidate catalog version & wipe cached listings |
| 91 | POST | `/api/admin/cache/clear-product/:id` | Admin | Invalidate specific product cache key |
| 92 | GET | `/api/admin/cache/activity` | Admin | Paginated product-wise cache activity stream |

---

## 3. Middleware & Security Layer Inventory

1. **`authenticate`** (`middlewares/authenticate.js`):
   - Extracts Bearer token from `Authorization` header.
   - Verifies JWT HMAC-SHA256 signature and expiration.
   - Populates `req.user = { id, userId, email, role, isAdmin }`.
   - Returns standard error objects with `code: "TOKEN_MISSING"`, `code: "TOKEN_EXPIRED"`, `code: "TOKEN_INVALID"`.

2. **`requireAdmin`** (`middlewares/requireAdmin.js`):
   - Validates Bearer token if not already run.
   - Checks `user.isAdmin || user.role === 'admin' || user.role === 'super_admin'`.
   - Performs a real-time database query on `admin_users` table to guarantee revoked admins cannot execute admin APIs using an active token.

3. **`validateCsrfOrigin`** (`middlewares/validateCsrfOrigin.js`):
   - Protects cookie-dependent state-changing endpoints (`/logout`, `/refresh`).
   - Checks `Origin` or `Referer` against approved production domains (`mababa.store`, `*.mababa.store`) and verified project Vercel deployments.
   - Rejects unapproved origins with 403 Forbidden.

4. **`cors`** (`config/origins.js`):
   - Supports local development ports (`localhost:3000`, `localhost:3001`, `localhost:3002`, `localhost:3003`).
   - Supports production storefront and admin domains.
   - Supports preview subdomains via safe regex (`PROJECT_VERCEL_PREVIEW_REGEX`).
   - Enables `credentials: true`.

---

## 4. Background Services & External Integrations

1. **Upstash Redis**:
   - Connection via REST API / HTTP tokens or direct RESP.
   - Lua scripting for atomic OTP storage, 30s resend cooldown, and 5-attempt lockout.
   - Catalog versioning key `storefront:catalog:version`.
   - Circular activity event log with 500-event cap.

2. **Cloudinary**:
   - Cloud name, API key, API secret.
   - Used for product images (`routes/admin/upload`) and profile avatars (`routes/profile`).

3. **Email SMTP (Nodemailer)**:
   - Configured with Mailgun / Gmail SMTP (`SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASS`).
   - Formatted HTML templates for login OTP and password reset OTP.

4. **SMS Gateway (2Factor)**:
   - REST API dispatch via `https://2factor.in/API/V1/{API_KEY}/SMS/{MOBILE}/{OTP}/AUTOGEN`.

5. **Razorpay SDK**:
   - `razorpay.orders.create` for order creation.
   - HMAC-SHA256 signature verification.

