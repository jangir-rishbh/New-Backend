# Frontend Cache Control Architecture (Storefront & Admin)

Yeh document Ma-Baba E-Commerce system ke **Frontend Cache Control** ka complete architecture explain karta hai. 

System me do alag-alag frontend applications hain, aur dono ka caching role bilkul alag hai:
1. **Storefront (`frontend`)**: Next.js Server & Browser client caching policy (Data freshness aur session management).
2. **Admin Panel (`admin`)**: Backend Redis cache ko live monitor aur modify karne ka control center.

---

## 1. System Architecture Flowchart

Neeche diya gaya diagram dikhata hai ki browser, Next.js server, aur Admin panel cache ko kaise handle karte hain:

```mermaid
flowchart TD
    subgraph Customer_Browser ["Storefront (Customer Browser & Next.js)"]
        UI["Customer UI (Pages/Components)"]
        LocalStorage["Browser LocalStorage<br/>- ma_baba_session (Token)<br/>- ma_baba_user (Profile)<br/>- mb-saved-addresses<br/>- profile-notifications"]
        RAM["JavaScript Memory (RAM)<br/>- inMemoryAccessToken<br/>- Single-Flight Mutex"]
        NextServer["Next.js SSR Server<br/>(cache: 'no-store', dynamic: 'force-dynamic')"]
    end

    subgraph Admin_Browser ["Admin Panel Dashboard"]
        AdminUI["Admin Cache Panel (/cache)"]
        AdminControls["Admin Controls:<br/>- Live Redis Ping & Status<br/>- Dynamic TTL Sliders<br/>- Clear All Catalog Cache<br/>- Clear Single Product Cache<br/>- Activity Log Stream"]
    end

    subgraph Backend_Infrastructure ["Backend & Cache Layer"]
        DjangoAPI["Django REST Backend"]
        RedisCache["Upstash / Local Redis<br/>- Catalog Versioning<br/>- Dynamic TTLs<br/>- Invalidation Pipeline"]
        Database[("PostgreSQL / SQLite Database")]
    end

    UI -->|Reads Auth / Offline Cache| LocalStorage
    UI -->|Reads Access Token| RAM
    UI -->|Fetch Catalog Requests| NextServer
    NextServer -->|Direct Request (No SSR Cache)| DjangoAPI

    AdminUI -->|Manage TTL / Purge| DjangoAPI
    DjangoAPI <--> RedisCache
    DjangoAPI <--> Database
```

---

## 2. Storefront Frontend (`E:\frontend`) par Cache Control

Storefront par sabse badi priority hoti hai: **Customer ko kabhi galat ya baasi (stale) price/stock na dikhe**. Iske liye Next.js aur Browser storage ko specific roles diye gaye hain.

### A. Catalog & Product Data — Zero Client Stale Cache (`no-store`)
Storefront Next.js Server Components me product data fetch karte waqt **browser aur Next.js internal cache ko completely bypass** kiya gaya hai.

