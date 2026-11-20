# Ma Baba Cloth Store — Token Management System Architecture & Plan

> **प्रणाली:** Django REST Framework Backend & Next.js Frontend  
> **सुरक्षा मानक:** Dual-Token Pattern (JWT Access Token + Cryptographic Rotating Refresh Token)  
> **डेटाबेस:** Local SQLite (`db.sqlite3`) / Supabase Production PostgreSQL  

---

## 1. टोकन प्रणाली का अवलोकन (System Overview)

Ma Baba Cloth Store में ऑथेंटिकेशन के लिए **Dual-Token Architecture** का उपयोग किया गया है:

```mermaid
flowchart TD
    subgraph Client["Frontend (Next.js)"]
        RAM["inMemoryAccessToken (RAM)"]
        LS["localStorage ('ma_baba_session')"]
        Cookie["Browser Cookie Jar (HttpOnly 'mb_refresh_token')"]
    end

    subgraph Backend["Django Backend (DRF)"]
        AuthMid["CustomJWTAuthentication Middleware"]
        Rotator["rotate_refresh_token()"]
        Signer["sign_access_token()"]
    end

    subgraph Database["Database (SQLite / Supabase)"]
        ProfilesTable[("profiles Table\n(id, email, role, status)")]
        RefreshTable[("refresh_tokens Table\n(token_hash, expires_at, revoked_at, replaced_by)")]
    end

    Client -- "1. API Call (Authorization: Bearer <token>)" --> AuthMid
    AuthMid -- "2. Fast Stateless JWT Verify" --> RAM
    Client -- "3. Token Expired -> /api/auth/refresh (Cookie)" --> Rotator
    Rotator -- "4. Check Hash & Expiry" --> RefreshTable
    Rotator -- "5. Verify User Active" --> ProfilesTable
    Rotator -- "6. Generate New Tokens" --> Signer
    Signer -- "7. Set-Cookie + New Access Token" --> Client
```

---

## 2. दोनों टोकन के प्रकार और अंतर (Token Types)

| पैरामीटर | Access Token (JWT) | Refresh Token (Opaque) |
| :--- | :--- | :--- |
| **प्रकार** | Signed JSON Web Token (`HS256`) | 384-bit Cryptographically Secure Random String |
| **वैधता (Lifetime)** | **15 मिनट** (`15m`) | **30 दिन** (`30 days`) |
| **स्टोरेज (Frontend)** | JavaScript RAM + `localStorage` (`ma_baba_session`) | `HttpOnly` Browser Cookie (`mb_refresh_token`) |
| **डेटाबेस में स्टोरेज** | **नहीं** (Stateless - मेमोरी में वेरिफाई होता है) | **हाँ** (SHA-256 Hash `refresh_tokens` टेबल में स्टोर होता है) |
| **XSS सुरक्षा** | सामान्य (Short-lived) | **100% सुरक्षित** (HttpOnly होने के कारण JS इसे पढ़ नहीं सकता) |
| **उद्देश्य** | API रिक्वेस्ट्स को तुरंत ऑथराइज करना | Access Token एक्सपायर होने पर नया टोकन जारी करना |

---

## 3. डेटाबेस टेबल्स में क्या-क्या स्टोर होता है? (Database Schemas)

### 3.1. `refresh_tokens` टेबल (Refresh Token Management)
यह टेबल हर एक्टिव, रोटेटेड या रिवोक किए गए सेशन का पूरा ऑडिट ट्रेल रखती है:

| कॉलम का नाम | डेटा टाइप | उद्देश्य (Purpose) |
| :--- | :--- | :--- |
| `id` | `BIGINT PRIMARY KEY` | यूनीक सेशन रिकॉर्ड ID |
| `user_id` | `BIGINT (FK -> profiles.id)` | किस यूजर का यह सेशन है |
| `token_hash` | `TEXT UNIQUE NOT NULL` | **कच्चा टोकन कभी स्टोर नहीं होता!** केवल SHA-256 हैश सुरक्षित रूप से स्टोर होता है |
| `expires_at` | `TIMESTAMP WITH TIME ZONE` | टोकन कब एक्सपायर होगा (क्रिएशन के 30 दिन बाद) |
| `created_at` | `TIMESTAMP WITH TIME ZONE` | सेशन शुरू होने का समय |
| `revoked_at` | `TIMESTAMP WITH TIME ZONE NULL` | अगर टोकन रोटेट या लॉगआउट हो गया, तो कब रिवोक हुआ (एक्टिव रहने पर `NULL`) |
| `replaced_by_hash` | `TEXT NULL` | रोटेशन के बाद नए टोकन का हैश (Audit Chain ट्रैकिंग के लिए) |
| `user_agent` | `TEXT NULL` | यूजर का ब्राउज़र और डिवाइस विवरण (उदा. Chrome, Windows) |
| `ip_address` | `TEXT NULL` | लॉगिन करने वाले यूजर का IP एड्रेस |

