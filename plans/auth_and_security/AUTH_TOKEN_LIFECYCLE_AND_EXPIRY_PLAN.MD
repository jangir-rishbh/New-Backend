# Ma Baba Cloth Store — Authentication, Token Lifecycle & Expiration Architecture Plan

> **प्रणाली:** Django REST Framework Backend, Next.js Storefront (`frontend`), Next.js Admin Panel (`admin`)  
> **सुरक्षा मॉडल:** Dual-Token Pattern (Short-lived JWT Access Token + Long-lived Rotating HttpOnly Refresh Token)  
> **तारीख:** नवंबर 2026  
> **दस्तावेज़ प्रकार:** Technical Architecture & Security Lifecycle Plan  

---

## 1. विहंगम दृश्य (Executive Summary)

Ma Baba Cloth Store में कस्टमर और एडमिन दोनों के लिए **Enterprise-grade Dual Token Authentication & Session Management Architecture** लागू है।

```mermaid
flowchart TD
    subgraph ClientLayer ["Frontend Layer (Browser)"]
        CustomerApp["Customer Storefront (:3000)<br/>RAM + LocalStorage (Session) + HttpOnly Cookie"]
        AdminApp["Admin Dashboard (:3001)<br/>Strict RAM Memory + HttpOnly Cookie (Zero Storage)"]
    end

    subgraph TokenTypes ["Token Lifespans & Storage"]
        AT["Access Token (JWT HS256)<br/>⏳ Expiry: 15 Minutes (900s)<br/>📦 Storage: RAM (Admin) / RAM + LocalStorage (Customer)"]
        RT["Refresh Token (Cryptographic Opaque String)<br/>⏳ Expiry: 30 Days (2,592,000s)<br/>🍪 Storage: HttpOnly Secure Cookie (Untouchable by JS)"]
    end

    subgraph BackendLayer ["Backend Layer (Django REST :8000)"]
        AuthViews["routes/auth/views.py<br/>Login, OTP Verify, Refresh, Logout"]
        DB[(PostgreSQL / SQLite Database<br/>Table: refresh_tokens)]
        RedisCache[(Upstash Redis Cache<br/>Revoked JTIs & OTP Limits)]
    end

    CustomerApp --> AT
    AdminApp --> AT
    CustomerApp -.->|Cookie: mb_refresh_token| RT
    AdminApp -.->|Cookie: mb_admin_refresh_token| RT

    AT -->|Header: Bearer Token| BackendLayer
    RT -->|POST /api/auth/refresh| BackendLayer
    BackendLayer <--> DB
    BackendLayer <--> RedisCache
```

---

## 2. टोकन प्रकार, स्टोरेज और एक्सपायरी का त्वरित सारांश (Quick Comparison)

| पैरामीटर | कस्टमर साइड (Customer Storefront) | एडमिन पैनल साइड (Admin Dashboard) |
| :--- | :--- | :--- |
| **Login Method** | Email + Password + 6-digit OTP (Email/SMS) | Email + Password + 6-digit OTP (Admin Verified) |
| **Access Token Type** | JWT (`HS256`, 15-Minute Expiry) | JWT (`HS256`, 15-Minute Expiry with `isAdmin: true`) |
| **Access Token Storage** | **Browser RAM** + `localStorage` (`ma_baba_session`) | **Strictly Browser RAM (Memory Only)** (`inMemoryAdminAccessToken`) |
| **Refresh Token Type** | 48-byte URL-safe cryptographic random string | 48-byte URL-safe cryptographic random string |
| **Refresh Token Storage** | **`HttpOnly` Cookie** (`mb_refresh_token`) | **`HttpOnly` Cookie** (`mb_admin_refresh_token`) |
| **Access Token Expire Time** | **15 मिनट (900 सेकंड)** | **15 मिनट (900 सेकंड)** |
| **Refresh Token Expire Time** | **30 दिन (30 Days = 2,592,000 सेकंड)** | **30 दिन (30 Days = 2,592,000 सेकंड)** |
| **ऑटो-रिफ्रेश (Silent Refresh)**| ✅ 401 आने पर बैकग्राउंड में अपने आप | ✅ 401 आने पर बैकग्राउंड में अपने आप |
| **पूर्ण एक्सपायरी (कब बाहर होंगे?)**| **30 दिन की निष्क्रियता (Inactivity)** के बाद | **30 दिन की निष्क्रियता (Inactivity)** के बाद |