* **Code Reference**: [products/index.ts](file:///E:/frontend/src/lib/products/index.ts#L31-L59)
```typescript
// Server Components — Home, Category, Product Detail
export async function fetchProductsServer(categoryId?: number): Promise<Product[]> {
  const url = serverApiUrl(`/products${qs}`);
  const res = await fetch(url, { cache: "no-store" }); // Next.js internal data cache disabled
  const body = await parseResponse<Product[]>(res);
  return body.data || [];
}

export async function fetchProductByIdServer(id: number): Promise<Product | null> {
  const res = await fetch(serverApiUrl(`/products/${id}`), { cache: "no-store" });
  const body = await parseResponse<Product>(res);
  return body.data || null;
}
```

* **Page Route Config**: [page.tsx](file:///E:/frontend/src/app/page.tsx#L4)
```typescript
export const dynamic = "force-dynamic"; // Page ko static cache karne se rokta hai
```

> [!NOTE]
> **Kyu Next.js fetch cache band kiya gaya?**
> Caching ki poori speed aur versioning responsibility **Backend Redis Cache** ko de di gayi hai. Agar Next.js bhi apne node process me cache karta, to Admin jab Redis se cache delete karta, tab bhi Next.js puraana HTML dikhata rehta. `{ cache: "no-store" }` lagane se Admin ke cache clear karte hi customer ko instant live data milta hai.

---

### B. Authentication & Session Cache
Browser me authentication session do jagah cache/store rehta hai:

* **Code Reference**: [tokenStorage.ts](file:///E:/frontend/src/lib/auth/tokenStorage.ts#L3-L80)

1. **`inMemoryAccessToken` (Fast In-Memory Cache)**:
   - JavaScript global variable jo access token ko RAM me rakhta hai.
   - Har API request yahi se token leti hai, jisse bar-bar disk (`localStorage`) read nahi karni padti.
2. **`localStorage` (`ma_baba_session` & `ma_baba_user`)**:
   - Tab band hone ya browser refresh hone par user login bana rahe, isliye refresh token aur profile info yahan cached rehti hai.
3. **Single-Flight Refresh Mutex (`refreshPromise`)**:
   - Agar ek saath 5 API calls 401 (Expired Token) deti hain, to frontend 5 alag-alag refresh calls nahi bhejta. Pehli request ka promise cache ho jata hai, aur baaki 4 requests usi ka wait karti hain.

---

### C. Address Book Fallback Cache
Customer ke address book ke liye offline fallback aur instant optimistic rendering cache hai:

* **Code Reference**: [addressBook/index.ts](file:///E:/frontend/src/lib/addressBook/index.ts#L4-L25)
* **Storage Key**: `mb-saved-addresses`
* **Kyu use hota hai?**:
  - Agar network slow ho ya server unreachable ho, customer ke purane addresses gayab nahi hote.
  - Jab customer naya address add karta hai, to pehle UI instantly update hoti hai (optimistic), aur backend sync background me chalta hai.

---

### D. User Interface & Preferences Cache
* **Notification Toggles**: [profile/page.tsx](file:///E:/frontend/src/app/profile/page.tsx)
  - `localStorage.getItem("profile-notifications")` me user ke email/SMS notification preferences save rehte hain.

---

### E. Next.js Image Optimization Cache
* **Code Reference**: [next.config.ts](file:///E:/frontend/next.config.ts#L14-L31)
```typescript
images: {
  unoptimized: true, // Next.js ke local server disk par images cache nahi hotin
  remotePatterns: [
    { protocol: 'https', hostname: 'images.unsplash.com' },
    { protocol: 'https', hostname: 'res.cloudinary.com' }
  ]
}
```
- Images ko Next.js server ke disk par resize/cache karne ke bajaye directly CDN (Cloudinary / Unsplash) ke global cache se serve kiya jata hai.

---

## 3. Admin Panel Frontend (`E:\admin`) Cache Control Dashboard

Admin Panel me ek dedicated **Cache Control Center** (`/cache`) banaya gaya hai jisse admin frontend se pure backend Redis cache ko control karta hai.

* **Code Reference**: [cache/page.tsx](file:///E:/admin/admin/src/app/(panel)/cache/page.tsx) & [cache.ts](file:///E:/admin/admin/src/lib/api/cache.ts)

```mermaid
flowchart LR
    AdminPanel["Admin Dashboard (/cache)"]
    AdminPanel -->|"1. Update TTL Settings"| SetTTL["/api/admin/cache/settings (PUT)"]
    AdminPanel -->|"2. Clear All Catalog"| PurgeAll["/api/admin/cache/clear-all (POST)"]
    AdminPanel -->|"3. Clear Single Product"| PurgeProd["/api/admin/cache/clear-product/:id (POST)"]
    AdminPanel -->|"4. Telemetry Stream"| Metrics["/api/admin/cache/status & /metrics & /activity (GET)"]
```

### 1. Dynamic TTL Controls (Cache Expiry Duration)
Admin frontend me sliders/inputs diye gaye hain jaha se seconds configure hote hain:

| Cache Category | Setting Key | Default Duration | Control Purpose |
| :--- | :--- | :--- | :--- |
| **Product Details** | `productDetails` | **60 Seconds** | Single product detail page ka cache time |
| **Product Listings** | `productListings` | **60 Seconds** | Category pages aur catalog browse listing |
| **Categories** | `categories` | **300 Seconds (5 Min)** | Navigation bar category tree structure |
| **Homepage** | `homepage` | **120 Seconds (2 Min)** | Home page par aane wale trending & showcase products |

> [!TIP]
> Admin frontend par save button dabate hi yeh settings live Redis backend me update ho jati hain — Django server ko restart karne ki zaroorat nahi padti!

---

### 2. Manual Invalidation Controls (Flush Cache)
Admin Frontend se do tarah ke purge triggers chalaaye ja sakte hain:

1. **Clear All Catalog Cache**:
   - Endpoint: `POST /api/admin/cache/clear-all`
   - Frontend se button click karte hi backend global catalog version increment kar deta hai (`catalog:version = 2 -> 3`). Saare puraane cache keys instantly invalidate ho jaate hain.
2. **Clear Single Product Cache**:
   - Endpoint: `POST /api/admin/cache/clear-product/:productId`
   - Agar kisi ek product ka rate ya stock update hua hai, to admin sirf uska Product ID enter karta hai. Pura catalog chhede bina sirf us product ka detail aur listing cache clear hota hai.

---

### 3. Live Telemetry & Monitoring Dashboard
Admin UI live polling karke server se real-time statistics fetch karta hai (`cache: "no-store"` ke saath):
* **Redis Connection Status**: Status check (`CONNECTED` / `DISCONNECTED`) aur Redis ping latency (e.g. `2ms`).
* **Hit Rate %**: Total requests me se kitne percent Redis se serve hue aur kitne Database tak gaye.
* **Live Activity Feed**: Pichle 500 cache events ka real-time log:
  - `HIT`: Fast response served from Redis.
  - `MISS`: Redis me nahi mila, Database se fetch kiya gaya.
  - `INVALIDATED`: Product update hone par cache delete hua.
  - `ERROR`: Redis connection ya timeout alert.

---

## 4. Comprehensive Comparison Matrix

| Component | Storage Location | Strategy / Directives | Purpose |
| :--- | :--- | :--- | :--- |
| **Product Catalog** | Backend Redis (Zero Browser Cache) | `fetch({ cache: "no-store" })`<br>`dynamic = "force-dynamic"` | Customer ko hamesha latest price aur stock dikhana |
| **Access Token** | Client RAM (`inMemoryAccessToken`) | Fast In-Memory Variable | Super-fast API headers without disk I/O |
| **Session & Refresh Token** | Browser `localStorage` | Key: `ma_baba_session` | Tab band hone par persistent login |
| **User Profile Data** | Browser `localStorage` | Key: `ma_baba_user` | Fast UI load bina har baar `/profile` call kiye |
| **Saved Addresses** | Browser `localStorage` | Key: `mb-saved-addresses` | Offline protection & instant optimistic address selection |
| **Admin Cache Dashboard** | Admin Frontend UI (`/cache`) | Real-time REST Control API | TTL badalna, manual purge karna, metrics dekhna |
| **Product Images** | External CDN (Cloudinary/Unsplash) | `images: { unoptimized: true }` | Server storage bachana, CDN speed utilize karna |

---

## 5. Main Architectural Advantages

1. **No Stale Data Issues**: Customer browser ya Next.js server me purana price ya out-of-stock item kabhi atakta nahi hai.
2. **Instant Reflection of Admin Actions**: Admin panel se product edit karte hi ya cache clear karte hi pure web par live reflect ho jata hai.
3. **Sub-millisecond User Session**: RAM + `localStorage` dual caching ki wajah se page navigate karte waqt screen flicker ya unnecessary loading spinners nahi aate.
4. **Complete Administrative Visibility**: Admin ko pata hota hai ki Redis ka hit-rate kya hai, latency kitni hai, aur pichle kaunse 500 events execute hue hain.
