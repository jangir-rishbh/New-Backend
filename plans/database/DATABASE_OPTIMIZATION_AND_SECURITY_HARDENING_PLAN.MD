# Database & Backend Optimization & Security Hardening Plan

> **प्रस्तावित कार्य:** Database Indexing, Expired Token Cleanup Management Command, Strict Rate Limiting (`django-ratelimit`), CSRF/CORS Hardening, and Frontend Mutex Resilience.  
> **लक्षित सिस्टम:** Django REST Framework Backend (`E:\django-backend`), Supabase PostgreSQL / Local SQLite, and Next.js Frontend (`E:\frontend`).  
> **स्थिति:** ⏳ **योजना (Plan) प्रस्तुत — यूज़र की अनुमति हेतु प्रतीक्षारत**

---

## 1. कार्य का दायरा एवं उद्देश्य (Executive Summary & Scope)

इस कार्य का मुख्य उद्देश्य Ma Baba Cloth Store के ऑथेंटिकेशन और डेटाबेस लेयर को प्रोडक्शन-ग्रेड सुरक्षा और हाई-परफॉर्मेंस गति प्रदान करना है:

```mermaid
flowchart TD
    subgraph S1["1. Database Optimization"]
        DB1["Composite Indexes on refresh_tokens & profiles"]
        DB2["SQL Migration for Supabase & SQLite"]
        DB3["cleanup_expired_tokens Management Command"]
    end

    subgraph S2["2. Security & Rate Limiting"]
        SEC1["django-ratelimit on /login (5/m) & /refresh (20/m)"]
        SEC2["JSON 429 Error Response Handler"]
        SEC3["CsrfOriginMiddleware & CORS Ordering Validation"]
    end

    subgraph S3["3. Frontend Resilience"]
        FE1["Single-Flight Mutex (refreshPromise) Audit"]
        FE2["Protect session against 5xx wipeout"]
        FE3["Parallel 401 Request Queue Resolution"]
    end

    S1 --> Final["Production-Hardened System"]
    S2 --> Final
    S3 --> Final
```

---

## 2. घटक 1: डेटाबेस एवं ORM ऑप्टिमाइजेशन (Database & ORM Optimization)

### 2.1. वर्तमान स्थिति का ऑडिट (Current State Audit)
- **`profiles` टेबल:** केवल `id` (PK) और `email` (Unique) पर इंडेक्स है। `status` और `(email, status)` पर कोई इंडेक्स नहीं है, जबकि ऑथेंटिकेशन और टोकन रोटेशन के समय `Profile.objects.filter(id=..., status='active')` और `filter(email=...)` बार-बार कॉल होते हैं।
- **`refresh_tokens` टेबल:** केवल `id` (PK), `token_hash` (Unique), और `user_id` (FK) पर इंडेक्स है।
  - जब एक्सपायर्ड टोकन हटाए जाते हैं (`WHERE expires_at < now() OR revoked_at IS NOT NULL`), तो पूरे टेबल का **Full Table Scan** होता है।
  - जब किसी यूजर के सभी सेशन्स रिवोक किए जाते हैं (`WHERE user_id = ? AND revoked_at IS NULL`), तो कंपोजिट इंडेक्स न होने से क्वेरी धीमी हो सकती है।

### 2.2. प्रस्तावित इंडेक्सिंग रणनीति (Target Indexing Strategy)
हम निम्नलिखित इंडेक्स जोड़ेंगे:

1. **`refresh_tokens` टेबल:**
   - `idx_rf_token_hash`: `token_hash` (Lookup के लिए - O(1))
   - `idx_rf_user_revoked`: `(user_id, revoked_at)` (सेशन टर्मिनेशन और एक्टिव सेशन चेकिंग के लिए)
   - `idx_rf_exp_revoked`: `(expires_at, revoked_at)` (एक्सपायर्ड टोकन क्लीनअप के लिए)

2. **`profiles` टेबल:**
   - `idx_profiles_email_status`: `(email, status)` (लॉगिन और OTP वेरिफिकेशन के लिए)
   - `idx_profiles_status`: `(status)` (सस्पेंडेड यूजर फिल्टरिंग के लिए)

### 2.3. डिलीवरेबल्स (Deliverables for Database):
1. **Django Model Update:** `E:\django-backend\db\models.py` में `RefreshToken.Meta.indexes` और `Profile.Meta.indexes` परिभाषित करेंगे।
2. **SQLite Migration Script:** `E:\django-backend\setup_sqlite.py` में इंडेक्स अपडेट करेंगे और वर्तमान `db.sqlite3` पर `CREATE INDEX IF NOT EXISTS` निष्पादित करेंगे।
3. **Supabase PostgreSQL SQL Migration File:** `E:\django-backend\migrations_sql\001_add_auth_indexes.sql` तैयार करेंगे जिसे Supabase SQL Editor में सीधे चलाया जा सकता है।

