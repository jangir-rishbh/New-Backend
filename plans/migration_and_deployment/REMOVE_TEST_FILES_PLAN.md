# 📋 Test Files Removal & Cleanup Plan

> **Scope Protection**: This plan strictly covers test files in `E:\backend` and temporary scratch testing files. The `E:\E Commerce` folder will **NOT** be touched under any circumstances.

---

## 🔍 Audit & Discovery: Identified Test Files

We performed a deep scan across `E:\backend`, `E:\admin\admin`, `E:\frontend`, and temporary workspace scratch directories.

### 1. Test Files in `E:\backend\scripts\` (To be Removed)
These are legacy standalone test scripts created during previous backend development phases:

| # | File Path | Purpose / Description |
|---|---|---|
| 1 | `E:\backend\scripts\test-cache-activity.js` | One-off script testing Redis cache hit/miss recording |
| 2 | `E:\backend\scripts\test-phase3-phase4.js` | Test runner script for Phase 3 & 4 backend milestones |
| 3 | `E:\backend\scripts\test-phase6-admin-cache.js` | Test script for Admin cache control endpoints |
| 4 | `E:\backend\scripts\test-productCache.js` | Test script verifying product catalog cache queries |
| 5 | `E:\backend\scripts\test-redis.js` | One-off connectivity test script for Upstash Redis |
| 6 | `E:\backend\scripts\testDetailsRoundtrip.js` | Test script for user details table queries |

---

### 2. Temporary Scratch Test Scripts (To be Removed)
These are temporary helper scripts created in the session scratch directory (`.gemini/antigravity/brain/.../scratch/`):

| # | File Name | Purpose |
|---|---|---|
| 1 | `test_address_save.js` | Temporary test script for testing POST `/api/addresses` |
| 2 | `test_admin_login.js` | Temporary test script for testing admin credentials & OTP |
| 3 | `test_live_server.js` | Temporary test script verifying Express live responses |
| 4 | `test_local_queries.js` | Temporary test script for SQLite query builder |
| 5 | `test_no_otp_login.js` | Temporary test script testing zero-OTP direct login |
| 6 | `verify_category_products.js` | Temporary test script verifying 10 products per category |
| 7 | `scan_test_files.js` | Scanner script used during this audit |
| 8 | `check_addresses_columns.js` | Temporary PRAGMA table inspector |
| 9 | `check_existing_admins.js` | Temporary SQLite admin inspector |
| 10 | `check_sqlite_tables.js` | Temporary table list inspector |
| 11 | `find_selects.js` | Temporary code parser script |
| 12 | `find_supabase_methods.js` | Temporary codebase scanner |
| 13 | `find_tables.js` | Temporary table scanner |
| 14 | `add_admin.js` | One-off setup helper |
| 15 | `apply_sqlite_fixes.js` | One-off SQLite schema fix script |
| 16 | `update_admin_api_types.js` | One-off type updater helper |
| 17 | `update_admin_login.js` | One-off login updater helper |
| 18 | `update_frontend_api_types.js` | One-off frontend type updater helper |
| 19 | `update_frontend_login.js` | One-off frontend login updater helper |

---

### 3. Files in `admin` & `frontend`
- **Result**: `0` custom test files found in `E:\admin\admin\src` or `E:\frontend\src`. (No `.test.ts`, `.spec.ts`, or test directories exist in the project sources).

---

## 🛡️ Protected Core Scripts (MUST NOT BE DELETED)

The following scripts in `E:\backend\scripts\` are **functional production/development utilities** required by `package.json` and must be kept:

| File / Folder | Why It Must Be Kept |
|---|---|
| `scripts/seed-dummy-data.js` | Powers `npm run db:seed:dummy` & `npm run db:seed:local` to reset/populate local SQLite |
| `scripts/sync-from-supabase.js` | Powers `npm run db:sync-from-supabase` to sync real data from Supabase Cloud |
| `scripts/fix-products-sequence/` | Powers `npm run fix:products-sequence` to fix product serial IDs in database |
| `scripts/make-admin/` | CLI utility to promote users to admin role |
| `scripts/list-profiles/` | CLI utility to list registered user profiles |
| `scripts/check-products/` | Catalog consistency helper |
| `scripts/run-migration/` | Database migration runner helper |
| `scripts/migrateSizes/` | Variant size migration helper |

---

## 🚀 Execution Steps

```mermaid
flowchart TD
    A["Step 1: User Approval"] --> B["Step 2: Delete 6 Test Files in backend/scripts/"]
    B --> C["Step 3: Clean 19 Scratch Test Files in scratch/"]
    D --> E["Step 5: Completion Report"]
    C --> D["Step 4: Verify Backend & Frontend Functionality"]
```

### Step 1: Remove Test Files from `backend/scripts/`
Run clean deletion of the 6 identified test files:
```powershell
Remove-Item -Path "E:\backend\scripts\test-cache-activity.js" -Force
Remove-Item -Path "E:\backend\scripts\test-phase3-phase4.js" -Force
Remove-Item -Path "E:\backend\scripts\test-phase6-admin-cache.js" -Force
Remove-Item -Path "E:\backend\scripts\test-productCache.js" -Force
Remove-Item -Path "E:\backend\scripts\test-redis.js" -Force
Remove-Item -Path "E:\backend\scripts\testDetailsRoundtrip.js" -Force
```

### Step 2: Clean Up Session Scratch Directory
Clear all 19 temporary `.js` scripts from:
`C:\Users\AJ\.gemini\antigravity\brain\eaa08f64-1f4e-45ca-b801-10abfcc45664\scratch\`

### Step 3: Verification Check
1. Run `git status` in `E:\backend` to confirm only the test files were removed.
2. Confirm `npm run dev` in `E:\backend` starts without any missing module errors.
3. Confirm `npm run db:seed:dummy` and `npm run db:push` still execute properly.
4. Confirm `E:\E Commerce` remains 100% untouched.

---

## 📌 Summary Checklist

- [ ] Delete 6 test files in `backend/scripts/`
- [ ] Delete 19 temporary test/debug scripts in `scratch/`
- [ ] Preserve core seed, sync, and sequence fixing scripts
- [ ] Verify zero impact on running application