---

## 3. कस्टमर साइड लॉगिन और टोकन लाइफसाइकिल (Customer Flow)

### 3.1. लॉगिन प्रक्रिया (Step-by-Step Login)
1. **क्रेडेंशियल्स सबमिशन:** कस्टमर `/login` पेज पर Email और Password डालता है।
   - बैकएंड एंडपॉइंट: `POST /api/auth/login`
   - डेटाबेस में `Profile.objects.filter(email=email)` से `bcrypt.checkpw` द्वारा पासवर्ड हैश चेक होता है।
2. **2FA / OTP स्टेप:**
   - यदि क्रेडेंशियल सही हैं, तो कस्टमर को ईमेल या एसएमएस पर 6-अंकीय OTP भेजा जाता है (Redis में 5 मिनट के लिए स्टोर होता है)।
   - कस्टमर OTP एंटर करता है -> `POST /api/auth/login/verify-otp`।
3. **सफल वेरिफिकेशन पर टोकन्स जारी होना:**
   - **Access Token:** 15 मिनट की वैधता का JWT टोकन बनता है।
   - **Refresh Token:** 48-बाइट का रैंडम सीक्रेट जेनरेट होता है, उसका SHA-256 हैश डेटाबेस की `refresh_tokens` टेबल में 30 दिन की एक्सपायरी के साथ सेव होता है।

### 3.2. कस्टमर टोकन ब्राउज़र में कैसे सेव होते हैं?
1. **Access Token:**
   - सब-मिलीसेकंड परफॉर्मेंस के लिए JavaScript RAM में `inMemoryAccessToken` में रहता है।
   - साथ ही पेज रीलोड पर लॉगिन न टूटे, इसके लिए `localStorage.setItem("ma_baba_session", JSON.stringify({ access_token }))` में सेव होता है।
   - यूजर का नाम, प्रोफाइल फोटो और ईमेल `localStorage.setItem("ma_baba_user", ...)` में सेव होता है।
2. **Refresh Token (HttpOnly Cookie):**
   - **JavaScript / XSS सुरक्षित:** यह टोकन ब्राउज़र के `localStorage` या JavaScript में **कभी नहीं जाता**।
   - ब्राउज़र इसे एक प्रोटेक्टेड `HttpOnly`, `Secure`, `SameSite=Lax` कुकी (`mb_refresh_token`) में रखता है।
   - कुकी का `Max-Age: 2592000` (30 दिन) होता है।

### 3.3. कस्टमर टोकन कब और कैसे एक्सपायर होता है? (Token Expiry & Auto-Refresh)
- **15 मिनट बाद (Access Token Expiry):**
  - जैसे ही 15 मिनट बीतते हैं, कस्टमर का Access Token एक्सपायर हो जाता है।
  - अगली API कॉल पर बैकएंड `401 Unauthorized` रिटर्न करता है।
  - कस्टमर को कोई एरर या लॉगआउट स्क्रीन **नहीं दिखती**।
  - Frontend Interceptor (`tokenStorage.ts` -> `refreshAuthToken()`) बैकग्राउंड में चुपके से `POST /api/backend/auth/refresh` चलाता है।
  - ब्राउज़र स्वचालित रूप से `mb_refresh_token` कुकी बैकएंड को भेजता है।
  - बैकएंड पुराना टोकन रोटेट (Rotate) करके **नया 15-मिनट का Access Token** और **नई कुकी** जारी कर देता है।
