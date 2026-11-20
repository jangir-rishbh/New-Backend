# Add Product Progressive Onboarding Wizard Plan
## 3-Step Flow: Category Selection ➔ Photo Studio ➔ Product Detail Editor Desk

---

## 1. Executive Summary & Vision (कार्यकारी सारांश)

वर्तमान में **"Add Product"** पर क्लिक करने पर एक विशालकाय फॉर्म खुलता है जिसमें 50+ इनपुट्स (कैटेगरी, मीडिया, प्राइसिंग, साइज़, टैक्स, एसईओ, इन्वेंट्री) एक साथ दिखाई देते हैं। यह स्टोर ओनर (मालिक) के लिए भ्रमित करने वाला और भारी (overwhelming) होता है।

आपकी सुझाई गई नई कार्यप्रणाली:
> **"Add Product पर क्लिक करें तो पहले 3-लेवल कैटेगरी चयन पैनल खुले ➔ कैटेगरी चुनने के बाद फोटो चयन/अपलोड स्क्रीन आए ➔ और उसके बाद ही प्रोडक्ट डिटेल पेज खुले।"**

यह कार्यप्रणाली आधुनिक ई-कॉमर्स दिग्गजों (**Meesho** और **Flipkart**) का मानक विक्रेता मॉडल (Standard Listing Flow) है। 

### इस प्रोग्रेसिव फ्लो के 4 मुख्य लाभ:
1. **शून्य भ्रम (Zero Cognitive Overload)**: मालिक को पहले सिर्फ 2-3 क्लिक में कैटेगरी चुननी है, फिर फोटो डालनी है, फिर बाकी डिटेल्स भरनी हैं।
2. **कैटेगरी-आधारित ऑटोमैटिक प्री-फिलिंग (Category-Driven Presets)**: जब स्टेप 1 में ही पता चल गया कि प्रोडक्ट `Men > Topwear > T-Shirts` है, तो स्टेप 3 में साइज़ ग्रिड अपने-आप `S, M, L, XL, XXL` सेट हो जाएगी (जींस का कमर साइज़ या फुटवियर का नंबर नहीं दिखेगा)।
3. **लाइव विजुअल अनुभव (Instant Visual Context)**: स्टेप 2 में फोटो अपलोड होते ही स्टेप 3 का **Live Mobile Storefront Preview** और **Fashion Media Slots** पहले से ही आपकी असली ड्रेस फोटो के साथ जीवंत दिखेंगे।
4. **एक्सीडेंटल गलतियों पर पूर्ण रोक**: बिना कैटेगरी या बिना मुख्य फोटो के कोई भी अधूरा प्रोडक्ट गलती से सबमिट नहीं हो सकेगा।

---

## 2. Flipkart व Meesho बेंचमार्क तुलना (Industry Benchmark)

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                              FLIPKART / MEESHO LISTING FLOW                            │
└────────────────────────────────────────────────────────────────────────────────────────┘

    [ Step 1: Category Tree ]         [ Step 2: Photo Studio ]        [ Step 3: Product Desk ]
   ┌──────────────────────────┐      ┌─────────────────────────┐     ┌────────────────────────┐
   │ 1. Department (Men)      │      │ • Front Hero (3:4)      │     │ • Product Title        │
   │ 2. Group (Topwear)       │ ───► │ • Back Angle            │ ──► │ • Owner Profit Desk    │
   │ 3. Leaf (T-Shirts)       │      │ • Side View             │     │ • Auto-preset Sizes    │
   │ [ Confirm & Proceed ➔ ]  │      │ • Fabric Texture        │     │ • 1-Click Publish      │
   └──────────────────────────┘      └─────────────────────────┘     └────────────────────────┘