> [!NOTE]
> **सुरक्षा सिद्धांत:** यदि डेटाबेस कभी लीक भी हो जाए, तो भी हमलावर किसी भी यूजर का सेशन हाइजैक नहीं कर सकता, क्योंकि टेबल में केवल एकतरफा **SHA-256 Cryptographic Hash** स्टोर होता है, असली टोकन स्ट्रिंग नहीं।

---

### 3.2. `profiles` टेबल (User Account & Role Status)
ऑथेंटिकेशन और टोकन जनरेशन के दौरान यह टेबल पढ़ी जाती है:

| कॉलम का नाम | डेटा टाइप | उद्देश्य (Purpose) |
| :--- | :--- | :--- |
| `id` | `BIGINT PRIMARY KEY` | यूजर की आईडी (यही JWT के `userId` और `sub` में जाती है) |
| `email` | `TEXT UNIQUE NOT NULL` | यूजर का ईमेल एड्रेस (JWT क्लेम में शामिल) |
| `password_hash` | `TEXT NOT NULL` | `bcrypt` द्वारा एन्क्रिप्टेड सुरक्षित पासवर्ड |
| `role` | `TEXT NOT NULL` | `'customer'`, `'admin'`, या `'super_admin'` |
| `status` | `TEXT NOT NULL` | `'active'` या `'suspended'` (अगर सस्पेंडेड है तो टोकन तुरंत रिजेक्ट होता है) |
| `email_verified` | `BOOLEAN NOT NULL` | ईमेल वेरिफाई है या नहीं |
| `last_login_at` | `TIMESTAMP WITH TIME ZONE` | पिछली सफल लॉगिन की तारीख और समय |

---

### 3.3. `admin_users` टेबल (Privilege Verification)
| कॉलम का नाम | डेटा टाइप | उद्देश्य (Purpose) |
| :--- | :--- | :--- |
| `id` | `BIGINT PRIMARY KEY` | एडमिन रिकॉर्ड आईडी |
| `user_id` | `BIGINT UNIQUE (FK)` | `profiles.id` से लिंक |
| `is_super_admin` | `BOOLEAN NOT NULL` | सुपर एडमिन प्रिविलेज फ्लैग |
| `created_at` | `TIMESTAMP WITH TIME ZONE` | एडमिन बनने का समय |

---

## 4. टोकन का संपूर्ण लाइफसाइकिल (Lifecycle Step-by-Step)

```mermaid
sequenceDiagram
    autonumber
    actor User as यूजर (Browser)
    participant Front as Frontend (Next.js)
    participant Back as Django Backend (/api/auth)
    participant DB as SQLite Database

    Note over User,DB: चरण 1: लॉगिन प्रक्रिया (Login & Token Generation)
    User->>Front: Email & Password / OTP दर्ज किया
    Front->>Back: POST /api/auth/login/verify-otp
    Back->>DB: User & OTP चेक किया
    Back->>Back: 1. secrets.token_urlsafe(48) से raw_token बनाया<br/>2. SHA-256 हैश किया<br/>3. sign_access_token() से JWT बनाया
    Back->>DB: refresh_tokens टेबल में hash, user_id, expires_at सेव किया
    Back-->>Front: Response JSON (accessToken) + Set-Cookie (mb_refresh_token; HttpOnly; SameSite=Lax; Path=/)
    Front->>Front: saveAuth(): accessToken को localStorage + RAM में सुरक्षित किया

    Note over User,DB: चरण 2: सामान्य API रिक्वेस्ट (Fast Authenticated Requests)
    Front->>Back: GET /api/orders (Header: Bearer <accessToken>)
    Back->>Back: JWT signature & expiry वेरिफाई किया (No DB query)
    Back-->>Front: 200 OK (Orders Data)

    Note over User,DB: चरण 3: 15 मिनट बाद टोकन एक्सपायर होना और ऑटोमैटिक रोटेशन
    Front->>Back: GET /api/orders (Expired Token)
    Back-->>Front: 401 Unauthorized (TOKEN_EXPIRED)
    Front->>Back: POST /api/auth/refresh (Cookie: mb_refresh_token)
    Back->>DB: refresh_tokens में token_hash ढूंढा और status चेक किया
    Back->>DB: पुराने टोकन को revoked_at = now() किया<br/>नया टोकन बनाकर insert किया
    Back-->>Front: New accessToken + New Set-Cookie (mb_refresh_token)
    Front->>Back: Re-try: GET /api/orders (New Token)
    Back-->>Front: 200 OK (बिना यूजर को परेशान किए डेटा लोड हो गया)
```

---

## 5. सिस्टम के उन्नत सुरक्षा फीचर्स (Advanced Security Mechanisms)

### 1. Automatic Token Rotation (टोकन रोटेशन)
- जब भी `/api/auth/refresh` पर कॉल आती है, तो पुराना रिफ्रेश टोकन तुरंत रिवोक हो जाता है (`revoked_at = now()`)।
- उसकी जगह एक बिल्कुल नया 48-बाइट का रिफ्रेश टोकन बनता है और ब्राउज़र कुकी में अपडेट हो जाता है।
- इससे यदि कोई पुराना टोकन चोरी भी कर ले, तो वह केवल एक बार ही काम कर सकता है।