- **कस्टमर कब पूरी तरह लॉगआउट होगा? (Full Session Expiry):**
  - **30 दिन बाद:** यदि कस्टमर लगातार 30 दिनों तक वेबसाइट पर कोई एक्टिविटी नहीं करता या वेबसाइट नहीं खोलता, तो उसका 30 दिन पुराना Refresh Token एक्सपायर हो जाता है। इसके बाद कस्टमर को दोबारा लॉगिन करना होगा।
  - **मैन्युअल लॉगआउट:** यदि कस्टमर "Logout" बटन दबाता है (`POST /api/auth/logout`), तो डेटाबेस से सेशन रिवोक हो जाता है और कुकी क्लियर हो जाती है।

---

## 4. एडमिन पैनल लॉगिन और एक्सपायरी (Admin Panel Flow)

### 4.1. एडमिन लॉगिन प्रक्रिया
1. एडमिन `/login` (Port 3001) पर लॉगिन करता है।
2. बैकएंड चेक करता है कि यह यूजर `AdminUser` टेबल में मौजूद है या उसका रोल `admin` / `super_admin` है।
3. रिक्वेस्ट में `x-app-client: admin` हेडर लगा होता है।

### 4.2. एडमिन टोकन्स का स्टोरेज (Enhanced Security)
एडमिन पैनल की सुरक्षा के लिए **Strict In-Memory Pattern** लागू है:
1. **No Access Token in LocalStorage:**
   - कस्टमर साइड की तरह एडमिन का Access Token कभी भी `localStorage` में नहीं रखा जाता!
   - यह केवल ब्राउज़र की **RAM मेमोरी (`inMemoryAdminAccessToken`)** में रहता है।
   - यदि कोई ब्राउज़र एक्सटेंशन या दुर्भावनापूर्ण स्क्रिप्ट (XSS) `localStorage` चुराने की कोशिश करे, तो भी एडमिन का टोकन नहीं मिलेगा।
2. **Dedicated Admin Refresh Cookie:**
   - एडमिन के लिए अलग कुकी नाम है: **`mb_admin_refresh_token`**।
   - इससे कस्टमर सेशन और एडमिन सेशन पूरी तरह अलग (Isolated) रहते हैं। एक ब्राउज़र में एडमिन और कस्टमर दोनों बिना टकराव के चल सकते हैं।

### 4.3. एडमिन लॉगिन के बाद कितने समय में एक्सपायर होता है? (Exact Duration)

```mermaid
sequenceDiagram
    autonumber
    actor Admin as एडमिन (Browser :3001)
    participant Memory as RAM Memory (inMemoryAdminAccessToken)
    participant Cookie as HttpOnly Cookie (mb_admin_refresh_token)
    participant Back as Django Backend (:8000)
    participant DB as PostgreSQL DB (refresh_tokens)

    Note over Memory,Cookie: एडमिन ने 2FA OTP से लॉगिन किया
    Back-->>Memory: 15-Min Access Token (JWT)
    Back-->>Cookie: 30-Day HttpOnly Cookie (mb_admin_refresh_token)

    loop काम करते रहने पर (Active Usage)
        Note over Memory: हर 15 मिनट में Access Token एक्सपायर होता है
        Admin->>Back: API Call (GET /api/admin/products) -> 401 Expired
        Admin->>Back: Silent Refresh (POST /api/auth/refresh + Cookie)
        Back->>DB: Check Refresh Token Validity (30-day window)
        DB-->>Back: Valid! Rotate & Issue Fresh 15-min JWT
        Back-->>Memory: New Access Token
        Admin->>Back: Retry API Call -> 200 OK (Zero Disruption!)
    end

    alt जब एडमिन 30 दिन तक पैनल न खोले (Inactivity)
        Note over Cookie,DB: 30 दिन बीत गए (RefreshToken.expires_at < Now)
        Admin->>Back: 30 दिन बाद खोला: POST /api/auth/refresh
        Back-->>Admin: 401 Session Expired -> Redirect to /login
    end
```

