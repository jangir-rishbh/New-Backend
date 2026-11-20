# 📚 Architecture & Engineering Plans Directory

All engineering plans, migration blueprints, security audits, and system architecture documents are organized by domain.

---

## 📂 Domain Structure

### 1. [`admin/`](./admin)
Admin Panel frontend UI, performance stutter diagnosis, and admin endpoints.
- `ADMIN_LOGIN_AND_OTP_REDESIGN_PLAN.MD` — Clean enterprise admin login & 3+3 Stripe-style OTP redesign.
- `ADMIN_PANEL_STUTTER_AND_LOGIN_PERFORMANCE_OPTIMIZATION_PLAN.MD` — Admin panel framerate stutter & Next.js cache optimization.
- `ADMIN_ROUTES_MODULAR_REFACTORING_PLAN.MD` — Django admin API route decomposition.

### 2. [`auth_and_security/`](./auth_and_security)
Authentication, authorization, token lifecycle, and session security.
- `ADMIN_CUSTOMER_AUTH_SESSION_ARCHITECTURE.MD` — Dual-session isolation between storefront customers and administrators.
- `AUTHENTICATION_MIGRATION_PLAN.md` — Express to Django authentication migration specifications.
- `AUTH_PRODUCTION_HARDENING_PLAN.MD` — Rate limiting, secure cookies, and password hashing hardening.
- `AUTH_SECURITY_IMPLEMENTATION_PLAN.MD` — Defense-in-depth token validation and verification layers.
- `AUTH_TOKEN_LIFECYCLE_AND_EXPIRY_PLAN.MD` — Access/refresh token lifecycle and rotation mechanics.
- `OTP_VERIFICATION_SYSTEM_ARCHITECTURE.MD` — Email OTP generation, throttling, and verification architecture.
- `TOKEN_MANAGEMENT_ARCHITECTURE_PLAN.MD` — Token blacklist, Redis session storage, and invalidation rules.

### 3. [`database/`](./database)
Database schemas, migrations, dual-database syncing, and ORM mapping.
- `DATABASE_CONSOLIDATION_AND_DENORMALIZATION_PLAN.md` — Relational schema denormalization & query performance plan.
- `DATABASE_OPTIMIZATION_AND_SECURITY_HARDENING_PLAN.MD` — DB connection pooling, indexing, and SQL injection defenses.
- `DATABASE_SCHEMA_MAPPING.md` — Field-by-field mapping between legacy Express schema and Django ORM models.
- `DJANGO_SQLITE_DATABASE_PLAN.MD` — Local development SQLite setup and synchronization.
- `DUAL_DATABASE_PLAN.md` — Local SQLite development and production Supabase PostgreSQL dual-engine architecture.
- `ORM_MODELS_ARCHITECTURE_AND_COVERAGE_REPORT.MD` — Comprehensive ORM model definition report.
- `PRODUCTION_DATABASE_FIX_PLAN.MD` — Production DB migration fixes and deployment steps.
- `PRODUCTION_DATABASE_SCHEMA_MISMATCH_AND_FIX_PLAN.MD` — Supabase production schema drift resolution.

### 4. [`caching_and_performance/`](./caching_and_performance)
Redis caching, CDN/cache control headers, and latency optimization.
- `CACHE_AUDIT_ANALYSIS_AND_UPGRADE_PLAN.MD` — Comprehensive Redis cache audit and TTL invalidation plan.
- `CACHE_MANAGEMENT_ARCHITECTURE_PLAN.MD` — Multi-tier cache synchronization architecture.
- `FRONTEND_CACHE_CONTROL_ARCHITECTURE.MD` — Next.js ISR, SWR, and browser cache header policies.
- `PRODUCTION_PERFORMANCE_AUDIT_AND_OPTIMIZATION_PLAN.MD` — Server latency analysis and catalog response benchmarking.
- `REDIS_MIGRATION_PLAN.md` — Express Redis client to Django django-redis migration plan.