```

| फ़ीचर | पुराना मोनोलिथिक तरीका | नया 3-स्टेप प्रोग्रेसिव विज़ार्ड (प्रस्तावित) |
|---|---|---|
| **शुरुआती स्क्रीन** | 10+ कार्ड्स और दर्जनों खाली इनपुट्स | साफ़-सुथरा 3-कॉलम कैटेगरी नेविगेटर |
| **कैटेगरी चयन** | फॉर्म के अंदर बीच में छिपा हुआ ड्रॉपडाउन | **स्टेप 1 (अनिवार्य व प्रमुख)** |
| **फोटो अपलोड** | फॉर्म के नीचे ढूँढना पड़ता था | **स्टेप 2 (3:4 एस्पेक्ट रेशियो एंगल स्लॉट्स)** |
| **साइज़ टेम्पलेट** | मैन्युअली चुनना पड़ता था | कैटेगरी के आधार पर **स्वतः लॉक व सक्रिय** |
| **लाइव प्रीव्यू** | बिना फोटो के डमी ग्रे बॉक्स दिखता था | स्टेप 3 खुलते ही **वास्तविक कपड़ों की फोटो के साथ लाइव** |
| **एडिट प्रोडक्ट** | जैसा था वैसा ही रहेगा | स्टेप 3 सीधे खुलेगा (कैटेगरी बदलने का बटन रहेगा) |

---

## 3. स्टेप-बाय-स्टेप यूआई/यूएक्स ब्लूप्रिंट (Step-by-Step Blueprint)

### स्टेप 1: 3-लेवल कैटेगरी चयन पैनल (Step 1: 3-Level Category Selector)
जब मालिक **"+ Add Product"** बटन दबाएगा, तो स्क्रीन पर एक साफ़, आधुनिक विज़ार्ड मॉडल खुलेगा:

```
┌───────────────────────────────────────────────────────────────────────────────────────────┐
│  Step 1 of 3: Select Product Category                           [X Close]                 │
│  Progress: [████████████░░░░░░░░░░░░░░░░░░░░░░░░] 33%                                     │
├───────────────────────────────────────────────────────────────────────────────────────────┤
│  🔍 Search Category (e.g. T-Shirts, Kurtas, Jeans, Footwear...)                          │
├──────────────────────────┬────────────────────────────┬───────────────────────────────────┤
│  DEPARTMENT (Level 1)    │  GROUP (Level 2)           │  LEAF CATEGORY (Level 3)          │
├──────────────────────────┼────────────────────────────┼───────────────────────────────────┤
│  📁 Men               ✓  │  📂 Topwear             ✓  │  🏷️ T-Shirts                  ✓  │
│  📁 Women                │  📂 Bottomwear             │  🏷️ Polos                         │
│  📁 Kids                 │  📂 Ethnic Wear            │  🏷️ Casual Shirts                 │
│  📁 Footwear             │  📂 Innerwear & Sleepwear  │  🏷️ Formal Shirts                 │
│  📁 Accessories          │  📂 Winterwear             │  🏷️ Sweatshirts                   │
└──────────────────────────┴────────────────────────────┴───────────────────────────────────┘
│  📌 Selected Path: Men > Topwear > T-Shirts                                               │
│                                                   [Cancel]  [Continue to Photos (Step 2) ➔]│
└───────────────────────────────────────────────────────────────────────────────────────────┘
```

- **3-कॉलम कैस्केडिंग लेआउट (Miller Columns / Cascade Tree)**:
  - कॉलम 1: Department (Men, Women, Kids, Footwear, Accessories)
  - कॉलम 2: Group (चयनित Department के अनुसार डायनामिकली लोड होगा, जैसे Topwear, Bottomwear)
  - कॉलम 3: Leaf Product Category (चयनित Group के अनुसार, जैसे T-Shirts, Polos)
- **सर्च बार (Smart Deep Search)**: यदि मालिक सीधे "T-Shirt" लिखे, तो नीचे तुरंत `Men > Topwear > T-Shirts` का ऑटो-सजेशन आ जाए और 1-क्लिक में तीनों लेवल सेलेक्ट हो जाएं।
- **कंटिन्यू बटन**: जब तक Level 3 सेलेक्ट नहीं होता, तब तक बटन डिसेबल रहेगा। Level 3 चुनते ही बटन पर्पल ग्रेडिएंट में अनलॉक हो जाएगा।

---

### स्टेप 2: फैशन मीडिया फोटो स्टूडियो (Step 2: Photo Studio Upload)
कैटेगरी लॉक होते ही स्मूथ स्लाइडिंग एनिमेशन के साथ स्टेप 2 खुलेगा:

```
┌───────────────────────────────────────────────────────────────────────────────────────────┐
│  Step 2 of 3: Upload Product Photos                             [X Close]                 │
│  Progress: [████████████████████████░░░░░░░░░░░░] 66%                                     │
│  📁 Category: Men > Topwear > T-Shirts  (Edit)                                            │
├───────────────────────────────────────────────────────────────────────────────────────────┤
│  3:4 Portrait Ratio (Recommended 1080 x 1440 px)                                          │
│                                                                                           │
│  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐     │
│  │ 🌟 Front Hero   │  │ 🔄 Back Angle   │  │ 👤 Side Model   │  │ 🔍 Texture Detail│     │
│  │    (Required)   │  │    (Optional)   │  │    (Optional)   │  │    (Optional)    │     │
│  │                 │  │                 │  │                 │  │                  │     │
│  │  [Uploaded Img] │  │   + Add Photo   │  │   + Add Photo   │  │   + Add Photo    │     │
│  │   ⭐ Main Photo │  │                 │  │                 │  │                  │     │
│  └─────────────────┘  └─────────────────┘  └─────────────────┘  └─────────────────┘     │
│                                                                                           │
│  💡 Drag and drop photos or click to browse. Reorder anytime.                             │
├───────────────────────────────────────────────────────────────────────────────────────────┤
│  [← Back to Categories]                           [Continue to Product Details (Step 3) ➔]│
└───────────────────────────────────────────────────────────────────────────────────────────┘
```

- **4 मुख्य एंगल स्लॉट्स**:
  1. Front Hero View (अनिवार्य — वेबसाइट पर सबसे पहले दिखेगा)
  2. Back Angle View (पीठ का कट और सिलाई)
  3. Side / Model View (फिटिंग और फॉल)
  4. Fabric Texture Close-up (कपड़े की बुनावट और धागे)
- **वैलिडेशन**: कम-से-कम **Front Hero Photo** अपलोड होना अनिवार्य है।
- **नेविगेशन**: मालिक जब चाहे `← Back to Categories` पर जाकर कैटेगरी बदल सकता है।

---

### स्टेप 3: प्रोडक्ट डिटेल व प्राइसिंग डेस्क (Step 3: Product Detail Editor Desk)
फोटो चुनते ही मालिक के सामने अंतिम और संपूर्ण **Product Detail Desk** खुलेगा:

```
┌───────────────────────────────────────────────────────────────────────────────────────────┐
│  Step 3 of 3: Product Details, Pricing & Inventory              [X Close]                 │
│  Progress: [████████████████████████████████████] 100%                                    │
├───────────────────────────────────────────────────────────────────────────────────────────┤
│  TOP SUMMARY BAR:                                                                         │
│  🏷️ Category: Men > Topwear > T-Shirts [Change]  │  📸 3 Photos Uploaded [Add More]       │
├───────────────────────────────────────────────────────┬───────────────────────────────────┤
│  LEFT / CENTER: THE OWNER WORKBENCH                   │  RIGHT: STICKY LIVE PREVIEW       │
│                                                       │                                   │
│  1. Basic Info:                                       │  ┌─────────────────────────────┐  │
│     • Title: [e.g. Men Pure Cotton Round Neck T-Shirt]│  │ 📱 Mobile Storefront Preview│  │
│     • Brand: [MA BABA]                                │  │                             │  │
│                                                       │  │     [Real Hero Photo]       │  │
│  2. Profit & Investment Intelligence Desk:            │  │                             │  │
│     • MRP: ₹999   • Sell Price: ₹499                  │  │ MA BABA                     │  │
│     • Cost Price: ₹220  ➔ Net Profit: +₹279/pc (55%)  │  │ Men Pure Cotton T-Shirt     │  │
│     • Customer Discount: 50% OFF                      │  │ ₹499  ₹999 (50% OFF)        │  │
│                                                       │  │ Sizes: S  M  L  XL  XXL     │  │
│  3. Auto-Primed Size & Stock Matrix:                  │  │ 🚚 Free Delivery            │  │
│     • Auto-Loaded: 👕 Kurta / Shirt Sizes (S to 3XL)  │  │ 🛡️ COD Available            │  │
│     • Bulk Stock: [ 20 ] [Apply to Enabled]           │  │ [ Add to Cart ]             │  │
│                                                       │  └─────────────────────────────┘  │
│  4. Apparel Quick Chips (No Typing):                  │                                   │
│     • Fabric: Cotton ✓   • Fit: Slim Fit ✓            │                                   │
│     • Neck: Round Neck ✓ • Pattern: Solid ✓           │                                   │
│                                                       │                                   │
│  5. Status: Active (Published on Storefront)          │                                   │
├───────────────────────────────────────────────────────┴───────────────────────────────────┤
│  [← Back to Photos]               [Save Draft]             [🚀 Publish Product to Storefront]│
└───────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 4. कैटेगरी-आधारित ऑटोमैटिक प्री-फिलिंग मैपिंग (Category Smart Presets)

