# Ma Baba Cloth Store — Cache Audit, Architecture & Upgrade Plan

> **प्रोजेक्ट:** Ma Baba Cloth Store E-Commerce  
> **कंपोनेंट्स:** Django Backend (DRF + Redis), Storefront (`frontend` Next.js 15), Admin Panel (`admin` Next.js 15)  
> **तारीख:** नवंबर 2026  
> **दस्तावेज़ प्रकार:** Architecture Audit, Analysis & Implementation Roadmap  

---

## 1. विहंगम दृश्य (Executive Summary & Visual Architecture)

वर्तमान सिस्टम में तीन मुख्य स्तरों (Layers) पर कैशिंग लागू है:
1. **Backend Cache (Django REST + Upstash Redis)**: कैटलॉग लिस्टिंग्स, सिंगल प्रोडक्ट डेटा, मेट्रिक्स, और एक्टिविटी लॉग्स।
2. **Storefront Frontend (`frontend`)**: Next.js ISR (Incremental Static Regeneration), Fetch Data Cache (Tags), और Browser LocalStorage / Memory Cache।
3. **Admin Panel (`admin`)**: `/cache` डैशबोर्ड जहां से Redis स्थिति, मेट्रिक्स, एक्टिविटी लॉग्स, TTL सेटिंग्स, और मैन्युअल पर्ज (Purge) किया जाता है।

```mermaid
flowchart TD
    subgraph BrowserClient ["Customer Browser (Storefront)"]
        LocalStorage["Browser LocalStorage<br/>- ma_baba_local_cart<br/>- ma_baba_session & user<br/>- mb-saved-addresses"]
        ClientMemory["Browser RAM<br/>- inMemoryAccessToken<br/>- Single-Flight Refresh Mutex"]
    end

    subgraph StorefrontServer ["Next.js Storefront Server (Port 3000)"]
        NextISR["Next.js ISR & Route Cache<br/>- Home /: 30s<br/>- Category: 30s<br/>- Product: 3600s (1 hr)<br/>- Static (About/FAQ): 24 hr"]
        RevalidateAPI["Webhook: /api/revalidate<br/>revalidateTag & revalidatePath"]
    end

    subgraph BackendRedis ["Backend & Upstash Redis Layer (Port 8000)"]
        DjangoAPI["Django REST Framework API"]
        RedisStore["Upstash Redis Cluster<br/>- product:{id} (24h)<br/>- listing:v{ver}:{hash} (5m)<br/>- catalog:version (Atomic O(1))<br/>- settings:ttl & metrics<br/>- activity:events (500 ring buffer)"]
    end

    subgraph DatabaseLayer ["Database"]
        PostgresDB[("PostgreSQL / SQLite")]
    end

    subgraph AdminDashboard ["Admin Panel (Port 3001)"]
        AdminCachePage["Admin Cache Center (/cache)<br/>- Redis Ping & Status<br/>- Metrics (Hits/Misses/Rate)<br/>- TTL Sliders<br/>- Clear All / Clear Product<br/>- Activity Log Table"]
    end

    BrowserClient --> NextISR
    NextISR --> DjangoAPI
    DjangoAPI <--> RedisStore
    DjangoAPI <--> PostgresDB
    AdminCachePage -->|Settings / Invalidation| DjangoAPI
    DjangoAPI -.->|On Product Edit: Webhook| RevalidateAPI
    RevalidateAPI -->|Purges HTML & Tags| NextISR
```

---

## 2. वर्तमान स्थिति: अभी क्या-क्या Cache बन रहे हैं? (Current Cache Audit)

### 2.1 Backend Level Cache (Django + Upstash Redis)

