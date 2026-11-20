# 🔐 Ma Baba Cloth Store — Final Auth Security Architecture & Implementation Plan (v2.1)

**Target Repositories**:
- Backend: `E:\backend`
- Storefront Frontend: `E:\frontend`
- Admin Frontend: `E:\admin\admin`
- Reference Project: `E:\E Commerce` *(Strictly Read-Only)*

---

## 📑 Table of Contents
1. [Final Architectural Check & Mandatory Requirements](#1-final-architectural-check--mandatory-requirements)
   - [1.1 Removal of `admin@mababa.store` Login Bypass](#11-removal-of-adminmababastore-login-bypass)
   - [1.2 Concurrency-Safe Refresh Token Rotation (Race Condition & Reuse Protection)](#12-concurrency-safe-refresh-token-rotation)
   - [1.3 Serverless In-Memory OTP Limitation Notice](#13-serverless-in-memory-otp-limitation-notice)
   - [1.4 Verified JWT Identity & Resource Ownership Enforcement](#14-verified-jwt-identity--resource-ownership-enforcement)
2. [Cookie, CORS & CSRF Defense Architecture](#2-cookie-cors--csrf-defense-architecture)
3. [Required Environment Variables Specification](#3-required-environment-variables-specification)
4. [Dual-Database Migration Strategy (Zero Data Loss)](#4-dual-database-migration-strategy-zero-data-loss)
5. [Step-by-Step Implementation Phases & Execution Order](#5-step-by-step-implementation-phases--execution-order)
6. [Test Plan & Verification Scenarios](#6-test-plan--verification-scenarios)

---

## 1. Final Architectural Check & Mandatory Requirements

### 1.1 Removal of `admin@mababa.store` Login Bypass
- **Assessment of Current Code**:
  In [`backend/routes/auth/login.js`](file:///E:/backend/routes/auth/login.js#L105-L133), if `email === "admin@mababa.store"`, the backend currently bypasses the 2-step verification (OTP) and issues an immediate session.
- **Resolution**:
  - The hardcoded bypass block in `login.js` will be **COMPLETELY REMOVED**.
  - All accounts, including `admin@mababa.store`, must provide valid credentials (`bcrypt.compare`) AND successfully verify their 2-step verification OTP (Email or SMS) before any token or session is created.
  - The admin UI in [`admin/src/app/login/page.tsx`](file:///E:/admin/admin/src/app/login/page.tsx#L147-L152) already contains complete UI support for the OTP step (`setStep("choose-method")` -> `setStep("login-otp")` -> `verifyAndEnter`). Removing the bypass harmonizes the admin login with standard secure 2FA without breaking the user experience.

---

### 1.2 Concurrency-Safe Refresh Token Rotation
When multiple client requests simultaneously receive a `401 Unauthorized` (e.g., several UI components fetching data when an access token expires), concurrent calls to `/api/auth/refresh` can create a race condition.

```mermaid
sequenceDiagram
    autonumber
    actor Browser as Browser (Multiple Tabs / Components)
    participant Mutex as Frontend Refresh Mutex
    participant API as Backend (/api/auth/refresh)
    participant DB as Database (refresh_tokens)

    Note over Browser,Mutex: Layer 1: Frontend Single-Flight Mutex
    Browser->>Mutex: Component 1 & 2 hit 401 simultaneously
    Mutex->>Mutex: Lock mutex: Component 1 triggers refresh; Component 2 queues
    Mutex->>API: POST /api/auth/refresh (Cookie: Token_A)
    
    Note over API,DB: Layer 2: Backend 30s Grace Period & Reuse Detection
    API->>DB: Check Token_A
    alt Token_A is active
        API->>DB: Revoke Token_A (revoked_at = NOW()), link replaced_by = Token_B
        API->>DB: Create Token_B
        API-->>Mutex: Set-Cookie: Token_B + new Access Token
    else Token_A was revoked < 30 seconds ago (Concurrent in-flight race)
        API->>DB: Read replaced_by session (Token_B)
        API-->>Mutex: Re-issue active token without triggering mass logout!
    else Token_A was revoked > 30 seconds ago (Malicious Replay Attack!)
        API->>DB: REPLAY DETECTED: Revoke ALL sessions for this user!
        API-->>Mutex: 401 Unauthorized
    end
    Mutex-->>Browser: Resolve queued Component 1 & 2 requests with fresh token
```

#### Two-Layer Protection Strategy:
1. **Layer 1 — Frontend Refresh Mutex (Single-Flight)**:
   In `frontend/src/lib/api/index.ts` and `admin/src/lib/api/index.ts`, a module-level mutex promise (`refreshPromise`) ensures that when multiple requests encounter a 401, only **one single** network request is sent to `/api/auth/refresh`. All other requests subscribe to this promise and await its completion.
2. **Layer 2 — Backend 30-Second Rotation Grace Window**:
   In `backend/utils/refreshToken.js`, when a token is rotated, we record:
   - `revoked_at = NOW()`
   - `replaced_by_hash = newHash`
   If an incoming request presents a token whose `revoked_at` is **within 30 seconds** of current time, the backend treats it as a benign concurrent in-flight race condition (e.g. from another browser tab) rather than an attack. It safely returns the current valid session.
   If a token is presented whose `revoked_at` is **older than 30 seconds**, the backend treats it as a malicious replay attack and **revokes all active sessions** for that user.

---

### 1.3 Serverless In-Memory OTP Limitation Notice
- **Current Architecture**: OTP storage in [`backend/utils/otp/index.js`](file:///E:/backend/utils/otp/index.js) uses a local in-memory JavaScript `Map` (`otpStore`).
- **Limitation**:
  In serverless environments (such as Vercel AWS Lambda functions), memory is not shared across isolated function instances. If OTP generation runs on Lambda A and OTP verification hits Lambda B, the in-memory map will not contain the OTP.
- **Scope for This Phase**:
  Per instructions, we preserve the existing OTP generation and verification flow for this phase without rewrites, while explicitly documenting this serverless limitation. (Distributed OTP persistence via Redis/Database can be scheduled as a subsequent enhancement).

---

### 1.4 Verified JWT Identity & Resource Ownership Enforcement
No client-supplied `userId`, `email`, `role`, or `isAdmin` fields will ever be trusted for authorization:
1. **Server-Derived Identity**:
   All protected endpoints will extract the user ID and role directly from `req.user.id` and `req.user.role`, populated exclusively by the verified cryptographically signed JWT.
2. **Resource Ownership Validation**:
   - `GET /api/cart`: ignores URL `:userId` and always queries the cart for `req.user.id`.
   - `POST /api/cart`: sets `user_id = req.user.id` on insertion.
   - `GET /api/orders/my-orders`: queries orders strictly for `user_id = req.user.id`.
   - `POST /api/orders`: forces `order.user_id = req.user.id`.
   - `GET /api/profile/:email` & `PUT /api/profile/:email`: verifies that `req.user.email === req.params.email` OR `req.user.isAdmin === true`. If a customer tries to read or edit another customer's profile, the server responds with `403 Forbidden`.
   - `GET /api/addresses`: queries addresses for `user_id = req.user.id`.
3. **Comprehensive Admin Route Protection**:
   `requireAdmin` middleware will be applied at the router level in `backend/routes/admin/index.js`. This guarantees that **every** administrative operation (`/products`, `/categories`, `/brands`, `/orders`, `/users`, `/variables`, `/upload`, `/cache`) enforces `req.user.isAdmin === true`.

---

## 2. Cookie, CORS & CSRF Defense Architecture

### 2.1 Cookie Configuration Matrix

| Attribute | Local Development (`localhost`) | Production (`mababa.store`) | Security Rationale |
| :--- | :--- | :--- | :--- |
| **`name`** | `mb_refresh_token` | `mb_refresh_token` | Dedicated, isolated cookie identifier |
| **`httpOnly`** | `true` | `true` | Inaccessible to JavaScript; prevents XSS token extraction |
| **`secure`** | `false` (plain HTTP) | `true` (HTTPS only) | Guarantees encrypted transit over TLS |
| **`sameSite`** | `"lax"` | `"none"` (or `"lax"`) | `"none"` with `secure: true` supports cross-origin credentials across subdomains |
| **`domain`** | `undefined` (host-only) | `undefined` (host-only) | **Minimal Scope**: Cookie belongs exclusively to `backend.mababa.store` |
| **`path`** | `/api/auth` | `/api/auth` | **Minimal Path**: Only sent on `/api/auth/refresh` and `/api/auth/logout` |
| **`maxAge`** | 30 days (`2592000000` ms) | 30 days (`2592000000` ms) | Matches database session lifetime |

### 2.2 Strict Cookie-Only Enforcement
In `backend/routes/auth/refresh.js`:
```javascript
const rawToken = req.cookies.mb_refresh_token;
if (!rawToken) {
  return res.status(401).json({ success: false, message: "Authentication required: Refresh cookie missing." });
}
// Any token in req.body or req.headers is explicitly rejected or ignored
```

### 2.3 CORS & CSRF Protection
- **CORS**: `credentials: true` restricted to `localOrigins` and `productionOrigins`. Wildcards are rejected.
- **CSRF Defense**:
  1. Origin/Referer header verification against allowed origins.
  2. Strict JSON preflight requirement (`Content-Type: application/json` or `X-Requested-With`).
  3. Short-lived 15-minute access token in memory.

---

## 3. Required Environment Variables Specification

### Backend (`E:\backend\.env`)
- `JWT_SECRET`: 64+ char random hex string for signing access tokens.
- `JWT_EXPIRES_IN`: `15m` (default: 15 minutes).
- `REFRESH_TOKEN_EXPIRES_DAYS`: `30` (default: 30 days).

---

## 4. Dual-Database Migration Strategy (Zero Data Loss)

### 4.1 Safe Non-Destructive DDL
No existing tables will be touched or dropped. Only a new table `refresh_tokens` will be added.

#### SQLite DDL (`data/local.sqlite`):
```sql
CREATE TABLE IF NOT EXISTS refresh_tokens (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL,
  token_hash TEXT NOT NULL UNIQUE,
  expires_at TEXT NOT NULL,
  created_at TEXT DEFAULT (datetime('now')),
  revoked_at TEXT,
  replaced_by_hash TEXT,
  user_agent TEXT,
  ip_address TEXT,
  FOREIGN KEY (user_id) REFERENCES profiles(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_refresh_tokens_hash ON refresh_tokens(token_hash);
CREATE INDEX IF NOT EXISTS idx_refresh_tokens_user ON refresh_tokens(user_id);
```

#### PostgreSQL DDL (`Supabase Cloud` — Staged, Local First):
```sql
CREATE TABLE IF NOT EXISTS refresh_tokens (
  id SERIAL PRIMARY KEY,
  user_id INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
  token_hash VARCHAR(64) NOT NULL UNIQUE,
  expires_at TIMESTAMPTZ NOT NULL,
  created_at TIMESTAMPTZ DEFAULT NOW(),
  revoked_at TIMESTAMPTZ,
  replaced_by_hash VARCHAR(64),
  user_agent TEXT,
  ip_address VARCHAR(45)
);
CREATE INDEX IF NOT EXISTS idx_refresh_tokens_hash ON refresh_tokens(token_hash);
CREATE INDEX IF NOT EXISTS idx_refresh_tokens_user ON refresh_tokens(user_id);
```

---

## 5. Step-by-Step Implementation Phases & Execution Order

We will execute in strictly staged, verifiable steps in local development:

```mermaid
flowchart TD
    P1["Step 1: Install Dependencies (jsonwebtoken, cookie-parser)"] --> P2["Step 2: SQLite DDL & Schema Updates (refresh_tokens)"]
    P2 --> P3["Step 3: JWT & Refresh Token Utilities (with 30s grace period)"]
    P3 --> P4["Step 4: Update Auth Routes (Remove bypass, issue JWT & cookie, add /refresh)"]
    P4 --> P5["Step 5: Backend Route Security (authenticate & requireAdmin middleware)"]
    P5 --> P6["Step 6: Frontend Integration (In-memory token & silent refresh interceptor)"]
    P6 --> P7["Step 7: Automated Test Suite Execution (All 11 verification scenarios)"]
    P7 --> P8["Step 8: Present Results & Request Production Approval"]
```

1. **Step 1: Backend Dependencies**: Install `jsonwebtoken` and `cookie-parser` in `E:\backend`.
2. **Step 2: Local Database Migration**: Add `refresh_tokens` to `backend/db/schema.sqlite.js` and execute DDL on local `data/local.sqlite`. Update `config/supabase/localClient.js`.
3. **Step 3: Token Modules**:
   - `backend/utils/jwt.js`: 15-minute HS256 signed JWT.
   - `backend/utils/refreshToken.js`: 384-bit random token, SHA-256 hashing, session creation, 30-day expiry, 30-second concurrency grace window, reuse detection.
4. **Step 4: Auth Endpoints Update**:
   - `backend/routes/auth/login.js`: Remove `admin@mababa.store` bypass. Enforce credentials and OTP for all users.
   - `backend/routes/auth/loginVerifyOtp.js` & `loginVerifyEmail.js`: Issue signed JWT + `HttpOnly` refresh cookie.
   - `backend/routes/auth/refresh.js`: Cookie-only refresh endpoint with rotation and grace period.
   - `backend/routes/auth/logout.js`: Revoke refresh session and expire cookie.
   - `backend/server.js`: Wire `cookieParser()` and update CORS credentials.
5. **Step 5: Backend API Security**:
   - `backend/middlewares/authenticate.js`: Validate JWT Bearer token and attach `req.user`.
   - `backend/middlewares/requireAdmin.js`: Enforce `req.user.isAdmin === true`. Mount globally on `backend/routes/admin/index.js`.
   - Secure customer routes (`cart`, `orders`, `profile`, `addresses`) to use `req.user.id`.
6. **Step 6: Frontend Integration (Storefront & Admin)**:
   - In-memory token storage (no tokens in `localStorage`).
   - 401 interceptor with Single-Flight Mutex queue.
   - Silent refresh on page reload.
7. **Step 7: Automated Local Testing**:
   - Run `backend/scripts/test-auth-security.js` verifying all 11 test scenarios.
8. **Step 8: Staging Review**:
   - Present detailed results to user. Await explicit approval before touching Supabase Cloud or production.

---

## 6. Test Plan & Verification Scenarios

| Test Case | Scenario | Expected Result |
| :---: | :--- | :--- |
| **TC-1** | Valid credentials + OTP verification | Returns 15-min JWT, sets `HttpOnly` cookie |
| **TC-2** | Login for `admin@mababa.store` without OTP | Rejects direct session; requires standard 2FA OTP |
| **TC-3** | Access protected API with valid JWT | HTTP 200 OK with requested user data |
| **TC-4** | Access protected API with expired/tampered JWT | HTTP 401 Unauthorized |
| **TC-5** | Customer A attempts to access Customer B's cart/orders | HTTP 403 Forbidden |
| **TC-6** | Customer attempts to access `/api/admin/*` | HTTP 403 Forbidden |
| **TC-7** | Verified Admin attempts `/api/admin/*` | HTTP 200 OK |
| **TC-8** | `/api/auth/refresh` called with valid `HttpOnly` cookie | Rotates token, sets new cookie, returns new JWT |
| **TC-9** | `/api/auth/refresh` called with token in body/header | HTTP 400/401 (Cookie-Only enforced!) |
| **TC-10**| Concurrent refresh requests within 30-sec window | Handled gracefully without accidental mass logout |
| **TC-11**| Replay attack with token revoked > 30 seconds ago | Detects attack; revokes all sessions for that user |
| **TC-12**| `/api/auth/logout` | Revokes DB session and expires cookie |
| **TC-13**| Existing SQLite tables and data integrity | All existing profiles, products, orders intact |

---

**Approval Request**:
Kripya is finalized plan ko confirm karein. Execution shuru karne ke liye **Proceed** button dabayein ya **"Approved / do it"** kahein!