### 2. Replay Attack Detection (टोकन चोरी की पहचान)
- यदि कोई हमलावर किसी पुराने (पहले से इस्तेमाल हो चुके / रिवोक किए गए) रिफ्रेश टोकन का पुनः उपयोग करने का प्रयास करता है:
  - बैकएंड तुरंत समझ जाता है कि **सत्र चोरी (Session Theft)** हुआ है।
  - बैकएंड `revoke_all_user_sessions(user_id)` चलाकर उस यूजर के **सभी डिवाइसेज के सारे सेशन्स तुरंत टर्मिनेट** कर देता है।
  - हमलावर और यूजर दोनों तुरंत लॉगआउट हो जाते हैं और पासवर्ड रीसेट अनिवार्य हो जाता है।

### 3. Concurrency Grace Window (15-सेकंड ग्रेस विंडो)
- कई बार ब्राउज़र एक साथ 3-4 API कॉल्स करता है (उदा. Cart, Profile, Categories)।
- अगर टोकन उसी सेकंड एक्सपायर हुआ, तो तीनों कॉल्स एक साथ `/refresh` को पुराना टोकन भेज सकती हैं।
- इसे Replay Attack समझकर यूजर को लॉगआउट होने से बचाने के लिए बैकएंड में **15 सेकंड की ग्रेस विंडो (`CONCURRENCY_GRACE_SECONDS = 15`)** है:
  - यदि रिवोकेशन के 15 सेकंड के भीतर डुप्लीकेट कॉल आती है, तो बैकएंड उसे रीप्ले अटैक नहीं मानता बल्कि सुरक्षित रूप से वही नया टोकन लौटा देता है।

### 4. CSRF Origin / Referer Guard (`middlewares/csrf_origin.py`)
- `/api/auth/refresh` और `/api/auth/logout` कुकी-बेस्ड संवेदनशील एंडपॉइंट्स हैं।
- बैकएंड का `CsrfOriginMiddleware` हर रिक्वेस्ट का `Origin` और `Referer` हेडर चेक करता है।
- यदि किसी अनजान या थर्ड-पार्टी वेबसाइट से कुकी भेजी जाती है, तो रिक्वेस्ट को `403 Forbidden` से तुरंत रिजेक्ट कर दिया जाता है।

### 5. Frontend Single-Flight Mutex (`refreshPromise`)
- फ्रंटएंड में `frontend/src/lib/auth/tokenStorage.ts` के अंदर सिंगल-फ्लाइट प्रॉमिस म्यूटेक्स लगा हुआ है।
- अगर एक साथ 10 API कॉल्स 401 एरर पाती हैं, तो 10 बार रिफ्रेश कॉल नहीं जाती; वे सभी केवल 1 ही बैकएंड रिफ्रेश रिक्वेस्ट का इंतज़ार करती हैं और नया टोकन आपस में शेयर कर लेती हैं।

---

## 6. फ्रंटएंड और बैकएंड का फाइल मैप (Codebase File Map)

| कंपोनेंट | फाइल पाथ | जिम्मेदारी |
| :--- | :--- | :--- |
| **JWT साइनिंग और वेरिफिकेशन** | `E:\django-backend\utils\jwt_utils.py` | JWT टोकन साइन (`HS256`), एक्सपायरी वैलिडेशन (15 min), क्लेम अटैचमेंट |
| **रिफ्रेश टोकन मैनेजमेंट** | `E:\django-backend\utils\refresh_token.py` | 48-बाइट टोकन जनरेशन, SHA-256 हैशिंग, रोटेशन, रीप्ले डिटेक्शन |
| **ऑथेंटिकेशन मिडलवेयर** | `E:\django-backend\middlewares\authenticate.py` | `CustomJWTAuthentication` — Bearer हेडर को पार्स करके `request.user` सेट करना |
| **CSRF मिडलवेयर** | `E:\django-backend\middlewares\csrf_origin.py` | ओरिजिन वैलिडेशन और क्रॉस-साइट अटैक्स से सुरक्षा |
| **ऑथ रूट्स और व्यूज** | `E:\django-backend\routes\auth\views.py` | Login, OTP verify, Refresh, Logout एंडपॉइंट्स |
| **डेटाबेस मॉडल्स** | `E:\django-backend\db\models.py` | `RefreshToken`, `Profile`, `AdminUser` ORM डेफिनिशन्स |
| **फ्रंटएंड टोकन स्टोरेज** | `E:\frontend\src\lib\auth\tokenStorage.ts` | RAM + `localStorage` टोकन सिंक, सिंगल-फ्लाइट साइलेंट रिफ्रेश |
| **फ्रंटएंड API रिक्वेस्ट** | `E:\frontend\src\lib\api\index.ts` | `Authorization: Bearer <token>` हेडर जोड़ना, 401 पर ऑटो-रिट्राई |