### 2.4. टोकन क्लीनअप मैनेजमेंट कमांड (`cleanup_expired_tokens`)
हम `E:\django-backend\db\management\commands\cleanup_expired_tokens.py` बनाएंगे:
- **विशेषताएं:**
  - `python manage.py cleanup_expired_tokens`
  - `--days <N>`: रिवोक किए गए टोकन्स को कितने दिन बाद पूरी तरह डिलीट करना है (डिफ़ॉल्ट: 7 दिन)।
  - `--dry-run`: डिलीट किए बिना केवल यह दिखाना कि कितने टोकन्स डिलीट होंगे।
  - लॉग्स में डिलीट हुए कुल टोकन्स की संख्या प्रिंट होगी।
  - इसे Linux Cron Job, Windows Task Scheduler, या Celery periodic task द्वारा रोज़ाना चलाया जा सकता है।

---

## 3. घटक 2: सुरक्षा एवं डुअल-टोकन हार्डनिंग (Security & Dual-Token Hardening)

### 3.1. डुअल-टोकन फ्लो वेरिफिकेशन (Dual-Token Flow Audit)
- **Access Token:** 15 मिनट की उम्र (`15m`), `HS256` अल्गोरिदम, `userId`, `email`, `role`, `isAdmin` पेलोड।
- **Refresh Token:** 48-बाइट रैंडम स्ट्रिंग, 30 दिन की उम्र (`30d`), `HttpOnly`, `Path=/`, `SameSite=Lax` (डेव) / `SameSite=None; Secure` (प्रोडक्शन) कुकी।
- **Replay Protection:** रिवोक टोकन के दोबारा इस्तेमाल पर 15-सेकंड ग्रेस विंडो के बाद यूजर के सभी सेशन्स टर्मिनेट होते हैं।

### 3.2. सख्त दर-सीमा (Strict Rate Limiting using `django-ratelimit`)
ब्रूट-फोर्स (Brute-Force) और DDoS अटैक्स को रोकने के लिए हम `django-ratelimit` जोड़ेंगे:

1. **पैकेज स्थापना:** `django-ratelimit>=4.1.0` को `requirements.txt` में जोड़ेंगे।
2. **कैश बैकएंड कॉन्फ़िगरेशन:** `settings.py` में `CACHES` कॉन्फ़िगर करेंगे (लोकल में `LocMemCache` और प्रोडक्शन में Upstash Redis / RedisCache)।
3. **लक्षित एंडपॉइंट्स पर दर सीमा:**
   - **`/api/auth/login/` (Password/OTP Check):**
     - दर: **5 रिक्वेस्ट प्रति मिनट प्रति IP** (`rate='5/m', key='ip'`)
     - दर: **10 रिक्वेस्ट प्रति 15 मिनट प्रति Email** (`key='post:email'`)
   - **`/api/auth/refresh/` (Token Silent Refresh):**
     - दर: **20 रिक्वेस्ट प्रति मिनट प्रति IP** (`rate='20/m', key='ip'`) (ताकि ब्राउज़र टैब्स के रीलोड पर सामान्य यूज़र ब्लॉक न हो, लेकिन बॉट्स रुकें)।
   - **`/api/auth/send-otp/` & `/api/auth/email-otp/`:**
     - दर: **3 रिक्वेस्ट प्रति मिनट प्रति IP** (`rate='3/m', key='ip'`)
4. **कस्टम 429 JSON रिस्पॉन्स:** DRF एक्सेप्शन हैंडलर में कस्टम 429 फॉर्मेट सुनिश्चित करेंगे:
   ```json
   {
     "success": false,
     "code": "RATE_LIMIT_EXCEEDED",
     "message": "Too many requests. Please wait a minute before trying again."
   }
   ```

### 3.3. CSRF एवं CORS सुरक्षा ऑडिट (CsrfOriginMiddleware & CORS)
- **`CsrfOriginMiddleware`:**
  - सुनिश्चित करेंगे कि `/api/auth/refresh` और `/api/auth/logout` पर केवल `ALLOWED_ORIGINS` (localhost:3000, mababa.store, Vercel preview regex) से आने वाली रिक्वेस्ट्स ही स्वीकार हों।
