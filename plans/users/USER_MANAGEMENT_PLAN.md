# 👥 User & Customer Management System Comparison & Implementation Plan

> **Strict Boundary Constraint**: The `E:\E Commerce` project is strictly a **Read-Only Reference** and will **NEVER** be modified or edited. All changes will strictly take place in `E:\backend` (API & Database) and `E:\admin\admin` (Admin Frontend Panel).

---

## 1. Executive Summary

A comprehensive audit was conducted comparing the **Customer & User Management System** in `E:\E Commerce` (`/admin/customers` and `/admin/customers/[id]`) with our active project (`E:\admin\admin/src/app/(panel)/users` and `E:\backend/routes/admin/users`).

While our active project has a basic paginated user table and a personal profile view, it **lacks critical e-commerce customer administration features**:
1. **No Account Status / Suspension**: Cannot suspend or ban abusive/fraudulent users or revoke active sessions.
2. **No Role Management**: Cannot view or promote/demote users between Customer and Admin.
3. **No Lifetime Value (LTV)**: Does not calculate total revenue generated per customer from paid orders.
4. **Incomplete Detail View**:
   - Customer detail page **does NOT display their order history table** (admin has to navigate away to the Orders page).
   - Only displays 1 default address, ignoring all other saved delivery addresses.
5. **No Administrative Security Controls**: Missing self-protection safeguards and super-admin protection.

This document details the feature comparison and provides an actionable implementation blueprint.

---

## 2. Feature Comparison Matrix

| Feature / Capability | Reference Project (`E Commerce`) | Our Current Project (`admin` + `backend`) | Status / Action Needed |
| :--- | :--- | :--- | :--- |
| **Account Status** | `status` enum (`ACTIVE`, `SUSPENDED`, `PENDING`) | Missing (Only has boolean `email_verified`) | ❌ **Missing**: Add `status` column to `profiles` |
| **Role Management** | Direct role (`CUSTOMER`, `ADMIN`, `SUPER_ADMIN`) | Separate `admin_users` table without profile role | ❌ **Missing**: Unify role access on `profiles` |
| **Lifetime Value (LTV)** | Live sum of paid orders (`₹12,499 (3 paid)`) | Only counts total raw orders | ❌ **Missing**: Compute `lifetime_value` from paid orders |
| **Status Filter** | Filter by `All`, `Active`, `Suspended` | None | ❌ **Missing**: Add status filter dropdown |
| **Role Filter** | Filter by `All`, `Customer`, `Admin` | None | ❌ **Missing**: Add role filter dropdown |
| **Search Capabilities** | Searches Name, Email, AND Phone number | Searches only Name and Email | ⚠️ **Incomplete**: Add Phone number matching |
| **Recent Order History** | Interactive table of 20 most recent orders in detail view | **None** (Only displays single stat number `totalOrders`) | ❌ **Missing**: Embed order history table in customer detail view |
| **All Saved Addresses** | Displays complete grid of all saved delivery addresses | Only displays single default address (`maybeSingle`) | ❌ **Missing**: Return and display all saved addresses |
| **Account Suspension API** | `PATCH` endpoint to suspend/reactivate with session revoke | None | ❌ **Missing**: Add `PATCH /api/admin/users/:id/status` |
| **Role Update API** | `PATCH` endpoint to update role | None | ❌ **Missing**: Add `PATCH /api/admin/users/:id/role` |
| **Self-Action Guard** | Prevents admin from suspending or demoting self | None | ❌ **Missing**: Add session user comparison guard |
| **Super Admin Guard** | Protected account warning (super admin cannot be suspended) | None | ❌ **Missing**: Protect `admin@mababa.store` / super admin |
| **Last Sign-In Timestamp** | Tracks and displays `last_login_at` | None | ❌ **Missing**: Add `last_login_at` in `profiles` |
| **Destructive Delete Safety** | Soft suspension preferred; hard delete guarded | Hard deletes all customer orders and financial records | ⚠️ **Unsafe**: Add suspension alternative & protect order history |

---

## 3. Detailed Feature Breakdown & Gaps

