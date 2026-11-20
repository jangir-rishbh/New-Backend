# Single Product vs. Variable Product Architecture & Flow Plan

> **System Target:** Ma Baba Admin Panel (`E:\admin\admin`) & Django REST Framework (`E:\django-backend`)  
> **Author:** Antigravity AI Engine & Store Architect  
> **Status:** Architecture Proposal & Design Plan  

---

## 1. Executive Summary & Core Objective

Aapka requirement hai ki jab Admin "+ Add Product" par click kare, toh sabse pehle **2 Options** dikhne chahiye:
1. **Single Product (Simple / Single SKU):** Standalone product jisme koi size ya color variation nahi hota (e.g. Free Size Shawl, Belt, Wallet, Sunglasses, Handbag, Single-fit Kurta).
2. **Variable Product (Configurable / Multi-SKU):** Fashion & apparel product jisme alag-alag **Sizes** (S, M, L, XL, XXL) aur **Colors** (Navy Blue, Maroon, White) hote hain, jinka stock aur price alag ho sakta hai.

Yeh document dono product types ke liye:
- Kahan aur kaise selection popup aayega.
- **Single Product** me kaun-kaun si fields aur images aayengi.
- **Variable Product** me kaun-kaun si fields, color-wise images, aur variant matrix table aayegi.
- Dono ke liye progressive wizard steps (Category $\rightarrow$ Photos $\rightarrow$ Details) ka exact flow kya hoga.

---

## 2. Product Type Selection: Where & How It Appears

### Best UX Approach: "Step 0 - Product Type Selection Modal"
Jab owner "+ Add Product" button par click karta hai, toh ek elegant, high-contrast modal open hoga jisme 2 visual interactive cards honge:

```
+-----------------------------------------------------------------------------------+
|                        ✨ Select Product Listing Type                             |
|          Choose how you want to structure your catalog listing                    |
+-----------------------------------------------------------------------------------+
|                                         |                                         |
|   📦 Single Product                     |   🎨 Variable Product                   |
|   -----------------                     |   --------------------                  |
|   • Standalone single item              |   • Multi-attribute apparel             |
|   • Single price, single stock & SKU    |   • Multiple Sizes & Color variants     |
|   • 1 Unified Photo Studio (4 angles)   |   • Separate photos per Color           |
|   • Best for: Bags, Belts, Accessories, |   • Individual stock & SKU per variant  |
|     Free Size Shawls, Perfumes          |   • Best for: T-Shirts, Shirts, Kurta,  |
|                                         |     Jeans, Trousers, Sarees             |
|                                         |                                         |
|   [ Select Single Product → ]           |   [ Select Variable Product → ]         |
+-----------------------------------------------------------------------------------+
```

---

## 3. Deep-Dive: Single Product Architecture

### A. Concept
Single Product me **koi attribute matrix nahi hoti**. Ek hi item hai, ek hi SKU, ek hi inventory count, aur ek hi set of photos.

### B. Image Slots Architecture (Single Unified Media Studio)
Single product ke liye hamara standard **3:4 Portrait Photo Studio** use hoga jisme 4 dedicated angles honge:

| Slot # | Angle Name | Requirement | Purpose |
|---|---|---|---|
| **Slot 1** | **Front Hero Angle** | **Mandatory** | Main catalog listing image & search thumbnail. |
| **Slot 2** | **Back Angle** | Optional (Recommended) | Product ka pichhla hissa dikhane ke liye. |
| **Slot 3** | **Side / Model Angle** | Optional | Fit, posture, aur silhouette dikhane ke liye. |
| **Slot 4** | **Fabric / Texture Detail** | Optional | Zoomed-in fabric texture, stitching, ya embroidery. |
| **Extra** | **Product Video URL** | Optional | YouTube/Vimeo ya CDN MP4 clip. |

### C. Fields Specification for Single Product

```
1. BASIC INFORMATION
   ├── Product Title / Name (e.g. "Genuine Leather Formal Belt")
   ├── Slug (Auto-generated, editable)
   ├── Category Path (Locked via 3-Tier Wizard: e.g. Men > Accessories > Belts)
   ├── Brand (e.g. "Ma Baba" / Custom)
   └── Listing Status (Draft / Active)

2. PRICING & PROFIT DESK
   ├── MRP (Maximum Retail Price, e.g. ₹1,499)
   ├── Selling Price (Discounted Offer Price, e.g. ₹699)
   ├── Cost Price (Owner's purchase cost, e.g. ₹320)
   └── Auto-calculated: Discount % (53% OFF) & Owner Gross Margin (₹379 / 54.2%)

3. INVENTORY & STOCK
   ├── Master SKU (e.g. "MB-BELT-BLK-01")
   ├── Stock Quantity (e.g. 150 units)
   ├── Low Stock Threshold Alert (e.g. Alert when < 10)
   └── Stock Status (In Stock / Out of Stock)

4. APPAREL / PRODUCT SPECIFICATIONS (Dynamic according to category)
   ├── Material / Fabric (e.g. "100% Genuine Full Grain Leather")
   ├── Pattern (e.g. "Solid", "Textured")
   ├── Package Contents (e.g. "1 Belt, 1 Warranty Card, 1 Box")
   └── Dimensions & Weight (Weight: 250g, Length: 120cm, Width: 3.5cm)

5. COMPLIANCE, TAX & SHIPPING
   ├── HSN Code (Auto-primed by category: e.g. "4203")
   ├── GST Rate (e.g. 18%)
   ├── Tax Included in Price (Toggle: Yes/No)
   ├── Shipping Class (Standard / Express)
   └── Return & Exchange Policy (e.g. "7 Days Easy Replacement")

6. STOREFRONT DESCRIPTION & SEO
   ├── Key Bullet Highlights (3-5 quick bullet points)
   ├── Detailed Rich-text Description
   └── Meta Title & Meta Description
```