जब मालिक स्टेप 1 में Level 3 कैटेगरी चुनता है, तो सिस्टम बैकग्राउंड में निम्नलिखित डिफ़ॉल्ट सेटिंग्स तुरंत लोड कर देगा:

| लेवल 3 कैटेगरी (उदा.) | साइज़ टेम्पलेट (Size Preset) | संबंधित स्पेक्स चिप्स (Apparel Chips) | टैक्स व रिटर्न डिफ़ॉल्ट |
|---|---|---|---|
| **T-Shirts / Shirts / Kurtas** | `👕 Kurta / Shirt Sizes` (S, M, L, XL, XXL) | Fabric: Cotton, Neck: Round/Polo, Fit: Regular | 5% GST, 7 Days Easy Return |
| **Jeans / Trousers / Shorts** | `👖 Jeans / Trouser Waist` (28, 30, 32, 34, 36...) | Fabric: Denim, Fit: Slim/Straight, Wash: Dark | 5% GST, Size Exchange Available |
| **Sarees / Dress Materials** | `🧣 Saree / Free Size` (Free Size) | Fabric: Silk/Georgette, Pattern: Zari/Printed | 5% GST, Free Delivery Eligible |
| **Kids Clothing** | `👶 Kids Age Sizes` (2-3Y, 4-5Y, 6-7Y, 8-9Y...) | Fabric: Pure Cotton, Occasion: Casual | 5% GST, Soft Feel Guaranteed |
| **Footwear / Shoes / Sandals** | `👟 Footwear / Shoes` (UK 6, 7, 8, 9, 10, 11) | Upper Material: Mesh/Leather, Sole: EVA/Rubber | 12% GST, Box Packing |