| Cache Entity | Redis Key फॉर्मेट | डिफ़ॉल्ट TTL | वर्तमान स्थिति | विवरण |
| :--- | :--- | :---: | :---: | :--- |
| **Product Detail** | `{env}:storefront:product:{id}` | 86,400s (24h) | ✅ **सक्रिय** | पूरा प्रोडक्ट JSON (वेरिएंट्स, स्पेक्स, नीतियां, इमेजेस)। एडमिन एडिट पर तुरंत डिलीट होता है। |
| **Product Listings** | `{env}:storefront:listing:v{ver}:{hash}` | 300s (5m) | ✅ **सक्रिय** | सर्च, कैटेगरी, सॉर्ट, और फिल्टर क्वेरी का परिणाम। `catalog:version` बदलते ही पुराना अमान्य हो जाता है। |
| **Catalog Version** | `{env}:storefront:catalog:version` | स्थाई | ✅ **सक्रिय** | एटॉमिक इंटीजर (उदा. `1 -> 2 -> 3`)। बिना पूरे Redis को स्कैन किए $O(1)$ में लिस्टिंग इनवैलिडेट करता है। |
| **Catalog Version RAM** | Django Process Memory (`_catalog_version_cache`) | 30s | ✅ **सक्रिय** | Django प्रोसेस में 30s के लिए वर्जन कैश रहता है ताकि हर रिक्वेस्ट पर Redis पर अतिरिक्त कॉल न जाए। |
| **Dynamic TTL Settings**| `{env}:storefront:settings:ttl` | स्थाई (Hash) | ✅ **सक्रिय** | एडमिन पैनल से लाइव सेट किए गए TTLs (Product Details, Listings, Categories, Homepage)। |
| **Telemetry Metrics** | `{env}:storefront:metrics` | स्थाई (Hash) | ✅ **सक्रिय** | `hits`, `misses`, `errors`, `invalidations` काउंटर्स। |
| **Last Invalidated** | `{env}:storefront:last_invalidated_at` | स्थाई (String) | ✅ **सक्रिय** | पिछली बार पूरा कैटलॉग कब पर्ज हुआ उसका ISO टाइमस्टैम्प। |
| **Activity Log Ring** | `{env}:storefront:activity:events` | 500 Events | ✅ **सक्रिय** | Redis लिस्ट (`LPUSH` + `LTRIM`), पिछले 500 कैश ऑपरेशन्स का ऑडिट लॉग। |
| **Health Check** | `storefront:health_check` | 10s | ✅ **सक्रिय** | एडमिन पिंग और लेटेंसी नापने के लिए टेस्ट की। |

---

### 2.2 Storefront Frontend Level Cache (`E:\frontend`)

| Cache Type | लोकेशन / डायरेक्टिव | समय (TTL) | उद्देश्य |
| :--- | :--- | :---: | :--- |
| **Home Page ISR** | `export const revalidate = 30` in `app/page.tsx` | 30s | होमपेज को 30 सेकंड तक एज/सर्वर पर स्टैटिक HTML बनाकर सर्व करता है। |
| **Category Page ISR** | `export const revalidate = 30` in `app/category/[slug]/page.tsx` | 30s | कैटेगरी लिस्टिंग पेज का स्टैटिक कैश। |
| **Product Detail ISR** | `export const revalidate = 3600` in `app/product/[id]/page.tsx` | 3,600s (1 घंटा) | प्रोडक्ट पेज का हाई-स्पीड HTML एज कैश। |
| **Static Pages ISR** | `export const revalidate = 86400` in `about`, `faq`, `privacy`, `terms` | 24 घंटे | स्टैटिक कंटेंट को बार-बार रेंडर होने से बचाता है। |
| **Blog Listing ISR** | `export const revalidate = 3600` in `app/blog/page.tsx` | 1 घंटा | ब्लॉग लिस्ट का कैश। |
| **Fetch Cache Tags** | `next: { revalidate: 30, tags: ["products"] }`<br>`next: { revalidate: 3600, tags: ["product-${id}"] }` | 30s / 1h | Next.js डेटा कैश। वेबहुक कॉल आने पर ऑन-डिमांड इनवैलिडेट होता है। |
| **Local Cart** | `localStorage: "ma_baba_local_cart"` | स्थाई (ब्राउज़र) | गेस्ट यूजर और ऑफलाइन प्रोटेक्शन के लिए कार्ट आइटम्स। |
| **User Session & Auth** | `localStorage: "ma_baba_session"`, `"ma_baba_user"` | स्थाई (ब्राउज़र) | रिफ्रेश टोकन और प्रोफाइल इंफो। |
| **Access Token RAM** | `inMemoryAccessToken` in RAM | सेशन तक | सब-मिलीसेकंड API ऑथराइजेशन और सिंगल-फ्लाइट रिफ्रेश म्यूटेक्स। |
| **Saved Addresses** | `localStorage: "mb-saved-addresses"` | स्थाई (ब्राउज़र) | चेकआउट पर तुरंत पता दिखने और नेटवर्क डाउन होने पर फॉलबैक। |
| **Image CDN Cache** | `next.config.ts` -> `images: { unoptimized: true }` | CDN स्तर पर | इमेज रिसाइज़िंग का सर्वर लोड बचाकर Cloudinary / Unsplash CDN से सीधी डिलीवरी। |

