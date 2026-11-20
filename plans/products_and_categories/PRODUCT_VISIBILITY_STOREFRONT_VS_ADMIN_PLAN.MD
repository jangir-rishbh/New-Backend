# Storefront vs Admin Product Visibility Architecture & Action Plan

**Date:** November 2, 2026  
**Author:** Antigravity Senior Full-Stack Architect  
**Scope:** Storefront (`E:\frontend`), Admin Panel (`E:\admin\admin`), Django Backend (`E:\django-backend`)  

---

## 1. Quick Answer (Seedha Jawab)

### "Admin me Men ke 8 products active hain, toh Storefront Homepage par sirf 5 kyu dikh rahe hain?"

Storefront ke Homepage file ([`src/app/page.tsx`](file:///E:/frontend/src/app/page.tsx#L16-L25)) me **Line 21** par code ke andar **`limit: 5`** hardcoded set kiya hua hai:

```typescript
// E:\frontend\src\app\page.tsx (Line 16-25)
const categorySections = await Promise.all(
  categories.map(async (category) => {
    const products = await fetchProductsServer({
      categoryId: category.id,
      limit: 5, // <--- YAHAN SIRF TOP 5 PRODUCTS KA PREVIEW FETCH HOTA HAI!
    });
    return { category, products };
  })
);
```

Aur UI grid ([`src/app/page.tsx`](file:///E:/frontend/src/app/page.tsx#L52)) me layout **5 columns** ka hai (`xl:grid-cols-5`):
- Yeh design intentionally banaya gaya tha taaki homepage par har category (Men, Women, Kids, etc.) ki sirf **1 row (5 cards)** ka preview dikhe aur homepage instantly load ho.
- Baki ke 3 products database me active hain, backend me exist karte hain, lekin homepage unhe **fetch hi nahi karta**.
- Baki ke sare products dekhne ke liye homepage par category ke samne **"VIEW ALL"** button diya gaya hai jo [`/category/men`](file:///E:/frontend/src/app/category/%5Bslug%5D/page.tsx) par le jata hai (jahan `limit: 12` + Infinite Scroll ke sath sare 8 products dikhte hain).

---

## 2. Product Visibility Matrix (Konse Product Dikhate Hain Aur Konse Nahi)

Yeh complete matrix hai jo batata hai ki Admin se product add karne par wo storefront par kab dikhega aur kab hide rahega:

| Criteria / Condition | Admin Panel | Storefront Homepage (`/`) | Storefront Category Page (`/category/men`) | Status / Outcome |
| :--- | :--- | :--- | :--- | :--- |
| **Active Product (Rank 1 to 5)** | ✅ Dikhta hai | ✅ Dikhta hai (5 cards preview) | ✅ Dikhta hai | **Fully Visible** |
| **Active Product (Rank 6, 7, 8...)** | ✅ Dikhta hai | ❌ **Nahi dikhta** (`limit: 5` cut-off) | ✅ Dikhta hai (Scroll/View All par) | **Partially Hidden** |
| **Product Status = `draft`** | ✅ Dikhta hai ("Draft" badge) | ❌ **Nahi dikhta** | ❌ **Nahi dikhta** | **Hidden (Backend Filtered)** |
| **Product Status = `archived`** | ✅ Dikhta hai ("Archived" badge)| ❌ **Nahi dikhta** | ❌ **Nahi dikhta** | **Hidden (Backend Filtered)** |
| **Product added in Subcategory** (e.g. Shirts id:7 under Men id:1) | ✅ Dikhta hai | ❌ **Nahi dikhta** (`category_id=1` exact match) | ❌ **Nahi dikhta** (`category_id=1` exact match) | **Hidden (Hierarchy Missing)** |
| **Product Category ID = 4 ("Clothing")** | ✅ Dikhta hai | ⚠️ "Footwear" section me dikhega! | ⚠️ `/category/footwear` me dikhega! | **Wrong Category Display** |
| **Product Category ID = 5 ("Shoes")** | ✅ Dikhta hai | ⚠️ "Accessories" section me dikhega! | ⚠️ `/category/accessories` me dikhega! | **Wrong Category Display** |
| **Product Category ID = 6 ("Accessories")**| ✅ Dikhta hai | ❌ **Nahi dikhta** (Storefront has no ID 6) | ❌ **Nahi dikhta** (Storefront has no ID 6) | **Completely Hidden** |
| **Admin se just abhi naya add kiya** (0 to 120 sec) | ✅ Instantly dikhta hai | ⏳ **Purana cache dikhta hai** (Next.js ISR 120s) | ⏳ **Purana cache dikhta hai** (Next.js ISR 120s) | **Delayed (Cache Lag)** |
| **Stock = 0 (Out of stock)** | ✅ Dikhta hai ("Out of Stock") | ✅ Dikhta hai (with Out of Stock badge) | ✅ Dikhta hai (with Out of Stock badge) | **Visible** |

---

## 3. Deep Technical Breakdown: 6 Root Causes Why Active Products Don't Show

```mermaid
flowchart TD
    A["Admin Adds Product"] --> B{"Is Status = 'active'?"}
    B -- No (draft/archived) --> C["❌ Backend drops product (Q(status='active'))"]
    B -- Yes --> D{"Which Category ID was selected?"}
    
    D -- "ID 6 (Admin Accessories)" --> E["❌ Hidden on Storefront (Storefront only knows IDs 1-5)"]
    D -- "ID 4 (Clothing) or 5 (Shoes)" --> F["⚠️ Shows in wrong section (Footwear/Accessories)"]
    D -- "Subcategory ID (e.g. ID 7 Shirts)" --> G["❌ Hidden on Men (Backend lacks recursive parent query)"]
    D -- "ID 1 (Men)" --> H{"Where is user looking?"}
    
    H -- "Homepage (/)" --> I{"Product Rank?"}
    I -- "Rank 1 to 5" --> J{"Within 120s Next.js ISR Cache?"}
    I -- "Rank 6, 7, 8" --> K["❌ Hidden on Homepage (limit: 5 hardcoded)"]
    
    J -- "Yes (Stale Cache)" --> L["⏳ Shows old data until 120s passes"]
    J -- "No (Revalidated)" --> M["✅ Visible on Homepage!"]
    
    H -- "Category Page (/category/men)" --> N["✅ All 8 products visible (limit: 12)"]
```

### Root Cause 1: Homepage Hardcoded Truncation (`limit: 5`)
- **Location:** `E:\frontend\src\app\page.tsx:21`
- **Code:** `fetchProductsServer({ categoryId: category.id, limit: 5 })`
- **Impact:** Chahe database me 8, 20 ya 50 products ho, homepage par hamesha sirf top-5 products hi aayenge. Baki ke active products homepage se gayab rahenge.

### Root Cause 2: Next.js ISR 120-Second Edge Cache & Lack of Instant Revalidation
- **Location:** `E:\frontend\src\app\page.tsx:5` & `E:\frontend\src\app\category\[slug]\page.tsx:5`
- **Code:** `export const revalidate = 120;`
- **Impact:** Jab Admin panel se product add ya update hota hai, Next.js ka internal Static Cache agle **2 minute (120 seconds)** tak purana HTML hi serve karta hai. Jab tak 120 seconds pure nahi hote ya page hard refresh na ho, tab tak active product storefront par appear nahi hota.

### Root Cause 3: Category Taxonomy & ID Mismatch Between Admin & Storefront
- **Admin Panel** ([`productForm/index.ts`](file:///E:/admin/admin/src/types/productForm/index.ts#L103-L119)):
  - ID 1: Men
  - ID 2: Women
  - ID 3: Kids
  - ID 4: **Clothing**
  - ID 5: **Shoes**
  - ID 6: **Accessories**
- **Storefront** ([`constants/categories/index.ts`](file:///E:/frontend/src/constants/categories/index.ts#L1-L7) & [`category/[slug]/page.tsx`](file:///E:/frontend/src/app/category/%5Bslug%5D/page.tsx#L14-L20)):
  - ID 1: Men
  - ID 2: Women
  - ID 3: Kids
  - ID 4: **Footwear** (Admin me ID 4 "Clothing" hai!)
  - ID 5: **Accessories** (Admin me ID 5 "Shoes" hai!)
  - ID 6: **Storefront me Category ID 6 exist hi nahi karta!**
- **Impact:** Agar Admin me kisi product ko "Accessories" (ID 6) me dala jaye, toh wo storefront par kisi bhi page par dikhai nahi dega! Aur agar "Clothing" (ID 4) me dala jaye toh storefront use "Footwear" me dikha dega!

### Root Cause 4: Missing Recursive Subcategory Filtering in Django Backend
- **Location:** `E:\django-backend\routes\products\views.py:102-104`
- **Code:**
  ```python
  if category_id is not None:
      qs = qs.filter(category_id=category_id)
  ```
- **Impact:** Agar database me categories hierarchical hain (jaise Category 1 = "Men", aur uske under subcategories hain Category 7 = "Men T-Shirts", Category 8 = "Men Jeans"):
  - Jab storefront Men category mangta hai (`categoryId=1`), backend strictly `category_id == 1` filter karta hai.
  - Subcategory 7 ya 8 ke products Men ke listing me aane se reh jate hain.

### Root Cause 5: Backend Redis / In-Memory Cache TTL (60s)
- **Location:** `E:\django-backend\routes\products\views.py:170-171`
- **Code:** `ttl = settings_cache.get("productListings", 60)`
- **Impact:** Backend par bhi listing queries 60 seconds tak cache hoti hain. Jab tak `invalidate_catalog_cache()` trigger nahi hota, backend bhi purana list envelope return kar sakta hai.

---

## 4. Complete Action Plan (Isko Kaise Sahi Karein)

```mermaid
flowchart LR
    subgraph Phase1["Phase 1: Homepage Expansion"]
        P1["Limit increase to 8/10 or Carousel"]
    end
    subgraph Phase2["Phase 2: Taxonomy Sync"]
        P2["Align Category IDs between Admin & Storefront"]
    end
    subgraph Phase3["Phase 3: Backend Hierarchy"]
        P3["Parent category query includes all child subcategories"]
    end
    subgraph Phase4["Phase 4: Instant Revalidation"]
        P4["Webhook on product add/update to purge Next.js cache"]
    end
    
    Phase1 --> Phase2 --> Phase3 --> Phase4
```

### Phase 1: Homepage Display Logic Fix (Show All 8 or Dynamic Preview)
- **Option A (Recommended - Show 8 to 10 products):**
  - Homepage [`src/app/page.tsx`](file:///E:/frontend/src/app/page.tsx#L21) me `limit: 5` ko badha kar `limit: 8` ya `limit: 10` (2 rows of 4 or 5) karein.
  - Grid ko `grid-cols-2 md:grid-cols-4 xl:grid-cols-4 gap-6` banayein, jisse sare 8 active products landing page par hi dikhne lagenge.
- **Option B (Configurable "View More" / Accordion):**
  - Initial 5 dikhayein + niche chhota "Load More" ya counter badge: `"Showing 5 of 8 products (View All)"`.

### Phase 2: Category ID & Taxonomy Synchronization
- Dono Admin panel aur Storefront ko single source of truth se align karna hoga:
  | ID | Correct Standard Name | Admin Panel | Storefront |
  | :--- | :--- | :--- | :--- |
  | **1** | Men | Men | Men |
  | **2** | Women | Women | Women |
  | **3** | Kids | Kids | Kids |
  | **4** | Footwear / Shoes | Footwear | Footwear |
  | **5** | Accessories | Accessories | Accessories |
- Admin panel [`productForm/index.ts`](file:///E:/admin/admin/src/types/productForm/index.ts) se mismatched entries (ID 4 Clothing, ID 5 Shoes, ID 6 Accessories) ko update karke database ke actual IDs ke sath 100% sync karein.

### Phase 3: Django Backend Recursive Category Query
- In `E:\django-backend\routes\products\views.py`:
  - Jab user `categoryId=1` (Men) filter kare, toh sirf `category_id=1` mat dekho; Category table se Men ke sare child IDs (e.g. `[1, 7, 8, 9]`) nikaal kar `qs.filter(category_id__in=child_category_ids)` query karein.
  - Isse agar admin kisi specific subcategory (jaise "T-Shirts") me bhi product dalega, toh wo Men ke main collection me automatically dikhega.

### Phase 4: Instant On-Demand Cache Invalidation
- Create Next.js API route: `E:\frontend\src\app\api\revalidate\route.ts`:
  ```typescript
  import { revalidateTag, revalidatePath } from "next/cache";
  import { NextResponse } from "next/server";

  export async function POST(req: Request) {
    const { secret, tag } = await req.json();
    if (secret !== process.env.REVALIDATION_SECRET) {
      return NextResponse.json({ message: "Invalid secret" }, { status: 401 });
    }
    if (tag) revalidateTag(tag);
    revalidatePath("/");
    revalidatePath("/category/[slug]", "page");
    return NextResponse.json({ revalidated: true, now: Date.now() });
  }
  ```
- Django Backend me `AdminProductDetailView.put` aur `AdminProductListView.post` me Next.js webhook call trigger karein taaki Admin me save hote hi Storefront par 0-second me naya product live ho jaye!

---

## 5. Summary & Recommendation

1. **Abhi kya chal raha hai:**
   - Homepage par code me **`limit: 5`** likha hua hai isliye 8 me se 5 dikhte hain.
   - Baki 3 dekhne ke liye user ko **"View All"** (`/category/men`) par jana padta hai.
2. **Karein kya:**
   - Agar aap chahte hain ki Men ke sare 8 products **homepage par hi dikhein**, toh hum `src/app/page.tsx` me `limit: 5` ko badha kar `limit: 8` ya `limit: 10` kar denge.
   - Sath hi Admin aur Storefront ki categories ko sync kar denge taaki future me koi bhi active product hide na ho.