> [!TIP]
> **समय की भारी बचत**: मालिक को साइज़ टेम्पलेट या चिप्स मैन्युअली ढूंढने नहीं पड़ेंगे। कैटेगरी चुनते ही फॉर्म खुद को उस कपड़े के अनुरूप ढाल लेगा।

---

## 5. टेक्निकल आर्किटेक्चर (Technical Architecture)

### A. विज़ार्ड स्टेट मशीन (Wizard State Machine)
`ProductFormModal` में एक स्टेट वेरिएबल `step` रहेगा:
```typescript
type WizardStep = "category" | "media" | "details";
```

- **`modal === "add"`**:
  - प्रारंभ में `step = "category"`।
  - कैटेगरी कन्फर्म होने पर `step = "media"`।
  - फोटो अपलोड होने पर `step = "details"`।
- **`modal === "edit"`**:
  - पुराने प्रोडक्ट को एडिट करते समय यह सीधे `step = "details"` पर खुलेगा (ताकि मालिक को बार-बार पिछले स्टेप्स से न गुजरना पड़े)।
  - डिटेल्स पेज पर सबसे ऊपर एक छोटा **"Change Category"** बटन रहेगा, जिसपर क्लिक करके वे सीधे स्टेप 1 पर जा सकते हैं।

### B. डेटा फ्लो (Data Flow Between Steps)
1. **स्टेप 1 (CategorySelectorPanel)**:
   - आउटपुट: `categoryId: number`, `categoryPath: string`
   - यह `form.categoryId` और `form.categoryName` में सेट होता है।