---

### 2.3 Admin Panel Cache Control (`E:\admin\admin\src\app\(panel)\cache\page.tsx`)

वर्तमान में एडमिन के `/cache` पेज पर निम्नलिखित चीजें काम कर रही हैं:
1. **Redis सर्वर स्टेटस कार्ड**:
   - स्टेटस बैज (`CONNECTED`, `DEGRADED`, `DISABLED`)
   - पिंग लेटेंसी (उदा. `2.4 ms`)
   - एक्टिव नेमस्पेस वर्जन (`storefront:catalog:v3`)
2. **परफॉर्मेंस मेट्रिक्स कार्ड्स**:
   - Hit Rate % (उदा. `88.5%`)
   - Total Hits, Misses, Errors, Invalidations
   - Last Invalidated At टाइमस्टैम्प
3. **डायनामिक TTL कॉन्फ़िगरेशन फॉर्म**:
   - Product Details TTL (5s से 7 दिन)
   - Product Listings TTL
   - Categories Taxonomy TTL
   - Homepage Catalog TTL
4. **मैन्युअल पर्ज (Purge) एक्शन्स**:
   - **Clear All Catalog Cache**: कैटलॉग वर्जन बढ़ाता है + Next.js `/api/revalidate` वेबहुक ट्रिगर करता है।
   - **Clear Single Product Cache**: विशिष्ट Product ID का Redis कैश डिलीट करता है।
5. **लाइव एक्टिविटी लॉग टेबल (Audit Stream)**:
   - पिछले 500 ऑपरेशन्स का पेज्ड टेबल (इवेंट, प्रोडक्ट नाम, एंडपॉइंट, रिस्पॉन्स टाइम ms, स्टेटस)।
   - फ़िल्टर टैब्स (`ALL`, `HIT`, `MISS`, `INVALIDATED`, `ERROR`) और सर्च बार।

---

## 3. सिस्टम में कमियां (Gaps & Problems in Current Cache)

गहन कोड ऑडिट (Code Audit) के बाद निम्नलिखित 6 गंभीर कमियां सामने आई हैं:

### ⚠️ Gap 1: Categories Tree Backend में कैश ही नहीं हो रहा है!
* **समस्या:** `config/product_cache.py` में `KEYS.category` और एडमिन में `categories` TTL (300s) मौजूद है, लेकिन `routes/categories/views.py` (`CategoryTreeListView`) में **कोई कैश कोड लिखा ही नहीं गया है**!
* **परिणाम:** हर ग्राहक जब नेविगेशन मेन्यू, हेडर, या होमपेज खोलता है, तो डेटाबेस पर `Category.objects.filter(...)` और भारी भरकम `Product.objects.annotate(Count("id"))` क्वेरी हर बार चलती है।

### ⚠️ Gap 2: Homepage Banners & Showcase Sections कैश नहीं हैं!
* **समस्या:** एडमिन TTL में `homepage: 120s` दिया गया है, लेकिन बैकएंड में होमपेज के ट्रेंडिंग प्रोडक्ट्स या बैनर्स के लिए कोई Redis की या व्यू-लेवल कैशिंग नहीं है।

### ⚠️ Gap 3: Single Product Edit पर Frontend ISR Cache इनवैलिडेट नहीं होता!
* **समस्या:** जब एडमिन किसी प्रोडक्ट का प्राइस या स्टॉक बदलता है:
  - बैकएंड `_notify_frontend_revalidation()` केवल `tag: "products"` भेजता है।
  - लेकिन `app/product/[id]/page.tsx` का टैग `product-${id}` है और उसका ISR कैश **3600 सेकंड (1 घंटा)** है!
  - `revalidatePath` में भी `/product/[id]` शामिल नहीं है।
* **परिणाम:** कस्टमर अगर डायरेक्ट प्रोडक्ट URL (`/product/192`) पर है, तो उसे 1 घंटे तक पुराना प्राइस या आउट-ऑफ़-स्टॉक डेटा दिख सकता है जब तक ISR एक्सपायर न हो!