### 5. [`products_and_categories/`](./products_and_categories)
Product catalog, categorization, variants, and storefront visibility.
- `THREE_TIER_CATEGORY_STORAGE_AND_SAVE_FLOW.MD` — SQLite `categories` table schema, Adjacency List pattern, and Level 3 category lifecycle from UI to DB.
- `SINGLE_VS_VARIABLE_PRODUCT_FLOW_PLAN.MD` — Single vs. Variable Product choice architecture, color-wise fashion photo galleries, variant matrix, and progressive flows.
- `PRODUCT_ADD_PROGRESSIVE_ONBOARDING_WIZARD_PLAN.MD` — 3-Step progressive wizard: Step 1 (Category Selection) ➔ Step 2 (Photo Studio) ➔ Step 3 (Product Detail Desk).
- `THREE_LEVEL_CATEGORY_SYSTEM_ARCHITECTURE_AND_PLAN.MD` — Full 3-tier category hierarchy (Men > Topwear > T-Shirts), recursive tree serialization & cascading Add Product selector.
- `PRODUCT_ADD_SECTION_ARCHITECTURE_AND_UI_PLAN.MD` — Full Add Product field inventory, data flow, and Flipkart/Meesho UX redesign plan.
- `CATEGORY_FEATURE_PLAN.md` — Category hierarchy, subcategories, and admin category management.
- `HIGH_PERFORMANCE_PRODUCT_LOADING_PLAN.MD` — Progressive product image and metadata loading.
- `PRODUCT_CLICK_DETAIL_LATENCY_AUDIT.md` — Product detail page TTFB and round-trip optimization.
- `PRODUCT_VISIBILITY_STOREFRONT_VS_ADMIN_PLAN.MD` — Active/draft product visibility security guardrails.
- `SUPABASE_PRODUCT_FETCH_AND_PERFORMANCE_PLAN.md` — High-efficiency Supabase query plan for products.

### 6. [`orders_and_cart/`](./orders_and_cart)
Customer order tracking, cart operations, and optimistic updates.
- `CART_WISHLIST_ISR_ADMIN_SECURITY_PLAN.MD` — Storefront cart/wishlist ISR cache isolation and optimistic UI.
- `CUSTOMER_ORDERS_PLAN.md` — Customer storefront order history and order tracking upgrades.
- `ORDERS_FEATURE_PLAN.MD` — Admin order management, invoice generation, and status flow.

### 7. [`users/`](./users)
Customer profiles, addresses, and user management.
- `USER_MANAGEMENT_PLAN.md` — Customer profile editing, address book, and user management workflows.

### 8. [`migration_and_deployment/`](./migration_and_deployment)
Express-to-Django migration, deployment checklists, and project cleanup.
- `API_COMPATIBILITY_MATRIX.md` — 100% endpoint parity check between Express and Django.
- `DJANGO_BACKEND_MIGRATION_PLAN.MD` — Master roadmap for porting endpoints and services.
- `MIGRATION_INVENTORY.md` — Complete inventory of routes, middleware, and database tables.
- `MIGRATION_MASTER_PLAN.md` — Phased migration strategy, cutover plan, and rollback criteria.
- `MIGRATION_RISKS.md` — Risk assessment, failure modes, and mitigation tactics.
- `MODEL_MODULARIZATION_AND_SECURITY_AUDIT_PLAN.MD` — Decomposing models into route folders with DB facade.
- `PRODUCTION_DEPLOYMENT_CHECKLIST.md` — Pre-flight deployment checklist for production launch.
- `REMOVE_TEST_FILES_PLAN.md` — Test files removal and repository cleanup protocol.
- `SWAGGER_UI_IMPLEMENTATION_PLAN.MD` — Interactive API documentation setup.
- `THREE_PROJECT_PRODUCTION_AUDIT.md` — Full-stack readiness audit across Frontend, Admin, and Backend.
