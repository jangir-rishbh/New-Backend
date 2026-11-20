# Ma Baba Cloth Store — Django Backend Production Deployment Guide (.md)

**Target Systems:**
- Django Backend: `E:\django-backend` (Vercel Deployment)
- Customer Storefront: `E:\frontend` (Next.js on Vercel)
- Admin Panel: `E:\admin\admin` (Next.js on Vercel)
- Database: Supabase PostgreSQL (Singapore Pooler: `aws-1-ap-southeast-1.pooler.supabase.com:6543`)
- Production Backend URL: `https://ma-baba-new-django-backend-v2.vercel.app`

---

## 1. Quick Summary of Changes Required

Jab aap local development se **Production (Vercel)** par deploy karenge, toh mukhya roop se ye 5 badlav karne hote hain:

| Category | Local Setting | Production Setting | Purpose |
| :--- | :--- | :--- | :--- |
| **`DEBUG`** | `True` | **`False`** | Server error aane par code aur secrets leak hone se rokna |
| **`SECRET_KEY`** | `django-insecure-...` | **Naya 50-char random key** | Cryptographic session aur token security |
| **`ALLOWED_HOSTS`** | `localhost,127.0.0.1,*` | **`ma-baba-new-django-backend-v2.vercel.app,.vercel.app,mababa.store,api.mababa.store,localhost,127.0.0.1`** | Host header injection attacks rokna |
| **`DB_MODE`** | `local` | **`production`** | SQLite se Supabase PostgreSQL par switch karna |
| **`DATABASE_URL`** | `"postgresql://..."` | `postgresql://...` (No quotes) | Supabase PgBouncer pooler connection string |

---

## 2. Environment Variables (.env) — Production Checklist

### A. Django Backend (Vercel Project Dashboard -> Settings -> Environment Variables)

In variables ko Vercel Dashboard me add karein (**Production** aur **Preview** dono ke liye):

```ini
# ========================================================
# 1. CORE DJANGO SETTINGS
# ========================================================
DEBUG=False
SECRET_KEY=yaha-par-naya-50-character-ka-random-key-daalein
DB_MODE=production
ALLOWED_HOSTS=ma-baba-new-django-backend-v2.vercel.app,.vercel.app,mababa.store,api.mababa.store,localhost,127.0.0.1

# ========================================================
# 2. DATABASE CONFIGURATION (Supabase PostgreSQL Pooler)
# ========================================================
DATABASE_URL=postgresql://postgres.teylhzljunyagwlagrrh:Rishbh123412@aws-1-ap-southeast-1.pooler.supabase.com:6543/postgres

# ========================================================
# 3. UPSTASH REDIS CACHE
# ========================================================
UPSTASH_REDIS_REST_URL=https://picked-teal-163274.upstash.io
UPSTASH_REDIS_REST_TOKEN=gQAAAAAAAn3KAAIgcDFiMTMzNjBmM2VkODc0ZTUzODFmYTE1OTQ0NDg5MTE1MA

# ========================================================
# 4. JWT AUTHENTICATION
# ========================================================
JWT_SECRET=0cb307523fd98ebc966cc16f1d8e672cad79b7bb7e1a4c13127a971c75b156b1
JWT_EXPIRES_IN=15m
REFRESH_TOKEN_EXPIRES_DAYS=30

# ========================================================
# 5. CORS ALLOWED ORIGINS
# ========================================================
ALLOWED_ORIGINS=http://localhost:3000,http://localhost:3001,https://mababa.store,https://admin.mababa.store

# ========================================================
# 6. MEDIA STORAGE (Cloudinary)
# ========================================================
CLOUDINARY_CLOUD_NAME=pngsnsex
CLOUDINARY_API_KEY=678496491819249
CLOUDINARY_API_SECRET=6V5p-151kjS0m1Sy1-UffXSJB7I

# ========================================================
# 7. PAYMENT GATEWAY (Razorpay)
# ========================================================
RAZORPAY_KEY_ID=rzp_test_TG59APn0m5Igj9
RAZORPAY_KEY_SECRET=nWQtYMayBTtQXA6vh2e8863Z

# ========================================================
# 8. TRANSACTIONAL EMAIL (Mailgun SMTP)
# ========================================================
SMTP_HOST=smtp.mailgun.org
SMTP_PORT=587
SMTP_USER=noreply@mababa.store
SMTP_PASS=Rishbh@121
MAIL_FROM=Ma Baba Cloth Store <noreply@mababa.store>

# ========================================================
# 9. SMS GATEWAY (2Factor OTP)
# ========================================================
TWOFACTOR_API_KEY=d63c5e01-89d4-11f1-908b-0200cd936042
```

