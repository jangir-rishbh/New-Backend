# Ma Baba Cloth Store — Cache Management System Architecture & Plan

> **सिस्टम:** Django REST Framework Backend, Next.js Storefront, Upstash Redis & Local SQLite / Supabase  
> **कैशिंग इंजन:** Upstash Redis (REST) + Safe No-Op In-Memory Fallback  
> **कोर फाइल्स:**  
> - इंजन एवं हेल्पर्स: [`E:\django-backend\config\product_cache.py`](file:///E:/django-backend/config/product_cache.py)  
> - Redis क्लाइंट: [`E:\django-backend\config\redis_client.py`](file:///E:/django-backend/config/redis_client.py)  
> - Admin API कंट्रोलर्स: [`E:\django-backend\routes\admin\cache\views.py`](file:///E:/django-backend/routes/admin/cache/views.py)  
> - Storefront प्रोडक्ट्स: [`E:\django-backend\routes\products\views.py`](file:///E:/django-backend/routes/products/views.py)  

---

## 1. कैशिंग आर्किटेक्चर का विहंगम दृश्य (Architecture Overview)

```mermaid
flowchart TD
    subgraph Client["Storefront (Next.js)"]
        Req["Customer Browser Request\n(e.g. GET /api/products?category=3)"]
    end

    subgraph CacheLayer["Upstash Redis Cache Layer"]
        CheckCache{"क्या Redis में कैश मौजूद है?\n(Key: local:storefront:listing:v2:hash)"}
        Hit["✅ Cache HIT (Response ~5ms)\nRecord Metric + Activity Log"]
        Miss["❌ Cache MISS\n(Data not in cache / Expired)"]
    end

    subgraph DBLayer["Database Layer (SQLite / Supabase)"]
        DBQuery["Database Query\n(Product.objects.filter...)"]
        StoreCache["Store in Redis with TTL\nRecord Metric + Activity Log"]
    end

    subgraph AdminControl["Admin Panel Cache Controls"]
        AdminUI["Admin Panel (/admin/cache)"]
        TTLSettings["Dynamic TTL Configuration\n(Update on the fly)"]
        PurgeBtn["Clear All / Clear Product\n(Instant Version Invalidation)"]
        MetricsDashboard["Live Metrics & Activity Stream\n(Hits, Misses, Hit Rate %, Latency)"]
    end

    Req --> CheckCache
    CheckCache -- "Hit" --> Hit --> Req
    CheckCache -- "Miss" --> Miss --> DBQuery --> StoreCache --> Req

    AdminUI --> TTLSettings
    AdminUI --> PurgeBtn
    AdminUI --> MetricsDashboard
    PurgeBtn -- "Bumps Catalog Version (v2 -> v3)" --> CheckCache
```

---

## 2. कैश में क्या-क्या स्टोर होता है? (Entities & Key Formats)

सिस्टम में अलग-अलग डेटा के लिए यूनीक नेमसपेस (Namespace) और डायनामिक TTLs परिभाषित हैं:

| डेटा का प्रकार | Redis Key फॉर्मेट | डिफ़ॉल्ट TTL | उद्देश्य |
| :--- | :--- | :---: | :--- |
| **Product Detail** | `{env}:storefront:product:{id}` | **60 सेकंड** | प्रोडक्ट पेज का पूरा डेटा (वेरिएंट्स, इमेजेस, एट्रीब्यूट्स) |
| **Product Listings** | `{env}:storefront:listing:v{ver}:{query_hash}` | **60 सेकंड** | सर्च, कैटेगरी, सॉर्टिंग और फिल्टरिंग का रिजल्ट |
| **Category Tree** | `{env}:storefront:category:v{ver}:{id}` | **300 सेकंड** | नेविगेशन मेन्यू और कैटेगरी ट्री हैरार्की |
| **Homepage Features**| `{env}:storefront:homepage` | **120 सेकंड** | होमपेज बैनर्स, ट्रेंडिंग प्रोडक्ट्स, न्यू अराइवल्स |
| **Catalog Version** | `{env}:storefront:catalog:version` | **स्थाई (No Expiry)** | लिस्टिंग्स का इनवैलिडेशन वर्जन (उदा. `1`, `2`, `3`) |
| **Cache Settings** | `{env}:storefront:settings:ttl` | **स्थाई (Hash)** | एडमिन द्वारा लाइव सेट किए गए कस्टम TTLs |
| **Cache Metrics** | `{env}:storefront:metrics` | **स्थाई (Hash)** | `hits`, `misses`, `errors`, `invalidations` काउंटर्स |
| **Activity Log** | `{env}:storefront:activity:events` | **500 Events** | पिछले 500 ऑपरेशन्स का रिंग बफर (`LPUSH` + `LTRIM`) |

> **पर्यावरण आइसोलेशन (`{env}`):** लोकल मोड में `local:` प्रीफिक्स लगता है और प्रोडक्शन में `production:` प्रीफिक्स लगता है। इससे लोकल टेस्टिंग का डेटा प्रोडक्शन कैश को कभी ओवरराइट नहीं कर सकता।

---

## 3. जीरो-डाउनटाइम इनवैलिडेशन तकनीक (Catalog Version Bumping)

### पारंपरिक कैशिंग की समस्या (Traditional Flaws)
यदि डेटाबेस में कोई प्रोडक्ट अपडेट होता है, तो पारंपरिक सिस्टम `KEYS *listing*` चलाकर सारी कीज ढूंढते हैं और डिलीट करते हैं। बड़े डेटाबेस में यह Redis को कई सेकंड तक फ्रीज (block) कर देता है, जिससे पूरी वेबसाइट अटक जाती है।

### Ma Baba का समाधान: **Atomic Version Bumping**
```mermaid
sequenceDiagram
    autonumber
    actor Admin as एडमिन (Admin Panel)
    participant Back as Django Backend
    participant Redis as Redis Cache
    participant Customer as ग्राहक (Storefront)

    Note over Redis: वर्तमान वर्जन: catalog:version = 2
    Customer->>Redis: GET listing:v2:category_shirts (Cache HIT)

    Admin->>Back: किसी प्रोडक्ट का प्राइस या स्टॉक अपडेट किया
    Back->>Redis: INCRBY catalog:version 1
    Note over Redis: नया वर्जन: catalog:version = 3 (Instant O(1) Operation)

    Customer->>Back: अगला यूजर आया: GET /api/products
    Back->>Redis: चेक करता है -> listing:v3:category_shirts
    Redis-->>Back: Not Found (MISS)
    Back->>Back: डेटाबेस से नया प्राइस लोड किया
    Back->>Redis: SET listing:v3:category_shirts (Fresh Data Cached!)
    Note over Redis: पुराना v2 डेटा अपने TTL पर बैकग्राउंड में अपने आप डिलीट हो जाएगा!
```

**लाभ:**
1. कोई Redis ब्लॉकिंग नहीं (0ms इनवैलिडेशन लैग).
2. डेटाबेस अपडेट होते ही ग्राहकों को तत्काल नया डेटा दिखता है.
3. पुराने अनाथ (orphaned) कीज अपने आप TTL खत्म होने पर रैम से खाली हो जाते हैं.

---

## 4. एडमिन पैनल से क्या-क्या कंट्रोल होता है? (Admin Controls)

एडमिन पैनल (`/admin/cache`) से स्टोर मैनेजर निम्नलिखित चीज़ें नियंत्रित कर सकते हैं:

### 4.1. लाइव स्थिति व लेटेंसी मॉनिटरिंग (`GET /api/admin/cache/status`)
- Redis सर्वर कनेक्टेड है या नहीं।
- पिंग लेटेंसी (उदा. `14.2 ms`)।
- सर्वर रनिंग मोड (`connected`, `degraded`, या `disabled`).

### 4.2. परफॉर्मेंस मेट्रिक्स (`GET /api/admin/cache/metrics`)
- **Total Hits:** कैश से सीधे सर्व की गई रिक्वेस्ट्स की संख्या।
- **Total Misses:** जो रिक्वेस्ट्स डेटाबेस तक गईं।
- **Hit Rate (%):** कैश की प्रभावशीलता (उदा. `89.4%` — यानी 100 में से 90 बार डेटाबेस छूने की जरूरत नहीं पड़ी)।
- **Invalidations Count:** कुल कितनी बार कैश रीसेट हुआ।
- **Last Invalidated At:** पिछली बार कैश कब क्लियर किया गया था।

### 4.3. डायनामिक TTL सेटिंग्स (`GET & PUT /api/admin/cache/settings`)
बिना कोड बदले या सर्वर रीस्टार्ट किए, एडमिन सीधे UI से किसी भी एंटिटी की एक्सपायरी टाइम बदल सकते हैं:
```json
{
  "productDetails": 120,    // 5 सेकंड से 7 दिन के बीच कोई भी संख्या
  "productListings": 60,
  "categories": 600,
  "homepage": 180
}
```

### 4.4. मैन्युअल कैश पर्ज (Purge Actions)
- **क्लियर ऑल कैटलॉग (`POST /api/admin/cache/clear-all`):**
  पूरे स्टोर का लिस्टिंग और कैटेगरी कैश एक क्लिक में खाली करना।
- **क्लियर सिंगल प्रोडक्ट (`POST /api/admin/cache/clear-product/{id}`):**
  केवल विशिष्ट प्रोडक्ट की की (`product:{id}`) डिलीट करना और लिस्टिंग वर्जन बम्प करना।

### 4.5. रियल-टाइम एक्टिविटी स्ट्रीम (`GET /api/admin/cache/activity`)
- पिछले **500 कैश इवेंट्स** का लाइव ऑडिट लॉग।
- इसमें इवेंट का प्रकार (`HIT`, `MISS`, `INVALIDATE_PRODUCT`, `INVALIDATE_CATALOG`), रिस्पॉन्स टाइम (ms), एंडपॉइंट, और टाइमस्टैम्प शामिल होता है।
- इसे सर्च और फ़िल्टर किया जा सकता है।

---

## 5. फॉलबैक एवं सुरक्षा रेजिलिएंस (Fail-Open No-Op Engine)

Ma Baba Cloth Store में **Fail-Open Resilience Pattern** लागू है:

1. **Redis डाउन होने पर भी वेबसाइट नहीं रुकती:**
   - यदि इंटरनेट कट जाए, Upstash Redis का कोटा समाप्त हो जाए, या टोकन इनवैलिड हो, तो [`NoopRedisClient`](file:///E:/django-backend/config/redis_client.py#L11-L33) सक्रिय हो जाता है।
   - वेबसाइट कोई 500 एरर नहीं देती; वह सहजता से सीधे डेटाबेस से डेटा फेच करती रहती है।
2. **सेफ पार्सिंग (`safe_parse`):**
   - यदि कैश में कभी कोई करप्ट JSON स्ट्रिंग आ जाए, तो ऐप क्रैश होने के बजाय सेफली फॉलबैक कर लेता है।
3. **मेमोरी सेफ्टी (`LTRIM 0 499`):**
   - एक्टिविटी लॉग कभी भी अनियंत्रित होकर Redis की रैम नहीं भरता; यह हमेशा केवल 500 सबसे हालिया रिकॉर्ड्स रखता है।

---

## 6. सारांश (Summary Table)

| ऑपरेशन | ट्रिगर (कब होता है?) | क्या होता है? |
| :--- | :--- | :--- |
| **Storefront Read** | ग्राहक द्वारा पेज खोलना | Redis चेक ➡️ Hit होने पर 5ms में डिलीवर, Miss होने पर DB से लेकर Redis में स्टोर |
| **Product Create** | एडमिन नया प्रोडक्ट जोड़ता है | `invalidate_catalog_cache()` कॉल ➡️ वर्जन बम्प ➡️ लिस्टिंग्स में नया प्रोडक्ट तुरंत लाइव |
| **Product Edit** | एडमिन प्राइस/स्टॉक बदलता है | `invalidate_product_cache(id)` कॉल ➡️ प्रोडक्ट की डिलीट + वर्जन बम्प |
| **Admin Clear** | एडमिन UI से "Clear Cache" दबाता है | सम्पूर्ण कैटलॉग कैश रीसेट |
| **TTL Expiry** | 60s से 300s बाद | एक्सपायर्ड कीज Redis द्वारा स्वतः डिलीट |
