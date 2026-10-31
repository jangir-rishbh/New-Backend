# Ma Baba Cloth Store — API Compatibility Matrix

This document maps all existing Express.js routes to their corresponding Django REST Framework (DRF) views, serializers, URL patterns, authentication classes, and database models.

---

## 1. Authentication & Session Management (`/api/auth`)

| # | Express Route | HTTP Method | DRF URL Pattern | View / ViewSet | Auth / Permission | Status |
|---|---|---|---|---|---|---|
| 1 | `/api/auth/signup` | POST | `api/auth/signup/` | `SignupView` | AllowAny | Planned |
| 2 | `/api/auth/login` | POST | `api/auth/login/` | `LoginView` | AllowAny | Planned |
| 3 | `/api/auth/login/verify-otp` | POST | `api/auth/login/verify-otp/` | `LoginVerifyOtpView` | AllowAny | Planned |
| 4 | `/api/auth/login/send-verify-otp` | POST | `api/auth/login/send-verify-otp/` | `LoginSendVerifyOtpView` | AllowAny | Planned |
| 5 | `/api/auth/login/verify-email` | POST | `api/auth/login/verify-email/` | `LoginVerifyEmailView` | AllowAny | Planned |
| 6 | `/api/auth/login/send-email-otp` | POST | `api/auth/login/send-email-otp/` | `LoginSendEmailOtpView` | AllowAny | Planned |
| 7 | `/api/auth/login/send-mobile-otp` | POST | `api/auth/login/send-mobile-otp/` | `LoginSendMobileOtpView` | AllowAny | Planned |
| 8 | `/api/auth/logout` | POST | `api/auth/logout/` | `LogoutView` | CSRFOriginValidation | Planned |
| 9 | `/api/auth/refresh` | POST | `api/auth/refresh/` | `RefreshTokenView` | CSRFOriginValidation | Planned |
| 10 | `/api/auth/check-admin` | GET | `api/auth/check-admin/` | `CheckAdminView` | JWTAuthentication | Planned |
| 11 | `/api/auth/check-email` | POST | `api/auth/check-email/` | `CheckEmailView` | AllowAny | Planned |
| 12 | `/api/auth/send-otp` | POST | `api/auth/send-otp/` | `SendOtpView` | AllowAny | Planned |
| 13 | `/api/auth/verify-otp` | POST | `api/auth/verify-otp/` | `VerifyOtpView` | AllowAny | Planned |
| 14 | `/api/auth/send-reset-otp` | POST | `api/auth/send-reset-otp/` | `SendResetOtpView` | AllowAny | Planned |
| 15 | `/api/auth/verify-reset-otp` | POST | `api/auth/verify-reset-otp/` | `VerifyResetOtpView` | AllowAny | Planned |
| 16 | `/api/auth/reset-password` | POST | `api/auth/reset-password/` | `ResetPasswordView` | SingleUseTokenValidation | Planned |

---

## 2. Profile Management (`/api/auth/profile`)

| # | Express Route | HTTP Method | DRF URL Pattern | View / ViewSet | Auth / Permission | Status |
|---|---|---|---|---|---|---|
| 17 | `/api/auth/profile/:email` | GET | `api/auth/profile/<str:email>/` | `ProfileDetailView` | IsOwnerOrAdmin | Planned |
| 18 | `/api/auth/profile/:email` | PUT | `api/auth/profile/<str:email>/` | `ProfileUpdateView` | IsOwnerOrAdmin | Planned |
| 19 | `/api/auth/profile/:email/image` | POST | `api/auth/profile/<str:email>/image/` | `ProfileImageUploadView` | IsOwnerOrAdmin | Planned |
| 20 | `/api/auth/profile/:email/change-password` | POST | `api/auth/profile/<str:email>/change-password/` | `ProfileChangePasswordView` | IsOwnerOrAdmin | Planned |

---

## 3. Storefront Catalog (`/api/products` & `/api/categories`)

| # | Express Route | HTTP Method | DRF URL Pattern | View / ViewSet | Auth / Permission | Status |
|---|---|---|---|---|---|---|
| 21 | `/api/products` | GET | `api/products/` | `ProductListView` | AllowAny (Cached) | Planned |
| 22 | `/api/products/:id` | GET | `api/products/<int:pk>/` | `ProductDetailView` | AllowAny (Cached) | Planned |
| 23 | `/api/categories` | GET | `api/categories/` | `CategoryTreeListView` | AllowAny (Cached) | Planned |
| 24 | `/api/categories/:slug` | GET | `api/categories/<str:slug>/` | `CategoryDetailView` | AllowAny | Planned |

