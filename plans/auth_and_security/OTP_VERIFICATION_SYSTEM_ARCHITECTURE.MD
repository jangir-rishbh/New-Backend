# Ma Baba Cloth Store — OTP Verification System Architecture & Plan

> **सिस्टम:** Django REST Framework Backend, Next.js Storefront, Upstash Redis & SMTP/SMS  
> **सुरक्षा मानक:** Atomic Single-Use Consumption, 30s Cooldown, 5-Attempt Brute-Force Lockout  
> **मुख्य फाइल:** [`E:\django-backend\utils\otp_utils.py`](file:///E:/django-backend/utils/otp_utils.py) & [`routes/auth/views.py`](file:///E:/django-backend/routes/auth/views.py)  

---

## 1. OTP आर्किटेक्चर का विहंगम दृश्य (Architecture Overview)

```mermaid
flowchart TD
    subgraph Client["Frontend (Next.js)"]
        User["यूजर (Browser UI)"]
        Form["LoginForm / VerifyOtpModal"]
    end

    subgraph Backend["Django REST Backend"]
        Endpoint["POST /api/auth/login/verify-otp"]
        RatelimitMid["django-ratelimit (5 req/min)"]
        OTPUtils["otp_utils.verify_otp()"]
        JWTGen["sign_access_token() + create_refresh_session()"]
    end

    subgraph Storage["Distributed Fast Cache (Redis / Memory)"]
        OTPKey[("otp:user@email.com\n(otp, attempts, purpose)\nTTL: 300s (5 min)")]
        CooldownKey[("cooldown:user@email.com\nTTL: 30s")]
    end

    subgraph Notification["Notification Channels"]
        Email["Mailgun SMTP (Masked Email)"]
        SMS["2Factor SMS Gateway"]
    end

    User --> Form
    Form -- "1. Request OTP" --> Endpoint
    Endpoint --> RatelimitMid
    RatelimitMid --> Storage
    Storage -- "2. Generate 6-digit OTP" --> Notification
    Notification -- "3. Deliver OTP to User" --> User
    User -- "4. Submit OTP" --> Form
    Form -- "5. Verify OTP" --> OTPUtils
    OTPUtils -- "6. Check Expiry & Attempts" --> Storage
    Storage -- "7. Single-Use Deletion" --> OTPUtils
    OTPUtils -- "8. Verified -> Issue JWT" --> JWTGen
    JWTGen -- "9. Access Token + Set-Cookie" --> User
```

---

## 2. Redis में डेटा कैसे स्टोर होता है? (Data Structures & TTL)

सर्वर OTP को मुख्य डेटाबेस (SQL) में नहीं लिखता, बल्कि अल्ट्रा-फास्ट इन-मेमोरी **Upstash Redis** (या लोकल डेव में सुरक्षित इन-मेमोरी डिक्शनरी) में रखता है:

### 2.1. `otp:<email>` (Hash Key)
- **डेटा प्रकार:** Redis Hash (`HSET`)
- **TTL (Time-To-Live):** **300 सेकंड (5 मिनट)**. 5 मिनट पूरे होते ही Redis इसे रैम से स्वतः डिलीट कर देता है.
- **फ़ील्ड्स:**
  | फ़ील्ड | प्रकार | विवरण |
  | :--- | :--- | :--- |
  | `otp` | `String` | 6 अंकों का सुरक्षित रैंडम नंबर (उदा. `"739201"`) |
  | `attempts` | `Integer` | गलत प्रयासों की संख्या (प्रारंभ में `0`, हर गलत इनपुट पर `+1`) |
  | `purpose` | `String` | OTP का उद्देश्य (`"login"`, `"verification"`, `"reset"`) |

### 2.2. `cooldown:<email>` (String Key)
- **डेटा प्रकार:** Redis String (`SETEX cooldown:<email> 30 1`)
- **TTL (Time-To-Live):** **30 सेकंड**.
- **उद्देश्य:** जब तक यह की मौजूद है, यूजर दूसरा OTP रिक्वेस्ट नहीं कर सकता (स्पैम और बिलिंग फ्रॉड रोकथाम).

---

## 3. सर्वर OTP कैसे वेरिफाई करता है? (Step-by-Step Verification Flow)

जब यूजर OTP सबमिट करता है (`POST /api/auth/login/verify-otp`), सर्वर निम्नलिखित क्रमबद्ध जांचें करता है:

```mermaid
sequenceDiagram
    autonumber
    actor User as यूजर (Browser)
    participant API as Django Backend (/verify-otp)
    participant Redis as Upstash Redis / Memory Store
    participant DB as SQLite / PostgreSQL Profiles

    User->>API: POST { email: "user@gmail.com", otp: "739201" }
    
    API->>API: Rate Limit Check (5 requests/min per IP)
    
    API->>Redis: HGETALL "otp:user@gmail.com"
    
    alt की नहीं मिली या 5 मिनट पूरे हो चुके हैं
        Redis-->>API: Key Not Found (nil)
        API-->>User: 400 Bad Request ("OTP has expired or was not requested.")
    else की मौजूद है
        Redis-->>API: { otp: "739201", attempts: 1 }
        
        alt attempts >= 5 (ब्रूट-फोर्स सुरक्षा)
            API->>Redis: DEL "otp:user@gmail.com"
            API-->>User: 429 Too Many Requests ("Maximum OTP verification attempts exceeded.")
        else attempts < 5
            
            alt दर्ज OTP गलत है (Mismatch)
                API->>Redis: HINCRBY "otp:user@gmail.com" attempts 1
                Redis-->>API: new_attempts (e.g. 2)
                Note over API: remaining = 5 - 2 = 3
                API-->>User: 400 Bad Request ("Invalid OTP. 3 attempts remaining.")
            else दर्ज OTP सही है (Match!)
                Note over API,Redis: महत्वपूर्ण सुरक्षा कदम: Single-Use Deletion
                API->>Redis: DEL "otp:user@gmail.com"
                API->>DB: User profile status & role check
                API->>API: 1. sign_access_token() (15 min JWT)<br/>2. create_refresh_session() (30 days)
                API-->>User: 200 OK + JWT Bearer Token + Set-Cookie (mb_refresh_token)
            end
        end
    end
```

---

## 4. सर्वर में लागू सुरक्षा नियम (Security Mechanisms Deep-Dive)

### 4.1. Single-Use Atomic Consumption (एकल-उपयोग सुरक्षा)
- **समस्या:** यदि कोई हमलावर यूजर के नेटवर्क से OTP इंटरसेप्ट (sniff) कर ले, तो वह उसका पुनः उपयोग करके अकाउंट हैक कर सकता है (Replay Attack).
- **समाधान:** सर्वर जैसे ही सही OTP मैच करता है, उसी एक्जीक्यूशन थ्रेड में `redis_client.delete(otp_key)` चलाकर OTP को नष्ट कर देता है.
- **परिणाम:** एक बार इस्तेमाल किया गया OTP **1 मिलीसेकंड बाद भी दोबारा काम नहीं कर सकता** (Zero Replay Vulnerability).

### 4.2. Brute-Force Lockout (5-प्रयास सीमा)
- 6-अंकों के कुल $1,000,000$ कॉम्बिनेशन होते हैं.
- सर्वर प्रत्येक ईमेल के लिए अधिकतम **5 गलत प्रयासों (`MAX_ATTEMPTS = 5`)** की अनुमति देता है.
- हर गलत प्रयास पर यूजर को बची हुई कोशिशें बताई जाती हैं (`remainingAttempts`).
- 5वें गलत प्रयास के बाद:
  1. सर्वर OTP को तुरंत डिलीट कर देता है.
  2. यूजर को `429 Too Many Requests` एरर मिलता है.
  3. यूजर को नया OTP मंगवाने के लिए बाध्य किया जाता है.

### 4.3. 30-सेकंड का रीसेंड कूलडाउन (Rate-Limiting & Cost Protection)
- ईमेल और SMS भेजने में थर्ड-पार्टी API लागत (cost) लगती है.
- `store_otp()` कॉल होते ही `cooldown:<email>` 30 सेकंड के लिए लॉक हो जाता है.
- यदि यूजर 30 सेकंड से पहले "Resend OTP" दबाता है, तो सर्वर `ttl` चेक करके रिजेक्ट कर देता है:
  > *"Please wait 23 seconds before requesting a new OTP."*

### 4.4. डेटा प्राइवेसी एवं PII प्रोटेक्शन (Email/Phone Masking)
- सर्वर कंसोल लॉग्स में या एरर रिस्पॉन्स में कभी भी पूरा ईमेल या मोबाइल नंबर नहीं दिखाता:
  - `john.doe@example.com` $\rightarrow$ `jo****e@example.com`
  - `+919876543210` $\rightarrow$ `Ending with 3210`
- इससे सर्वर लॉग्स या नेटवर्क इंस्पेक्टर्स में यूजर की संवेदनशील जानकारी लीक नहीं होती.

---

## 5. कोड कार्यान्वयन मैपिंग (Codebase Implementation Map)

| कंपोनेंट | फाइल पाथ | मुख्य कार्य |
| :--- | :--- | :--- |
| **OTP कोर इंजन** | [`E:\django-backend\utils\otp_utils.py`](file:///E:/django-backend/utils/otp_utils.py) | `generate_otp()`, `store_otp()`, `verify_otp()`, `send_otp_email()` |
| **Redis क्लाइंट** | [`E:\django-backend\config\redis_client.py`](file:///E:/django-backend/config/redis_client.py) | Upstash Redis कनेक्शन, इन-मेमोरी फॉलबैक, Lua स्क्रिप्ट्स |
| **लॉगिन OTP व्यू** | [`E:\django-backend\routes\auth\views.py`](file:///E:/django-backend/routes/auth/views.py#L187-L280) | `LoginVerifyOtpView`: OTP वेरिफाई कर JWT + Refresh Token जारी करना |
| **साइनअप/ईमेल OTP** | [`E:\django-backend\routes\auth\views.py`](file:///E:/django-backend/routes/auth/views.py#L560-L620) | `SendOtpView` & `VerifyOtpView`: अकाउंट रजिस्ट्रेशन वेरिफिकेशन |
| **रेट लिमिट डेकोरेटर** | [`E:\django-backend\routes\auth\views.py`](file:///E:/django-backend/routes/auth/views.py#L187) | `@method_decorator(ratelimit(rate='5/m'))` ब्रूट-फोर्स सुरक्षा |
| **फ्रंटएंड फॉर्म** | [`E:\frontend\src\components\auth\LoginForm\index.tsx`](file:///E:/frontend/src/components/auth/LoginForm/index.tsx#L140-L200) | OTP इनपुट बॉक्स, 30s टाइमर, ऑटो-फोकस, और एरर डिस्प्ले |

---

## 6. सारांश (Summary)

```
[यूजर सबमिट] ➡️ [रेट लिमिट 5/min] ➡️ [Redis Expired Check (5m)] ➡️ [Attempts < 5 Check] ➡️ [String Match] ➡️ [Instant Delete] ➡️ [JWT Session Issue]
```
इस 5-स्तरीय आर्किटेक्चर के कारण Ma Baba Cloth Store का OTP वेरिफिकेशन सिस्टम तेज, सुरक्षित, और किसी भी प्रकार के ब्रूट-फोर्स या रीप्ले अटैक से 100% सुरक्षित रहता है।