### 3.1 Database & Schema Gaps (`E:\backend\db`)
In `schema.sqlite.js` and `schema.js`:
- `profiles` currently has:
  ```javascript
  // Current:
  id, full_name, email, password_hash, phone, email_verified, created_at
  ```
- **Fields to Add**:
  - `status`: Text default `'active'` (`'active'` | `'suspended'`)
  - `role`: Text default `'customer'` (`'customer'` | `'admin'` | `'super_admin'`)
  - `last_login_at`: Timestamp / text recording the last successful login date & time.

### 3.2 Backend REST API Gaps (`E:\backend\routes\admin\users/`)
1. **`getUsers.js`**:
   - Query `orders` with `payment_status = 'Completed'` / `'Paid'` to compute `lifetime_value` for each customer.
   - Support query parameters: `status` (`all` | `active` | `suspended`), `role` (`all` | `customer` | `admin`), and expand `search` to check `phone`.
2. **`getUserDetail.js`**:
   - Return `orders`: Array of recent 20 orders (`id`, `total_amount`, `order_status`, `payment_status`, `created_at`, `payment_method`).
   - Return `addresses`: Array of **all** saved addresses for this user (with `is_default` flag), not just the default address.
   - Return `status`, `role`, and `last_login_at`.
3. **New: `updateUserStatus.js` (`PATCH /api/admin/users/:id/status`)**:
   - Accepts `{ status: 'active' | 'suspended' }`.
   - Security Checks:
     - Cannot suspend super admin (`admin@mababa.store` or `role = 'super_admin'`).
     - Cannot suspend logged-in admin (self).
4. **New: `updateUserRole.js` (`PATCH /api/admin/users/:id/role`)**:
   - Accepts `{ role: 'customer' | 'admin' }`.
   - Updates `profiles.role` and synchronizes with `admin_users` table.

### 3.3 Admin Frontend Gaps (`E:\admin\admin`)
1. **Customer List View (`src/app/(panel)/users/page.tsx`)**:
   - Add **Lifetime Value** column (`₹X,XXX (N paid)`).
   - Add **Role Badge** (`Admin` in purple, `Customer` in blue).
   - Add **Status Badge** (`Active` in green, `Suspended` in red).
   - Add Filter toolbar: Role filter, Status filter, Search with instant clear.
   - Add summary metrics row at the top: Total Customers, Active Accounts, Suspended Accounts, Total Customer Spend.
2. **Customer Detail View (`src/app/(panel)/users/[id]/page.tsx`)**:
   - Add **Lifetime Value**, **Total Orders**, and **Last Sign In** stat cards.
   - Add **Recent Order History Table** with clickable order links, dates, status badges, payment badges, and total amount.
   - Add **All Saved Addresses Grid** showing all home/office/other addresses with "Default" pill.
   - Add **Account Controls Card**:
     - Status toggle button: "Suspend Account" (red) / "Reactivate Account" (green).
     - Role selector dropdown: "Customer" / "Admin".
     - Self-account protection banner.

---

## 4. Step-by-Step Implementation Plan

### Phase 1: Database Schema Definition
- [ ] In `E:\backend\db\schema.sqlite.js`:
  - Add `status: text("status").default("active")`.
  - Add `role: text("role").default("customer")`.
  - Add `lastLoginAt: text("last_login_at")`.
- [ ] In `E:\backend\db\schema.js` (Supabase PostgreSQL):
  - Add `status: text("status").default("active")`.
  - Add `role: text("role").default("customer")`.
  - Add `lastLoginAt: timestamp("last_login_at", { withTimezone: true })`.
- [ ] Update `E:\backend\config\supabase\localClient.js` boolean/string column handlers.

### Phase 2: Seed Script & Supabase Cloud Migration
- [ ] Update `E:\backend\scripts\seed-dummy-data.js`:
  - Update `profiles` table creation with `status`, `role`, and `last_login_at`.
  - Set `Store Admin` (`admin@mababa.store`) with `role: 'super_admin'`, `status: 'active'`, `last_login_at: datetime('now')`.
  - Set demo customer profiles with `role: 'customer'`, `status: 'active'`.
  - Add 1 demo suspended customer to test suspension filter and UI badge.
  - Run `node scripts/seed-dummy-data.js` to refresh SQLite.