### ⚠️ Gap 4: Revalidation Webhook केवल `localhost:3000` पर हार्डकोडेड है!
* **समस्या:** `_notify_frontend_revalidation()` में `http://127.0.0.1:3000/api/revalidate` हार्डकोडेड है।
* **परिणाम:** प्रोडक्शन (Vercel / AWS / VPS) पर जब स्टोरफ्रंट अलग डोमेन पर होगा, तो बैकएंड का वेबहुक फेल हो जाएगा और स्टोरफ्रंट कैश कभी अपने आप रीवैलिडेट नहीं होगा।

### ⚠️ Gap 5: Admin Panel Cache Control में ग्रेन्युलर (विशिष्ट) बटनों की कमी
* **समस्या:** एडमिन पैनल में केवल दो ही बटन हैं: "Clear All" या "Clear Single Product"।
  - एडमिन सिर्फ **Categories Cache** को अलग से खाली नहीं कर सकता।
  - एडमिन सिर्फ **Homepage Cache** को अलग से खाली नहीं कर सकता।
  - एडमिन स्टोरफ्रंट के **Next.js HTML ISR Cache** को सीधे पर्ज नहीं कर सकता।
  - एडमिन को यह नहीं दिखता कि Redis में कितनी रैम (Memory MB) इस्तेमाल हो रही है या कितनी कीज़ एक्टिव हैं।

### ⚠️ Gap 6: Search Autocomplete & Frequent Queries अनकैश्ड हैं
* **समस्या:** स्टोरफ्रंट पर कस्टमर बार-बार कॉमन शब्द सर्च करते हैं (उदा. "suit", "cotton", "kurti", "men")। ये सभी क्वेरीज सीधे डेटाबेस पर `LIKE %...%` सर्च चलाती हैं।

---

## 4. क्या-क्या नया बनना चाहिए? (Recommended Caches & Improvements)

### 4.1 Backend Level पर नए Caches

1. **Category Hierarchy Tree Cache (`storefront:categories:tree:v{ver}`)**:
   - **TTL:** 1800s (30 मिनट) या एडमिन एडिट तक।
   - **सामग्री:** पूरी कैटेगरी ट्री और हर कैटेगरी के एक्टिव प्रोडक्ट काउंट्स।
   - **इनवैलिडेशन:** जब भी एडमिन कैटेगरी जोड़े, बदले या हटाए (`routes/admin/categories/views.py`), यह कैश तत्काल इनवैलिडेट होगा।

2. **Homepage Showcase Cache (`storefront:homepage:v{ver}`)**:
   - **TTL:** 300s (5 मिनट)।
   - **सामग्री:** हीरो बैनर्स, बेस्टसेलर्स, न्यू अराइवल्स, और फीचर्ड कैटेगरीज।

3. **Search & Filter Cache (`storefront:search:{query_hash}`)**:
   - **TTL:** 600s (10 मिनट)।
   - **सामग्री:** टॉप सर्च परिणामों की लिस्टिंग।

4. **Review & Rating Aggregates Cache (`storefront:reviews:summary:{product_id}`)**:
   - **TTL:** 3600s (1 घंटा)।
   - **सामग्री:** प्रोडक्ट का औसत स्टार रेटिंग और ब्रेकडाउन (5-star, 4-star, आदि)।

---

### 4.2 Frontend Storefront Level पर नए Caches & Fixes

1. **सटीक Single Product Revalidation**:
   - जब प्रोडक्ट 192 अपडेट हो, तो बैकएंड से वेबहुक को `tag: "product-192"` और `path: "/product/192"` भेजा जाए ताकि ग्राहक को 1 सेकंड में नया डेटा मिले।
2. **Categories Tag-based Revalidation**:
   - स्टोरफ्रंट में कैटेगरी फेच को `next: { tags: ["categories"] }` दिया जाए।
3. **Environment-Aware Webhook URL**:
   - बैकएंड `.env` में `STOREFRONT_REVALIDATE_URL` और `STOREFRONT_REVALIDATE_SECRET` जोड़ा जाए।