- **Middleware Execution Order:**
  `settings.py` में क्रम सही करेंगे:
  1. `corsheaders.middleware.CorsMiddleware` (सबसे पहले — OPTIONS preflights हैंडल करने के लिए)
  2. `django.middleware.security.SecurityMiddleware`
  3. `middlewares.csrf_origin.CsrfOriginMiddleware` (सेंसिटिव कुकी एंडपॉइंट्स की ओरिजिन जांच)
  4. `django.middleware.common.CommonMiddleware`

---

## 4. घटक 3: फ्रंटएंड रेजिलिएंस (Next.js Single-Flight Mutex Resilience)

### 4.1. वर्तमान स्थिति का विश्लेषण (`tokenStorage.ts`)
- `tokenStorage.ts` में `refreshPromise` के रूप में Single-Flight Mutex पहले से मौजूद है।
- **सुधार की आवश्यकता:**
  1. **Transient Server Error Protection (5xx vs 401):**
     वर्तमान कोड में `if (!res.ok) { clearAuth(); return null; }` लिखा है। अगर बैकएंड सर्वर 2 सेकंड के लिए रीस्टार्ट हो रहा हो या 502/503 एरर दे, तो फ्रंटएंड तुरंत यूजर का `localStorage` डिलीट कर देता है और यूजर लॉगआउट हो जाता है!
     - **सुधार:** केवल `401 Unauthorized` या `403 Forbidden` मिलने पर ही `clearAuth()` करेंगे। यदि `res.status >= 500` या नेटवर्क ड्रॉप हो, तो सेशन को बरकरार रखेंगे और रीस्टार्ट होने पर पुनः प्रयास करने देंगे।
  2. **Concurrent Request Waiter Synchronization:**
     `request()` में यदि 5 कॉल्स एक साथ 401 पाती हैं, तो वे सिंगल `refreshPromise` से नया टोकन प्राप्त कर बिना किसी डुप्लीकेट कॉल के एक-एक करके ऑटो-रिट्राई पूरा करती हैं।

---

## 5. परीक्षण एवं सत्यापन योजना (Testing & Verification Strategy)

1. **डेटाबेस इंडेक्सिंग टेस्ट:**
   - SQLite `PRAGMA index_list('refresh_tokens')` और `PRAGMA index_list('profiles')` से इंडेक्स का सत्यापन।
   - क्वेरी परफॉर्मेंस `EXPLAIN QUERY PLAN` द्वारा जांचना।
2. **क्लीनअप कमांड टेस्ट:**
   - डमी एक्सपायर्ड और रिवोक्ड टोकन्स इन्सर्ट करके `python manage.py cleanup_expired_tokens --dry-run` और बिना ड्राई-रन चलाना।
3. **रेट लिमिटिंग टेस्ट:**
   - ऑटोमेटेड स्क्रिप्ट द्वारा `/api/auth/login/` पर लगातार 6 रिक्वेस्ट्स भेजकर 6वीं रिक्वेस्ट पर `429 Too Many Requests` वेरिफाई करना।
   - `/api/auth/refresh/` पर 21वीं रिक्वेस्ट पर 429 वेरिफाई करना।
4. **CSRF ओरिजिन टेस्ट:**
   - अनऑथराइज्ड ओरिजिन (उदा. `https://attacker-site.com`) से `/api/auth/refresh` पर `403 Forbidden` का सत्यापन।
5. **यूनिट टेस्ट रिग्रेशन:**
   - `python run_tests.py` चलाकर सभी 25+ टेस्ट्स का शत-प्रतिशत (100%) पास होना सुनिश्चित करना।

---

## 6. चरणबद्ध क्रियान्वयन योजना (Execution Steps)

| चरण | कार्य | फाइलें |
| :---: | :--- | :--- |
| **Step 1** | Database Indexing & Migration Script | `db/models.py`, `setup_sqlite.py`, `migrations_sql/001_add_auth_indexes.sql` |
| **Step 2** | Periodic Cleanup Management Command | `db/management/commands/cleanup_expired_tokens.py` |
| **Step 3** | Rate Limiting Configuration & Decorators | `requirements.txt`, `config/settings.py`, `routes/auth/views.py`, `utils/ratelimit_helpers.py` |
| **Step 4** | CSRF & CORS Middleware Hardening | `middlewares/csrf_origin.py`, `config/settings.py` |
| **Step 5** | Frontend Token Mutex 5xx Guard | `frontend/src/lib/auth/tokenStorage.ts` |
| **Step 6** | Comprehensive Test Suite & Report | `tests/test_auth_hardening.py`, `run_tests.py` |

---

> [!IMPORTANT]
> यह योजना तैयार है। कृपया इस योजना की समीक्षा करें। आपके अप्रूवल (अनुमति) के तुरंत बाद हम इसका चरणबद्ध कोड क्रियान्वयन शुरू करेंगे।