#### स्पष्ट नियम (Expiry Rules for Admin):
1. **सक्रिय उपयोग के दौरान (While Actively Working):**
   - एडमिन का Access Token हर **15 मिनट** में एक्सपायर होता है, लेकिन `safeFetch` इंटरसेप्टर बैकग्राउंड में उसे 0.2 सेकंड में रीन्यू कर देता है। इसलिए जब तक एडमिन काम कर रहा है, उसका सेशन कभी नहीं टूटता।
2. **ब्राउज़र बंद करके दोबारा खोलने पर (Tab/Browser Closed):**
   - जब एडमिन टैब बंद करता है, तो RAM से Access Token हट जाता है।
   - लेकिन जैसे ही एडमिन दोबारा `http://localhost:3001` खोलता है, `AdminAuthProvider` माउंट होते ही `refreshAdminAuthToken()` चलाता है।
   - यदि 30-दिन वाली `mb_admin_refresh_token` कुकी मौजूद है, तो एडमिन **बिना पासवर्ड डाले तुरंत अंदर लॉगिन हो जाता है**।
3. **पूरी तरह लॉगआउट कब होता है? (Full Expiration):**
   - **ठीक 30 दिन बाद (30 Days of Continuous Inactivity):**  
     यदि एडमिन 30 दिनों तक एडमिन पैनल में कोई भी एक्टिविटी नहीं करता, तो डेटाबेस में उसका सेशन एक्सपायर हो जाता है। 30 दिन बाद एडमिन को ईमेल, पासवर्ड और OTP दोबारा डालना पड़ेगा।
   - **तुरंत लॉगआउट होने के कारण:**
     1. यदि एडमिन टॉप बार से **"Logout"** बटन दबाए।
     2. यदि सुपर एडमिन डेटाबेस से उसके एडमिन अधिकार (`AdminUser`) हटा दे।
     3. यदि किसी अनधिकृत डिवाइस से पुराने रिफ्रेश टोकन का दोबारा इस्तेमाल करने की कोशिश की जाए (रीप्ले अटैक डिटेक्शन)।

---

## 5. सुरक्षा विशेषताएं (Key Security Hardening Implemented)

1. **Single-Flight Refresh Mutex:**
   - यदि पेज लोड पर 5 या 10 API कॉल्स एक साथ 401 एक्सपायर होती हैं, तो ब्राउज़र 10 अलग-अलग रिफ्रेश कॉल्स नहीं भेजता।
   - पहली रिक्वेस्ट का प्रॉमिस (`refreshPromise`) कैश हो जाता है और बाकी सभी 9 रिक्वेस्ट उसी एक रिफ्रेश का इंतज़ार करती हैं।
2. **15-सेकंड Concurrency Grace Window:**
   - जब एक साथ दो टैब्स में रिफ्रेश कॉल होती है, तो 15 सेकंड का ग्रेस विंडो मिलता है ताकि मल्टी-टैब ब्राउजिंग में सेशन अचानक इनवैलिडेट न हो।
3. **Replay Attack Auto-Revocation:**
   - यदि कोई पुराना चुराया गया रिफ्रेश टोकन ग्रेस विंडो के बाहर दोबारा इस्तेमाल करने की कोशिश करता है, तो बैकएंड सुरक्षा अलर्ट जारी करके उस यूजर के **सभी एक्टिव सेशन्स को तुरंत टर्मिनेट** कर देता है।
4. **Isolate Cookies:**
   - कस्टमर कुकी (`mb_refresh_token`) और एडमिन कुकी (`mb_admin_refresh_token`) अलग-अलग होने से एक ही कंप्यूटर पर डेवलपर या एडमिन कस्टमर और एडमिन दोनों मोड्स में बिना लॉगआउट हुए काम कर सकते हैं।