---

## 4. Deep-Dive: Variable Product Architecture

### A. Concept
Variable Product ek **Master Parent Product** hota hai jiske andar multiple **Child Variants** hote hain.  
Fashion e-commerce (Myntra, Zara, Meesho, Flipkart) ka golden standard yeh hai:
> **Photos Color ke hisaab se upload hoti hain, aur Sizes Inventory/Stock ke hisaab se track hoti hain.**

### B. Image Slots Architecture for Variable Product (Color-Wise Photo Galleries)

Variable Product me images pure product ke liye ek jaise nahi hoti. Agar T-shirt **Navy Blue**, **Maroon**, aur **White** me available hai:
- Customer jab **Navy Blue** color chip par click karega, storefront carousel par Navy Blue T-shirt ki Front, Back, aur Texture photos aani chahiye!
- Jab **White** par click karega, tab White T-shirt ki photos aani chahiye!

#### Color-Wise Media Matrix Structure:
1. **Global Master Thumbnail:**
   - Catalog listing aur default search card ke liye 1 Primary Hero Image.
2. **Per-Color Fashion Photo Studios:**
   - Har added Color ke liye ek dedicated 3:4 portrait card milta hai jisme 4 slots hote hain:
     ```
     [Color 1: Navy Blue] 🎨 Hex: #000080
       ├── Slot 1: Front Hero (Navy Blue) [Required]
       ├── Slot 2: Back Angle (Navy Blue)
       ├── Slot 3: Side Model (Navy Blue)
       └── Slot 4: Fabric Texture (Navy Blue)

     [Color 2: White] 🎨 Hex: #FFFFFF
       ├── Slot 1: Front Hero (White) [Required]
       ├── Slot 2: Back Angle (White)
       ├── Slot 3: Side Model (White)
       └── Slot 4: Fabric Texture (White)

     [Color 3: Maroon] 🎨 Hex: #800000
       ├── Slot 1: Front Hero (Maroon) [Required]
       ├── Slot 2: Back Angle (Maroon)
       ├── Slot 3: Side Model (Maroon)
       └── Slot 4: Fabric Texture (Maroon)
     ```

### C. Fields Specification for Variable Product

```
1. MASTER BASIC INFORMATION (Parent Level)
   ├── Master Product Name (e.g. "Men Slim Fit 100% Cotton Polo T-Shirt")
   ├── Slug (e.g. "men-slim-fit-cotton-polo-tshirt")
   ├── Category Path (Locked via 3-Tier Wizard: Men > Topwear > Polos)
   ├── Master Brand ("Ma Baba")
   └── Listing Status (Draft / Active)

2. VARIATION ATTRIBUTES DEFINITION
   ├── Attribute 1: Colors (Multi-select / Add Custom)
   │     └── e.g. [ Navy Blue (#000080), Maroon (#800000), White (#FFFFFF) ]
   └── Attribute 2: Sizes (Auto-primed from Category Preset)
         └── e.g. [ S, M, L, XL, XXL ]

3. VARIANT MATRIX TABLE (Combinations Grid - 3 Colors x 5 Sizes = 15 Variants)
   For EACH Variant Row:
   ├── Color Thumbnail (Auto-linked to that color's Front Hero photo)
   ├── Color Name & Size Tag (e.g. "Navy Blue / M")
   ├── Unique Variant SKU (Auto-generated: e.g. "MB-POLO-NVY-M")
   ├── MRP (Default from master, editable per variant)
   ├── Selling Price (Default from master, editable per variant)
   ├── Cost Price (Optional, for profit per variant)
   ├── Stock Quantity (e.g. 25 units in Navy-M, 10 units in White-XL)
   ├── Low Stock Threshold (e.g. 5)
   └── Variant Status (Active / Disabled)

   * Bulk Actions Bar:
     ├── "Apply Same Price to All" (e.g. All ₹599)
     ├── "Apply Same MRP to All" (e.g. All ₹1,299)
     └── "Bulk Stock Fill" (e.g. 20 each)

4. COMMON PRODUCT SPECIFICATIONS (Shared by all variants)
   ├── Fabric / Material (e.g. "100% Pique Cotton")
   ├── Fit (e.g. "Slim Fit")
   ├── Neck (e.g. "Polo Collar")
   ├── Sleeve (e.g. "Half Sleeve")
   ├── Pattern (e.g. "Solid")
   └── Wash Care Instructions (e.g. "Machine wash cold, tumble dry low")

5. MASTER TAX & SHIPPING (Shared by all variants)
   ├── HSN Code (e.g. "6105")
   ├── GST Rate (e.g. 5% or 12%)
   ├── Package Dimensions & Weight (e.g. 220g)
   └── Return Policy (e.g. "7 Days Replacement")

6. STOREFRONT DESCRIPTION & SEO
   ├── Bullet Highlights
   ├── Detailed Description
   └── SEO Meta Tags
```