- [ ] Create `E:\backend\supabase\users-status-role-migration.sql` and run on Supabase Cloud via Pooler.

### Phase 3: Backend REST API Development
- [ ] Update `E:\backend\routes\admin\users\getUsers.js`:
  - Support `status`, `role`, and phone number searching.
  - Calculate `lifetime_value` (sum of paid orders) for each user.
  - Return `role` and `status` in the list payload.
- [ ] Update `E:\backend\routes\admin\users\getUserDetail.js`:
  - Fetch recent 20 orders for this customer from `orders` table.
  - Fetch **all** saved addresses from `addresses` table.
  - Return `role`, `status`, `lifetime_value`, `orders`, and `addresses`.
- [ ] Create `E:\backend\routes\admin\users\updateUserStatus.js`:
  - `PATCH /api/admin/users/:id/status`: updates status (`active` / `suspended`).
  - Guards against suspending super_admin or self.
- [ ] Create `E:\backend\routes\admin\users\updateUserRole.js`:
  - `PATCH /api/admin/users/:id/role`: updates role (`customer` / `admin`).
- [ ] Update `E:\backend\routes\auth\login.js`:
  - Update `last_login_at` timestamp upon successful sign in.
  - Reject login if `status === 'suspended'` ("Your account has been suspended. Please contact support.").
- [ ] Mount new routes in `E:\backend\routes\admin\users\index.js`.

### Phase 4: Admin Panel Customer List Redesign (`E:\admin\admin`)
- [ ] Update TypeScript types in `E:\admin\admin\src\types\user.ts`:
  - `UserListItem`, `UserDetail`, `UserRole`, `UserStatus`.
- [ ] Create API client functions in `E:\admin\admin\src\lib\api\users.ts`:
  - `fetchUsers(params)`
  - `fetchUserDetail(id)`
  - `updateUserStatus(id, status)`
  - `updateUserRole(id, role)`
- [ ] Redesign `E:\admin\admin\src\app/(panel)/users/page.tsx`:
  - Metric stat chips (Total Users, Active Customers, Suspended, Total Customer Revenue).
  - Search by Name, Email, or Phone.
  - Role Filter dropdown (`All Roles`, `Customer`, `Admin`).
  - Status Filter dropdown (`All Statuses`, `Active`, `Suspended`).
  - Table columns: Customer (Name + Email), Phone, Role Badge, Status Badge, Orders Count, Lifetime Value, Joined Date, Actions (View Profile, Suspend/Reactivate).

### Phase 5: Customer Detail Page Redesign (`E:\admin\admin`)
- [ ] Redesign `E:\admin\admin\src\app/(panel)/users/[id]/page.tsx`:
  - Summary cards: **Lifetime Value**, **Total Orders**, **Last Sign In**.
  - Left column:
    - **Recent Order History Table**: 20 most recent orders with link to `/orders/[id]`, Placed date, Order status badge, Payment status badge, Total amount.
    - **All Saved Addresses Grid**: shows all addresses with "Default" tag.
  - Right column:
    - **Personal Information Card**: Name, Email, Phone, Gender, DOB.
    - **Account Controls Card**:
      - Status toggle button (Suspend with confirmation dialog / Reactivate).
      - Role dropdown (Customer / Admin).
      - Self-protection banner.

### Phase 6: Verification & Quality Assurance
- [ ] Verify `npx tsc --noEmit` passes with 0 errors in `E:\admin\admin`.
- [ ] Verify API responses on `http://localhost:5000/api/admin/users` and `/api/admin/users/:id`.
- [ ] Verify that suspended user cannot log in.
- [ ] Verify that admin cannot suspend their own account or super_admin account.

---

## 5. Architectural Safeguards
1. **Never edit `E:\E Commerce`**: This folder remains pristine for user reference only.
2. **Backward Compatibility**: Existing authentication, checkout, and address endpoints continue working seamlessly without breaking changes.
3. **Data Integrity**: Financial orders are never hard-deleted when suspending a user; historical ledger data remains intact.