---

## 4. Cart & Wishlist (`/api/cart`, `/api/wishlist`)

| # | Express Route | HTTP Method | DRF URL Pattern | View / ViewSet | Auth / Permission | Status |
|---|---|---|---|---|---|---|
| 25 | `/api/cart/:userId` | GET | `api/cart/<int:user_id>/` | `CartListView` | IsOwnerOrAdmin | Planned |
| 26 | `/api/cart` | POST | `api/cart/` | `CartCreateView` | IsOwnerOrAdmin | Planned |
| 27 | `/api/cart/:id` | PUT | `api/cart/<int:pk>/` | `CartUpdateView` | IsOwnerOrAdmin | Planned |
| 28 | `/api/cart/:id` | DELETE | `api/cart/<int:pk>/` | `CartDeleteView` | IsOwnerOrAdmin | Planned |
| 29 | `/api/wishlist/:userId` | GET | `api/wishlist/<int:user_id>/` | `WishlistListView` | IsOwnerOrAdmin | Planned |
| 30 | `/api/wishlist` | POST | `api/wishlist/` | `WishlistCreateView` | IsOwnerOrAdmin | Planned |
| 31 | `/api/wishlist/:id` | DELETE | `api/wishlist/<int:pk>/` | `WishlistDeleteView` | IsOwnerOrAdmin | Planned |

---

## 5. Addresses (`/api/addresses`)

| # | Express Route | HTTP Method | DRF URL Pattern | View / ViewSet | Auth / Permission | Status |
|---|---|---|---|---|---|---|
| 32 | `/api/addresses` / `/:userId` | GET | `api/addresses/` | `AddressListView` | IsOwnerOrAdmin | Planned |
| 33 | `/api/addresses` | POST | `api/addresses/` | `AddressCreateView` | IsOwnerOrAdmin | Planned |
| 34 | `/api/addresses/:id` | PUT | `api/addresses/<int:pk>/` | `AddressUpdateView` | IsOwnerOrAdmin | Planned |
| 35 | `/api/addresses/:id` | DELETE | `api/addresses/<int:pk>/` | `AddressDeleteView` | IsOwnerOrAdmin | Planned |
| 36 | `/api/addresses/:id/default` | PATCH | `api/addresses/<int:pk>/default/` | `AddressSetDefaultView` | IsOwnerOrAdmin | Planned |

---

## 6. Orders & Checkout (`/api/orders`, `/api/payment`)

| # | Express Route | HTTP Method | DRF URL Pattern | View / ViewSet | Auth / Permission | Status |
|---|---|---|---|---|---|---|
| 37 | `/api/orders` | POST | `api/orders/` | `OrderCreateView` | IsAuthenticated | Planned |
| 38 | `/api/orders/my-orders` | GET | `api/orders/my-orders/` | `MyOrdersListView` | IsAuthenticated | Planned |
| 39 | `/api/orders/:id` | GET | `api/orders/<str:order_id>/` | `OrderDetailView` | IsOwnerOrAdmin | Planned |
| 40 | `/api/orders/:id/cancel` | POST | `api/orders/<str:order_id>/cancel/` | `OrderCancelView` | IsOwnerOrAdmin | Planned |
| 41 | `/api/orders/:id/return` | POST | `api/orders/<str:order_id>/return/` | `OrderReturnView` | IsOwnerOrAdmin | Planned |
| 42 | `/api/payment/create-order` | POST | `api/payment/create-order/` | `RazorpayCreateOrderView` | IsAuthenticated | Planned |
| 43 | `/api/payment/verify` | POST | `api/payment/verify/` | `RazorpayVerifyView` | IsAuthenticated | Planned |

---

## 7. Administrative APIs (`/api/admin`)