---

## 5. Comparison Matrix: Single vs. Variable Product

| Feature / Aspect | Single Product (Simple) | Variable Product (Configurable) |
|---|---|---|
| **Typical Target** | Belts, Wallets, Shawls, Perfumes, Caps | Shirts, T-Shirts, Kurta, Jeans, Shoes |
| **SKU Count** | Exactly 1 Master SKU | Multiple SKUs ($Colors \times Sizes$) |
| **Stock Tracking** | Single overall stock count | Granular stock count per Size & Color |
| **Pricing** | Single Selling Price & MRP | Base price with option for variant-level override (e.g. 3XL +₹100) |
| **Image Upload** | 1 Photo Studio (Front, Back, Side, Texture) | Master Hero + Dedicated Photo Studio per Color |
| **Storefront UX** | Direct "Add to Cart" button | Customer must pick Color chip & Size pill before adding to cart |
| **Complexity** | Fast & lightweight (30 seconds to list) | Detailed matrix with multi-color galleries |

---

## 6. Progressive Wizard Flow Comparison

### Flow A: Single Product Wizard
```mermaid
flowchart LR
    A["Click + Add Product"] --> B["Select 'Single Product'"]
    B --> C["Step 1: Category Wizard (L1 > L2 > L3)"]
    C --> D["Step 2: Single Photo Studio (4 Portrait Slots)"]
    D --> E["Step 3: Single Product Details (Price, Stock, Specs)"]
    E --> F["🚀 Publish Single Product"]
```

### Flow B: Variable Product Wizard
```mermaid
flowchart LR
    A["Click + Add Product"] --> B["Select 'Variable Product'"]
    B --> C["Step 1: Category Wizard (L1 > L2 > L3)"]
    C --> D["Step 2: Color Studio (Define Colors & Upload Photos per Color)"]
    D --> E["Step 3: Variant Matrix (Sizes, Stock per Variant, Bulk Pricing)"]
    E --> F["🚀 Publish Variable Product"]
```

---

## 7. Recommended Implementation Architecture

### Phase 1: Product Type Selector Modal (`ProductTypeModal.tsx`)
Jab user `+ Add Product` par click kare, toh ek quick high-converting modal open hoga jisme:
- **Card 1: Single Product** (`isVariableProduct: false`)
- **Card 2: Variable Product** (`isVariableProduct: true`)
Selection hone ke baad wizard Step 1 (Category Selection) me move karega.

### Phase 2: Dynamic Step 2 (Photo Studio)
- Agar **Single Product** hai:
  - Existing `PhotoStudioStep.tsx` render hoga (1 set of 4 slots: Front, Back, Side, Texture).
- Agar **Variable Product** hai:
  - `ColorPhotoStudioStep.tsx` render hoga:
    - User color pills select/add karega (e.g. Navy Blue, Maroon).
    - Har color ke liye tab / card hoga jisme us color ke 4 slots upload honge.

### Phase 3: Dynamic Step 3 (Workbench)
- Agar **Single Product** hai:
  - Section 2 (Pricing) me single Price/MRP inputs.
  - Section 3 (Inventory) me single SKU aur Stock input.
  - Section 4 (Variants) automatically **hidden / disabled** rahega.
- Agar **Variable Product** hai:
  - Section 2 (Pricing) me Base Price.
  - Section 4 (Variants) prominently open rahega jisme hamara existing `VariationTable` aur `GarmentSizePresets` render honge, jisme har variant ka apna SKU aur Stock count hoga.

---

## 8. Summary of Suggestions

1. **Keep Step 0 Modal Fast:** Card par click karte hi bina kisi extra delay ke category wizard open hona chahiye.
2. **Color-Wise Photos for Variable Products:** Fashion industry standard ke mutabiq photos Color ke hisaab se honi chahiye taaki storefront par customer jab color badle toh kapde ka color live change ho sake.
3. **Smart Size Matrix:** Variable product me sizes auto-prime honge (T-shirt ke liye S-3XL, Jeans ke liye 28-38), jisse owner ko manually size type na karna pade.
4. **All English UI Labels:** UI me sabhi labels clear English me rahenge jaise user ne instruct kiya hai.