4. **Client-side SWR / TanStack Query (React Query)**:
   - कस्टमर प्रोफाइल, एड्रेस लिस्ट, और ऑर्डर हिस्ट्री के लिए `stale-while-revalidate` पैटर्न। इससे पेज बदलने पर लोडिंग स्पिनर नहीं दिखेगा।

---

### 4.3 Admin Panel Cache Control में क्या-क्या नया होना चाहिए? (New Admin Features)

एडमिन के `/cache` पेज को इंडस्ट्री-स्टैंडर्ड (Shopify / Cloudflare स्टाइल) बनाने के लिए निम्नलिखित कंपोनेंट्स जुड़ने चाहिए:

```mermaid
flowchart LR
    subgraph AdminActions ["Admin Purge Controls (नए बटन्स)"]
        A1["1. Clear Categories Cache<br/>(सिर्फ नेविगेशन और कैटेगरी ट्री खाली करें)"]
        A2["2. Clear Homepage Cache<br/>(सिर्फ होमपेज सेक्शन खाली करें)"]
        A3["3. Clear Single Product<br/>(वर्तमान में मौजूद)"]
        A4["4. Purge Storefront Next.js ISR<br/>(स्टोरफ्रंट HTML कैश रीसेट करें)"]
        A5["5. Clear Entire Catalog<br/>(ग्लोबल वर्जन बम्प)"]
    end

    subgraph MemoryInspector ["Redis Key & Memory Explorer"]
        M1["Redis Used Memory (e.g. 4.2 MB / 256 MB)"]
        M2["Active Keys Count Breakdown:<br/>- Products: 28<br/>- Listings: 14<br/>- Categories: 1<br/>- System: 5"]
        M3["Inspect Key Modal (की का लाइव JSON डेटा देखें)"]
    end
```

#### 1. ग्रेन्युलर पर्ज बटन्स (Granular Purge Actions):
- **Clear Categories Cache**: केवल कैटेगरी ट्री को फ्लश करे, पूरे प्रोडक्ट कैटलॉग को छेड़े बिना।
- **Clear Homepage Cache**: केवल होमपेज बैनर/फीचर्ड को रीफ्रेश करे।
- **Purge Storefront HTML Cache**: स्टोरफ्रंट के Next.js रूट कैश को ऑन-डिमांड रीवैलिडेट करे।
- **Emergency Flush All**: डेवलपर टेस्टिंग के लिए पूरा Redis फ्लश करने का सेफ विकल्प।

#### 2. Redis Memory & Key Breakdown Telemetry:
- **Used Memory vs Max Memory**: कितने MB रैम इस्तेमाल हो रही है (Upstash / Local Redis).
- **Key Count by Type**:
  - Active Product Keys: `28`
  - Listing Cache Keys: `14`
  - Category Keys: `1`
- **Inspect Key Value Modal**: किसी भी प्रोडक्ट आईडी (उदा. 192) का Redis में सेव JSON सीधे एडमिन में प्रीव्यू करने की सुविधा।

#### 3. ऑटोमेटेड कैश हेल्थ अलर्ट्स:
- अगर Hit Rate 60% से नीचे जाए तो येलो वार्निंग ("Low Cache Efficiency").
- अगर Redis डिस्कनेक्ट हो तो रेड अलर्ट ("Fail-Open: Database directly handling traffic").

---

## 5. चरणबद्ध क्रियान्वयन योजना (Step-by-Step Implementation Roadmap)

```mermaid
flowchart TD
    Step1["चरण 1: Backend Categories & Homepage Cache जोड़ना<br/>- routes/categories/views.py में get_cache & set_cache<br/>- Category edit पर इनवैलिडेशन"]
    Step2["चरण 2: Storefront Next.js ISR Sync सुधारना<br/>- _notify_frontend_revalidation में product-{id} भेजना<br/>- routes/api/revalidate में path & tag हैंडलिंग"]
    Step3["चरण 3: Admin Cache Control Backend APIs जोड़ना<br/>- POST /api/admin/cache/clear-categories<br/>- POST /api/admin/cache/clear-homepage<br/>- GET /api/admin/cache/redis-info"]
    Step4["चरण 4: Admin Cache UI (/cache) अपग्रेड करना<br/>- नए पर्ज कार्ड्स<br/>- Memory & Key Breakdown विजेट्स<br/>- Key Inspection Modal"]
    Step5["चरण 5: प्रोडक्शन एनवायरनमेंट वेरिएबल्स व टेस्टिंग<br/>- STOREFRONT_REVALIDATE_URL सपोर्ट<br/>- फुल एंड-टू-एंड वेरिफिकेशन"]

    Step1 --> Step2 --> Step3 --> Step4 --> Step5
```