| # | Express Route | HTTP Method | DRF URL Pattern | View / ViewSet | Auth / Permission | Status |
|---|---|---|---|---|---|---|
| 44 | `/api/admin` | GET | `api/admin/` | `AdminRootView` | IsAdminUserStrict | Planned |
| 45 | `/api/admin/products` | GET | `api/admin/products/` | `AdminProductListView` | IsAdminUserStrict | Planned |
| 46 | `/api/admin/products` | POST | `api/admin/products/` | `AdminProductCreateView` | IsAdminUserStrict | Planned |
| 47 | `/api/admin/products/:id` | GET | `api/admin/products/<int:pk>/` | `AdminProductDetailView` | IsAdminUserStrict | Planned |
| 48 | `/api/admin/products/:id` | PUT | `api/admin/products/<int:pk>/` | `AdminProductUpdateView` | IsAdminUserStrict | Planned |
| 49 | `/api/admin/products/:id` | DELETE | `api/admin/products/<int:pk>/` | `AdminProductDeleteView` | IsAdminUserStrict | Planned |
| 50 | `/api/admin/products/bulk` | DELETE | `api/admin/products/bulk/` | `AdminProductBulkDeleteView` | IsAdminUserStrict | Planned |
| 51 | `/api/admin/products/seed/catalog`| POST | `api/admin/products/seed/catalog/` | `AdminProductSeedCatalogView` | IsAdminUserStrict | Planned |
| 52 | `/api/admin/products/:id/variants` | GET | `api/admin/products/<int:product_id>/variants/` | `AdminVariantListView` | IsAdminUserStrict | Planned |
| 53 | `/api/admin/products/:id/variants` | POST | `api/admin/products/<int:product_id>/variants/` | `AdminVariantCreateView` | IsAdminUserStrict | Planned |
| 54 | `/api/admin/products/:id/variants` | PUT | `api/admin/products/<int:product_id>/variants/` | `AdminVariantReplaceView` | IsAdminUserStrict | Planned |
| 55 | `/api/admin/products/:id/variants/:vId`| PUT | `api/admin/products/<int:product_id>/variants/<int:variant_id>/` | `AdminVariantUpdateView` | IsAdminUserStrict | Planned |
| 56 | `/api/admin/products/:id/variants/:vId`| DELETE | `api/admin/products/<int:product_id>/variants/<int:variant_id>/` | `AdminVariantDeleteView` | IsAdminUserStrict | Planned |
| 57 | `/api/admin/categories` | GET | `api/admin/categories/` | `AdminCategoryListView` | IsAdminUserStrict | Planned |
| 58 | `/api/admin/categories/:id` | GET | `api/admin/categories/<int:pk>/` | `AdminCategoryDetailView` | IsAdminUserStrict | Planned |
| 59 | `/api/admin/categories` | POST | `api/admin/categories/` | `AdminCategoryCreateView` | IsAdminUserStrict | Planned |
| 60 | `/api/admin/categories/:id` | PUT | `api/admin/categories/<int:pk>/` | `AdminCategoryUpdateView` | IsAdminUserStrict | Planned |
| 61 | `/api/admin/categories/:id` | DELETE | `api/admin/categories/<int:pk>/` | `AdminCategoryDeleteView` | IsAdminUserStrict | Planned |
| 62 | `/api/admin/brands` | GET | `api/admin/brands/` | `AdminBrandListView` | IsAdminUserStrict | Planned |
| 63 | `/api/admin/brands` | POST | `api/admin/brands/` | `AdminBrandCreateView` | IsAdminUserStrict | Planned |
| 64 | `/api/admin/brands/:id` | PUT | `api/admin/brands/<int:pk>/` | `AdminBrandUpdateView` | IsAdminUserStrict | Planned |
| 65 | `/api/admin/brands/:id` | DELETE | `api/admin/brands/<int:pk>/` | `AdminBrandDeleteView` | IsAdminUserStrict | Planned |
| 66 | `/api/admin/variables` | GET | `api/admin/variables/` | `AdminVariableListView` | IsAdminUserStrict | Planned |
| 67 | `/api/admin/variables` | POST | `api/admin/variables/` | `AdminVariableCreateView` | IsAdminUserStrict | Planned |
| 68 | `/api/admin/variables/:id` | PUT | `api/admin/variables/<int:pk>/` | `AdminVariableUpdateView` | IsAdminUserStrict | Planned |
| 69 | `/api/admin/variables/:id` | DELETE | `api/admin/variables/<int:pk>/` | `AdminVariableDeleteView` | IsAdminUserStrict | Planned |
| 70 | `/api/admin/orders` | GET | `api/admin/orders/` | `AdminOrderListView` | IsAdminUserStrict | Planned |
| 71 | `/api/admin/orders/export` | GET | `api/admin/orders/export/` | `AdminOrderExportView` | IsAdminUserStrict | Planned |
| 72 | `/api/admin/orders/:id` | GET | `api/admin/orders/<str:order_id>/` | `AdminOrderDetailView` | IsAdminUserStrict | Planned |
| 73 | `/api/admin/orders/:id/status` | PATCH | `api/admin/orders/<str:order_id>/status/` | `AdminOrderStatusUpdateView` | IsAdminUserStrict | Planned |
| 74 | `/api/admin/orders/:id/payment-status` | PATCH | `api/admin/orders/<str:order_id>/payment-status/` | `AdminOrderPaymentStatusUpdateView` | IsAdminUserStrict | Planned |
| 75 | `/api/admin/orders/:id/notes` | POST | `api/admin/orders/<str:order_id>/notes/` | `AdminOrderNoteAddView` | IsAdminUserStrict | Planned |
| 76 | `/api/admin/orders/:id/shipment` | POST | `api/admin/orders/<str:order_id>/shipment/` | `AdminOrderShipmentAddView` | IsAdminUserStrict | Planned |
| 77 | `/api/admin/orders/:id/cod` | POST | `api/admin/orders/<str:order_id>/cod/` | `AdminOrderMarkCodPaidView` | IsAdminUserStrict | Planned |
| 78 | `/api/admin/orders/:id/refund` | POST | `api/admin/orders/<str:order_id>/refund/` | `AdminOrderProcessRefundView` | IsAdminUserStrict | Planned |
| 79 | `/api/admin/users` | GET | `api/admin/users/` | `AdminUserListView` | IsAdminUserStrict | Planned |
| 80 | `/api/admin/users` | POST | `api/admin/users/` | `AdminUserCreateView` | IsAdminUserStrict | Planned |
| 81 | `/api/admin/users/:id` | GET | `api/admin/users/<int:pk>/` | `AdminUserDetailView` | IsAdminUserStrict | Planned |
| 82 | `/api/admin/users/:id/status` | PATCH | `api/admin/users/<int:pk>/status/` | `AdminUserStatusUpdateView` | IsAdminUserStrict | Planned |
| 83 | `/api/admin/users/:id/role` | PATCH | `api/admin/users/<int:pk>/role/` | `AdminUserRoleUpdateView` | IsSuperAdminStrict | Planned |
| 84 | `/api/admin/users/:id` | DELETE | `api/admin/users/<int:pk>/` | `AdminUserDeleteView` | IsSuperAdminStrict | Planned |
| 85 | `/api/admin/upload` | POST | `api/admin/upload/` | `AdminUploadImageView` | IsAdminUserStrict | Planned |
| 86 | `/api/admin/cache/status` | GET | `api/admin/cache/status/` | `AdminCacheStatusView` | IsAdminUserStrict | Planned |
| 87 | `/api/admin/cache/metrics` | GET | `api/admin/cache/metrics/` | `AdminCacheMetricsView` | IsAdminUserStrict | Planned |
| 88 | `/api/admin/cache/settings` | GET | `api/admin/cache/settings/` | `AdminCacheSettingsView` | IsAdminUserStrict | Planned |
| 89 | `/api/admin/cache/settings` | PUT | `api/admin/cache/settings/` | `AdminCacheSettingsUpdateView` | IsAdminUserStrict | Planned |
| 90 | `/api/admin/cache/clear-all` | POST | `api/admin/cache/clear-all/` | `AdminCacheClearAllView` | IsAdminUserStrict | Planned |
| 91 | `/api/admin/cache/clear-product/:id` | POST | `api/admin/cache/clear-product/<int:pk>/` | `AdminCacheClearProductView` | IsAdminUserStrict | Planned |
| 92 | `/api/admin/cache/activity` | GET | `api/admin/cache/activity/` | `AdminCacheActivityView` | IsAdminUserStrict | Planned |

---

## 8. Trailing Slash Compatibility Rule
Express routes accept bare URLs (e.g. `/api/products` or `/api/products/`). Django's standard setting `APPEND_SLASH = True` ensures seamless compatibility with existing frontend calls regardless of trailing slashes.

