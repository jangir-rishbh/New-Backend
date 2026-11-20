# Ma Baba Cloth Store — Authentication Production Hardening Plan

> **Document Version:** v1.0  
> **Status:** Ready for Review & Implementation  
> **Target Repositories:** Backend (`E:\backend`), Storefront (`E:\frontend`), Admin Panel (`E:\admin\admin`)  
> **Strict Guardrails:**  
> - `E:\E Commerce` reference project remains strictly read-only and untouched.  
> - No production Supabase migrations, DDL statements, or schema modifications will be executed.  
> - No production deployments or secret rotations without explicit approval.  
> - All code and tests will be verified in the local environment first.

---

## 1. Executive Problem Statement

The core JWT Access Token, HttpOnly Refresh Token engine, and Zero-Trust route authorization are implemented and verified locally. Before migrating and deploying to production, three critical production-specific gaps must be resolved:

```mermaid
flowchart TD
    subgraph Gaps["Pre-Production Security & Reliability Gaps"]
        G1["Serverless OTP In-Memory Loss: OTP generated on Instance A fails on Instance B"]
        G2["Cross-Origin Cookie & CSRF Vulnerability: SameSite=None without Origin validation"]
        G3["Production Secret & Type Safety: Missing runtime enforcement of 32+ char JWT_SECRET"]
    end

    subgraph Solutions["Engineered Solutions"]
        S1["Phase 1: Distributed Upstash Redis OTP Engine + Local In-Memory Fallback"]
        S2["Phase 2: Production Origin Validation, CSRF Defense & Cookie Hardening"]
        S3["Phase 3: Comprehensive Regression, TypeScript & OTP Lifecycle Test Suite"]
    end

    G1 --> S1
    G2 --> S2
    G3 --> S3
```

---

## 2. Phase 1 — Distributed OTP Reliability (Serverless Multi-Instance)

### 2.1 The Problem
In `backend/utils/otp/index.js`, OTPs are stored in a JavaScript in-memory `Map` (`const otpStore = new Map()`).  
In Vercel’s serverless architecture:
- Instance A receives `POST /api/auth/login/send-email-otp` and stores the OTP in its local RAM.
- A subsequent `POST /api/auth/login/verify-otp` request routes to Instance B (or a newly spawned cold container).
- Instance B’s memory is empty. The user gets `400: OTP not found. Please request a new one`, resulting in intermittent, unreproducible production login failures.

### 2.2 The Solution: Upstash Redis + Graceful Local Fallback
`backend/config/redis.js` already integrates `@upstash/redis` via HTTP REST (`UPSTASH_REDIS_REST_URL` and `UPSTASH_REDIS_REST_TOKEN`). Because Upstash uses stateless HTTP REST calls, it introduces zero connection-pool overhead in serverless lambdas.

#### Redis Key Schema & TTL Rules
* **OTP Key:** `auth:otp:<email>` -> Stores JSON `{ otp, attempts, lastSentAt, expiresAt }` with a strict **300-second (5 min) TTL**. Redis automatically expires and evicts the key.
* **Cooldown Key:** `auth:cooldown:<email>` -> Stores timestamp with a strict **30-second TTL** to enforce rate limiting.
* **Attempt Counter:** Tracks failed attempts directly in the record. If `attempts >= 5`, the OTP key is immediately deleted via `redis.del()`, locking out brute-force attacks.
* **Single-Use Verification:** Immediately upon successful verification, `redis.del()` deletes the key so the same OTP cannot be replayed.
* **Graceful Local Fallback:** If Upstash Redis is unreachable, offline, or unconfigured, the utility automatically falls back to an in-memory `Map` with identical API signatures.

#### Callers to Update
All route callers will be audited to ensure asynchronous compatibility:
- `backend/routes/auth/send-otp.js`
- `backend/routes/auth/verify-otp.js`
- `backend/routes/auth/email-otp/index.js`
- `backend/routes/auth/mobile-otp/index.js`
- `backend/routes/auth/loginSendVerifyOtp.js`
- `backend/routes/auth/loginVerifyOtp.js`
- `backend/routes/auth/loginVerifyEmail.js`
- `backend/routes/auth/send-reset-otp.js`
- `backend/routes/auth/verify-reset-otp.js`

#### Privacy & Logging Protection
Plain-text OTPs will **never** be logged to standard output or error logs. Any diagnostic logging will output only masked emails (`cu****@test.com`) and attempt counters.

---

## 3. Phase 2 — Production Configuration, CORS, Cookie & CSRF Hardening

### 3.1 Production Origins Verification
Exact production domains:
* **Storefront:** `https://mababa.store` & `https://www.mababa.store`
* **Admin Panel:** `https://admin.mababa.store`
* **Backend API:** `https://backend.mababa.store` (or Vercel deployment domain)

### 3.2 Cookie Configuration Audit
In `backend/utils/refreshToken.js:getCookieOptions()`:

```javascript
function getCookieOptions() {
  const isProd = process.env.NODE_ENV === "production";
  return {
    httpOnly: true,
    secure: isProd,
    sameSite: isProd ? "none" : "lax", // "none" required for cross-subdomain API calls
    path: "/api/auth",                 // Scope restricted strictly to auth routes
    maxAge: REFRESH_TTL_MS,            // Exactly 30 days
  };
}
```

### 3.3 CSRF Protection via Strict Origin Validation Middleware
Because `SameSite=None` allows cookies to be transmitted in cross-origin requests, a dedicated **Origin Verification Middleware** will protect sensitive state-changing endpoints (`/api/auth/refresh`, `/api/auth/logout`):
- Checks incoming `Origin` and `Referer` headers.
- Rejects requests originating from untrusted domains with `403 Forbidden: Invalid Origin`.
- GET requests and safe endpoints remain unaffected.

### 3.4 Production `JWT_SECRET` Validation
In `backend/utils/jwt.js`:
- In `production`, verify `process.env.JWT_SECRET` exists and has at least **32 characters** (256 bits).
- Refuse to start with the fallback dev secret in production:
  ```javascript
  if (process.env.NODE_ENV === "production") {
    if (!process.env.JWT_SECRET || process.env.JWT_SECRET === DEFAULT_DEV_SECRET || process.env.JWT_SECRET.length < 32) {
      throw new Error("FATAL: Secure 32+ character JWT_SECRET is required in production!");
    }
  }
  ```

### 3.5 Foreign Key Type Verification (`profiles.id` vs `refresh_tokens.user_id`)
* **Verification Check:** Inspect `backend/db/schema.js`:
  - `profiles.id`: Defined as `serial("id")` in PostgreSQL Drizzle (`INT4` / 32-bit signed integer).
  - `refresh_tokens.user_id`: Defined as `integer("user_id").notNull().references(() => profiles.id)`.
  - Both types match 100% in PostgreSQL (`INTEGER` to `INTEGER`), guaranteeing foreign-key constraint compatibility without type mismatch errors.

---

## 4. Phase 3 — Final Testing & Verification Matrix

### 4.1 Automated Security Regression
Re-run the master test suite:
* `node backend/scripts/test-auth-security.js` (24 security test cases).

### 4.2 TypeScript Compile Integrity
* Storefront: `Set-Location E:\frontend; npx tsc --noEmit`
* Admin Panel: `Set-Location E:\admin\admin; npx tsc --noEmit`

### 4.3 Dedicated OTP Lifecycle & Edge Case Suite
Create and run `backend/scripts/test-otp-lifecycle.js` to verify:
1. **Normal Delivery & Single-Use:** OTP verifies and is immediately deleted from Redis/memory.
2. **Replay Rejection:** Presenting the same OTP a second time returns `400: OTP not found`.
3. **Attempt Counter:** Incorrect OTP increments attempts and reports remaining count (`4 remaining`, etc.).
4. **Brute-Force Lockout:** 5th incorrect attempt invalidates the OTP and returns `429: Maximum attempts exceeded`.
5. **Rate Limiting / Cooldown:** Requesting another OTP within 30 seconds returns `429: Resend cooldown active`.
6. **Expiry Enforcement:** OTP after 300 seconds is rejected as expired.
7. **Redis Serverless Persistence:** Key TTL and JSON payload confirmed directly in Upstash Redis.

---

## 5. Work Breakdown & Implementation Sequence

```mermaid
sequenceDiagram
    autonumber
    participant Dev as Antigravity Agent
    participant OTP as backend/utils/otp/index.js
    participant Callers as Auth Route Handlers
    participant Cookie as backend/utils/refreshToken.js
    participant Tests as Test Suites

    Note over Dev,OTP: Phase 1: OTP Reliability
    Dev->>OTP: Upgrade to Upstash Redis with In-Memory Fallback
    Dev->>Callers: Audit all 9 OTP callers for async/await compliance
    Dev->>Tests: Run OTP lifecycle & Redis edge case tests

    Note over Dev,Cookie: Phase 2: Production Configuration
    Dev->>Cookie: Verify Cookie attributes (HttpOnly, Secure, SameSite=None in prod)
    Dev->>Dev: Add Origin Validation CSRF Middleware on /refresh and /logout
    Dev->>Dev: Add strict 32+ char JWT_SECRET production guard

    Note over Dev,Tests: Phase 3: Final Testing & Reporting
    Dev->>Tests: Run full 24-point Auth Security Test
    Dev->>Tests: Run Frontend & Admin TypeScript checks
    Dev->>Dev: Document Verified Facts, Inferences, and Untested Areas
```

---

## 6. Execution Confirmation

All implementation work will be confined strictly to **local files and testing**.  
No production Supabase migrations, no production environment variable updates, and no deployments will be executed until your separate explicit approval.