### चरण 1: Backend Category Cache लागू करना (Immediate Priority)
1. `routes/categories/views.py`:
   - `CategoryTreeListView` में Redis कैश चेक करें (`storefront:categories:tree:v{catalog_version}`).
   - यदि कैश मौजूद है, तो बिना डेटाबेस छुए तत्काल रिस्पॉन्स दें।
   - यदि मिस है, तो DB से क्वेरी करके 1800s (30m) के लिए सेट करें।
2. `routes/admin/categories/views.py`:
   - कैटेगरी ऐड/एडिट/डिलीट होने पर `invalidate_catalog_cache()` के साथ कैटेगरी कैश डिलीट करें।

### चरण 2: Storefront Revalidation Pipeline को परफेक्ट करना
1. `django-backend/config/product_cache.py`:
   - `_notify_frontend_revalidation(tag="products", path=None)` फंक्शन को अपग्रेड करें।
   - जब `invalidate_product_cache(product_id)` चले, तो `tag=f"product-{product_id}"` और `path=f"/product/{product_id}"` भेजें।
2. `frontend/src/app/api/revalidate/route.ts`:
   - यदि `body.path` आए, तो `revalidatePath(body.path)` चलाए।

### चरण 3: Admin Cache Control Backend APIs
1. `routes/admin/cache/views.py` में नए एंडपॉइंट्स:
   - `POST /api/admin/cache/clear-categories`
   - `POST /api/admin/cache/clear-homepage`
   - `GET /api/admin/cache/memory-info` (Redis `INFO memory` या key counts)

### चरण 4: Admin Panel UI (`/cache/page.tsx`) अपग्रेड
1. "Quick Purge Actions" सेक्शन में 2 नए बटन्स जोड़ें:
   - 📁 **Purge Categories Only**
   - 🏠 **Purge Homepage Sections**
2. "Redis Telemetry" में **Memory & Active Keys** बार जोड़ें।
3. "Key Inspector" इनपुट जोड़ें (Product ID डालें और उसका लाइव कैश्ड JSON देखें)।

---

## 6. तुलनात्मक सारांश (Summary Matrix: Current vs Proposed)

| फीचर / कैश प्रकार | वर्तमान स्थिति | अपग्रेड के बाद | लाभ |
| :--- | :---: | :---: | :--- |
| **Product Detail Cache** | ✅ 24h Redis + 1h Next.js ISR | ✅ Redis + Instant Webhook Purge | प्रोडक्ट एडिट होते ही स्टोरफ्रंट पर 0ms में लाइव नया प्राइस दिखेगा। |
| **Product Listings Cache** | ✅ Atomic Version Bumping | ✅ Atomic Version Bumping | सुपरफास्ट कैटलॉग ब्राउजिंग बिना स्टेल डेटा के। |
| **Categories Tree Cache** | ❌ अनकैश्ड (हर बार DB क्वेरी) | ✅ 30m Redis + Category Tag ISR | डेटाबेस से 60% अनचाही क्वेरीज खत्म, हेडर मेन्यू तत्काल लोड होगा। |
| **Homepage Showcase Cache** | ❌ अनकैश्ड | ✅ 5m Redis Cache | होमपेज लोड टाइम < 100ms होगा। |
| **Admin Purge Controls** | ⚠️ केवल All या Single Product | ✅ Granular (Categories, Homepage, Product, Full) | एडमिन बिना पूरा कैटलॉग रीसेट किए सिर्फ वही बदलेगा जो बदला गया है। |
| **Storefront Webhook Sync**| ⚠️ सिर्फ लोकलहोस्ट व "products" | ✅ बहु-टैग + प्रोडक्शन URL सपोर्ट | Vercel / Cloud पर भी ऑटोमैटिक सिंक काम करेगा। |
| **Redis Memory Visibility** | ❌ उपलब्ध नहीं | ✅ RAM usage & Key breakdown | कभी मेमोरी ओवरफ्लो या आउट ऑफ मेमोरी का खतरा नहीं रहेगा। |