2. **स्टेप 2 (PhotoStudioPanel)**:
   - आउटपुट: `media: MediaItem[]` (Front, Back, Side, Texture)
   - यह `form.media` में सेट होता है।
3. **स्टेप 3 (ProductDetailsDesk)**:
   - पिछले दोनों स्टेप्स का डेटा पहले से मौजूद रहता है।
   - मालिक केवल प्राइसिंग, स्टॉक और टाइटल भरकर **Save / Publish** करता है।

---

## 6. हमारे सुझाव (Recommendations for Peak Performance)

1. **स्मूथ प्रोग्रेस बार (Visual Stepper)**:
   - मोडल के शीर्ष पर 3 डॉट्स या बार: `1. Category ── 2. Photos ── 3. Details`।
   - पूरे किए गए स्टेप्स पर हरा चेकमार्क (`✓`) दिखे, जिससे मालिक कभी भी किसी पुराने स्टेप पर क्लिक करके वापस जा सके।
2. **कैटेगरी का रीसेंट/पॉपुलर सेक्शन**:
   - स्टेप 1 में सर्च के नीचे एक छोटा क्विक चिप्स बार:
     `🔥 अक्सर इस्तेमाल होने वाली: [Men > T-Shirts] [Women > Kurtis] [Men > Jeans]`
     मालिक 1-क्लिक में सबसे ज़्यादा बिकने वाली कैटेगरी चुन सकेगा।
3. **ऑटोमैटिक टाइटल सजेस्टर (Smart Title Assist)**:
   - जैसे ही मालिक ब्रांड और चिप्स (उदा. Cotton, Slim Fit) चुनता है, टाइटल इनपुट के पास एक छोटा बटन हो:
     `🪄 Auto Title: "MA BABA Men's Slim Fit Cotton T-Shirt"`
     मालिक का टाइपिंग का 80% समय बच जाएगा।
4. **लोकल ड्राफ्ट रिकवरी (Auto-save Protection)**:
   - यदि फोटो अपलोड करने के बाद गलती से ब्राउज़र रिफ्रेश हो जाए, तो ड्राफ्ट खोए नहीं।

---

## 7. इम्प्लीमेंटेशन प्लान (Step-by-Step Execution Plan)

```
┌──────────────────────────────────────────────────────────────────────────────┐
│                        IMPLEMENTATION EXECUTION STEPS                        │
└──────────────────────────────────────────────────────────────────────────────┘

  [Phase 1] Component Modularization
    ├── Create `CategoryWizardStep.tsx` (3-column Miller tree: L1 ➔ L2 ➔ L3)
    ├── Create `PhotoStudioStep.tsx` (Focus on Front Hero + Angle slots)
    └── Keep existing `ProductDetailsStep` as Stage 3

  [Phase 2] Wizard Controller in `ProductFormModal`
    ├── Add `currentStep` state ("category" | "media" | "details")
    ├── Top Stepper Bar with step indicator & back buttons
    └── Auto-preset size & tax injection upon Category confirmation

  [Phase 3] Integration & Verification
    ├── Test Add Product from scratch: L1 ➔ L2 ➔ L3 ➔ Upload Photo ➔ Details
    ├── Test Edit Product: opens directly in Details with Category Switcher
    ├── Run `npx tsc --noEmit` (0 errors)
    └── Verify live on admin portal
```