> [!CAUTION]
> Vercel Environment Variables me value paste karte waqt bahar ke double quotes (`"` ya `'`) **nahi** lagane hain. Example: `DATABASE_URL=postgresql://...` hona chahiye, `"postgresql://..."` nahi.

---

## 3. Naya Production `SECRET_KEY` Kaise Generate Karein?

Terminal ya PowerShell me ye command chalayein:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(50))"
```

**Example Output:**
```
aW9fNzNkQWJjODkxMDRmZGViODk0YTk0ODRhZjE5MTRlNzlkMzBh...
```
Is output ko copy karke Vercel me `SECRET_KEY` variable me daalein.

---

## 4. Frontend & Admin Panel Configuration Verification

### A. Storefront Frontend (`E:\frontend\.env.production`)
Customer storefront ko Django backend se connect karne ke liye ye values honi chahiye:
```ini
NEXT_PUBLIC_API_URL=https://ma-baba-new-django-backend-v2.vercel.app
BACKEND_URL=https://ma-baba-new-django-backend-v2.vercel.app
```
*(Note: Frontend me URL ke peeche `/api` nahi lagana hai, kyunki Next.js rewrites aur API helpers `/api/` automatically append karte hain).*

### B. Admin Panel (`E:\admin\admin\.env.production`)
Admin panel ke liye ye value honi chahiye:
```ini
NEXT_PUBLIC_API_URL=https://ma-baba-new-django-backend-v2.vercel.app/api
```
*(Note: Admin panel direct API calls karta hai isliye iske URL ke aakhri me `/api` lagta hai).*

---

## 5. Performance Settings Jo Already Backend Me Configure Ho Chuki Hain

Humne `E:\django-backend` ke code me ye optimizations pehle hi laga di hain, jo production deployment par automatic active rahengi:

1. **Database Connection Pooling (`config/settings.py`)**:
   - `CONN_MAX_AGE = 600` (10 minutes tak connection reuse hoga, har request par naya SSL handshake nahi banega).
   - `DISABLE_SERVER_SIDE_CURSORS = True` (Supabase PgBouncer pooler port 6543 ke liye zaroori).
2. **Non-Blocking Cache Logging (`config/product_cache.py`)**:
   - Upstash Redis activity logging ab background thread (`ThreadPoolExecutor`) me chalti hai, customer response delay nahi hota.
   - Catalog version memory me 30 seconds tak cache rehta hai, har request par Upstash HTTP calls save hoti hain.
3. **Lean Product Listing (`routes/products/views.py`)**:
   - Listing page par 13 queries se ghatkar sirf **4 batch queries** chalti hain (heavy tables like shipping, tax, SEO listing se excluded hain aur detail page par available hain).

---

## 6. Deploy Ke Baad Verification (Step-by-Step)

Deployment complete hone ke baad browser me ye verification checks karein:

### Step 1: Health Check Endpoint
Browser me open karein:
👉 `https://ma-baba-new-django-backend-v2.vercel.app/health`

**Expected Success Response (Status 200):**
```json
{
  "server": "UP",
  "environment": {
    "nodeEnv": "production",
    "dbMode": "production",
    "hasDatabaseUrl": true,
    "hasRedis": true
  },
  "database": {
    "status": "CONNECTED",
    "categoriesCount": 25,
    "brandsCount": 0,
    "productsCount": 28,
    "error": null
  }
}
```

### Step 2: Storefront Listing API Check
Browser me open karein:
👉 `https://ma-baba-new-django-backend-v2.vercel.app/api/products?categoryId=1&limit=12`

**Expected Response:**
- `success: true`
- `data`: Array of active products (with `id`, `name`, `price`, `image`, `variants`)
- `pagination`: `{ "page": 1, "limit": 12, "total": 6, "totalPages": 1 }`

### Step 3: Interactive Swagger API Documentation
Browser me open karein:
👉 `https://ma-baba-new-django-backend-v2.vercel.app/docs/`
Yahan par aap sabhi endpoints ko interactive UI me test kar sakte hain.

