# Ma Baba Cloth Store — Migration Risks & Mitigation Strategy

---

## 1. High-Priority Risks & Mitigation Table

| Risk Area | Severity | Impact | Mitigation Strategy |
|---|---|---|---|
| **PostgreSQL Schema Drift** | Critical | Running Django migrations could alter or delete existing Drizzle tables or sequences. | Set `managed = False` on all existing models in Django. Never run `makemigrations` or `migrate` against the production Supabase database. |
| **Password Hashing Discrepancy** | Critical | Users unable to login if Django uses PBKDF2/Argon2 instead of existing bcrypt hashes. | Implement explicit `bcrypt` verification in DRF auth view using `bcrypt.checkpw()`. Keep 100% compatibility with existing `profiles.password_hash`. |
| **Refresh Cookie Subdomain / CORS Rejection** | High | Customer or Admin logged out on page reload if cookie attributes (`SameSite=None`, `Secure`, `Path=/`) mismatch. | Port `getCookieOptions()` logic directly to Django response cookie setting (`res.set_cookie(..., samesite='None', secure=True, httponly=True, path='/')`). |
| **Silent Race Conditions on Refresh Rotation** | High | Multiple concurrent frontend requests logging out users during token rotation. | Port the 15-second grace window and atomic conditional SQL update (`UPDATE refresh_tokens SET revoked_at=... WHERE id=... AND revoked_at IS NULL`) into Django ORM/raw SQL. |
| **Admin Route Privilege Escalation** | High | Admin API endpoints accessible by forged client tokens. | Mirror `requireAdmin.js`: verify JWT `isAdmin`/`role` AND query `admin_users` table in real-time on every admin request. |
| **PostgREST / Supabase Triggers Interference** | Medium | Any external trigger modifying `updated_at` or sequences could cause ORM mismatch. | Use exact database defaults and PostgreSQL timestamp types with time zones (`DateTimeField(auto_now_add=True)`). |
| **Missing Trailing Slash 301 Redirects** | Medium | POST/PUT requests redirected with 301 drop request bodies in older HTTP clients. | Ensure URL routing handles both trailing and non-trailing slashes cleanly via regex or DRF routers. |

---

## 2. Guardrails & Rollback Plan

1. **Zero Impact on Existing System**:
   - `E:\backend` remains the primary running server on port 5000 until 100% of Django tests pass.
   - Django backend will run on port 8000 during testing and verification.
   - Frontends (`E:\frontend` and `E:\admin\admin`) will NOT be switched until explicit user sign-off.

2. **Database Read/Write Safety**:
   - Supabase database schema remains governed solely by existing scripts.
   - Django operates strictly as an application layer querying tables by their established schema.

