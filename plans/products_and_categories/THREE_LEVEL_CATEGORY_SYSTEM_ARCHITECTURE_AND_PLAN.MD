# 🌲 3-लेवल केटेगरी सिस्टम आर्किटेक्चर एवं इम्प्लीमेंटेशन प्लान (3-Level Category Hierarchy Plan)

---

## 1. कार्यकारी सारांश (Executive Summary)

आधुनिक फैशन एवं गारमेंट्स ई-कॉमर्स प्लेटफॉर्म्स (जैसे Myntra, Tata CLiQ, और Ajio) में केवल 2 लेवल्स की केटेगरी पर्याप्त नहीं होती। कपड़ों की दुकान में ग्राहकों और एडमिन दोनों के लिए **3-लेवल केटेगरी सिस्टम (3-Tier Taxonomy)** होना अनिवार्य है:

- **लेवल 1 (Department / Main Category)**: `Men`, `Women`, `Kids`, `Footwear`, `Accessories`
- **लेवल 2 (Category Group / Subcategory)**: जैसे Men के अंदर `Topwear`, `Bottomwear`, `Ethnic & Traditional Wear`, `Winterwear`
- **लेवल 3 (Specific Garment Type / Leaf Item)**: जैसे Topwear के अंदर `T-Shirts`, `Polos`, `Casual Shirts`, `Formal Shirts`, `Sweaters`, `Sweatshirts & Hoodies`

इस दस्तावेज़ में शामिल है:
1. **3-लेवल केटेगरी का पूरा स्ट्रक्चर व वर्गीकरण** (Men, Women, Kids, Footwear, Accessories का सम्पूर्ण खाका)।
2. **डेटाबेस व बैकएंड आर्किटेक्चर** (Self-referential ORM, Recursive Tree API, और एंसेस्टर क्वेरीज़)।
3. **एडमिन केटेगरी सेक्शन (`/categories`) में 3-लेवल मैनेजमेंट** (3-लेवल ट्री व्यू, किसी भी लेवल पर सब-केटेगरी जोड़ने की सुविधा)।
4. **ऐड प्रोडक्ट में 3-टियर कैस्केडिंग सेलेक्टर** (Department > Group > Specific Item चुनते ही ऑटो-साइज़ व HSN ट्रिगर)।
5. **स्टोरफ्रंट पर प्रभाव** (मेगा-मेनू, ब्रेडक्रम्ब्स और पैरेंट केटेगरी पर क्लिक करने पर सभी चिल्ड्रेन के प्रोडक्ट्स दिखना)।

---

## 2. सम्पूर्ण 3-लेवल केटेगरी वर्गीकरण (Complete 3-Level Fashion Taxonomy)

Ma Baba Cloth Store के लिए प्रस्तावित 3-लेवल केटेगरी का पूरा चार्ट:

```
📁 LEVEL 1: MEN (पुरुष)
├── 📂 LEVEL 2: Topwear (ऊपरी वस्त्र)
│   ├── 📄 LEVEL 3: T-Shirts (टी-शर्ट्स)
│   ├── 📄 LEVEL 3: Polos (पोलो टी-शर्ट्स)
│   ├── 📄 LEVEL 3: Casual Shirts (कैज़ुअल शर्ट्स)
│   ├── 📄 LEVEL 3: Formal Shirts (फॉर्मल शर्ट्स)
│   ├── 📄 LEVEL 3: Sweaters & Cardigans (स्वेटर्स)
│   └── 📄 LEVEL 3: Sweatshirts & Hoodies (हुडीज)
│
├── 📂 LEVEL 2: Bottomwear (निचले वस्त्र)
│   ├── 📄 LEVEL 3: Jeans & Denims (जींस)
│   ├── 📄 LEVEL 3: Trousers & Chinos (ट्राउज़र्स / पैंट)
│   ├── 📄 LEVEL 3: Shorts & 3/4ths (शॉर्ट्स / निक्कर)
│   ├── 📄 LEVEL 3: Track Pants & Joggers (ट्रैक पैंट्स)
│   └── 📄 LEVEL 3: Cargo Pants (कारगो पैंट्स)
│
├── 📂 LEVEL 2: Ethnic & Traditional (पारंपरिक वस्त्र)
│   ├── 📄 LEVEL 3: Kurtas (कुर्ते)
│   ├── 📄 LEVEL 3: Kurta Sets & Pyjamas (कुर्ता-पायजामा सेट्स)
│   ├── 📄 LEVEL 3: Nehru & Ethnic Jackets (नेहरू / मोदी जैकेट्स)
│   ├── 📄 LEVEL 3: Sherwanis & Indo-Western (शेरवानी)
│   └── 📄 LEVEL 3: Dhotis & Lungis (धोती)
│
└── 📂 LEVEL 2: Innerwear & Loungewear (इनरवियर)
    ├── 📄 LEVEL 3: Boxers & Briefs (अंडरवियर / बॉक्सर)
    ├── 📄 LEVEL 3: Vests / Banians (बनियान)
    └── 📄 LEVEL 3: Night Suits & Pyjamas (नाइट सूट)

📁 LEVEL 1: WOMEN (महिलाएं)
├── 📂 LEVEL 2: Ethnic Wear (पारंपरिक व एथनिक परिधान)
│   ├── 📄 LEVEL 3: Kurtis & Tunics (कुर्ती व ट्यूनिक्स)
│   ├── 📄 LEVEL 3: Anarkali & Salwar Suits (अनारकली व सूट सेट्स)
│   ├── 📄 LEVEL 3: Sarees & Blouses (साड़ियां व ब्लाउज)
│   ├── 📄 LEVEL 3: Lehengas & Cholis (लहंगे)
│   └── 📄 LEVEL 3: Dupattas & Shawls (दुपट्टे व शॉल)
│
├── 📂 LEVEL 2: Western Wear (वेस्टर्न वियर)
│   ├── 📄 LEVEL 3: Tops & Blouses (टॉप्स)
│   ├── 📄 LEVEL 3: Dresses & Gowns (ड्रेसेज व गाउन)
│   ├── 📄 LEVEL 3: T-Shirts & Shirts (टी-शर्ट व शर्ट)
│   └── 📄 LEVEL 3: Jeans & Jeggings (जींस व जेगिंग्स)
│
└── 📂 LEVEL 2: Bottomwear (बॉटमवियर)
    ├── 📄 LEVEL 3: Palazzos & Shararas (प्लाज़ो व शरारा)
    ├── 📄 LEVEL 3: Leggings & Churidars (लेगिंग्स)
    └── 📄 LEVEL 3: Pants & Trousers (पैंट्स)

📁 LEVEL 1: KIDS (बच्चे)
├── 📂 LEVEL 2: Boys Clothing (लड़के)
│   ├── 📄 LEVEL 3: T-Shirts & Polos
│   ├── 📄 LEVEL 3: Shirts
│   ├── 📄 LEVEL 3: Jeans & Trousers
│   └── 📄 LEVEL 3: Ethnic Wear (Kurta Pyjama)
│
├── 📂 LEVEL 2: Girls Clothing (लड़कियां)
│   ├── 📄 LEVEL 3: Dresses & Frocks (फ्रॉक्स व ड्रेसेज)
│   ├── 📄 LEVEL 3: Tops & T-Shirts
│   ├── 📄 LEVEL 3: Lehenga Choli & Suits
│   └── 📄 LEVEL 3: Skirts & Shorts
│
└── 📂 LEVEL 2: Infants & Toddlers (0-2 वर्ष के शिशु)
    ├── 📄 LEVEL 3: Rompers & Baby Suits
    ├── 📄 LEVEL 3: Baby Sets (कपड़े के जोड़े)
    └── 📄 LEVEL 3: Winter Baby Wear

📁 LEVEL 1: FOOTWEAR (जूते-चप्पल)
├── 📂 LEVEL 2: Men's Footwear
│   ├── 📄 LEVEL 3: Casual Sneakers
│   ├── 📄 LEVEL 3: Formal Leather Shoes
│   ├── 📄 LEVEL 3: Ethnic Juttis & Mojaris
│   └── 📄 LEVEL 3: Sandals & Slippers
└── 📂 LEVEL 2: Women's Footwear
    ├── 📄 LEVEL 3: Flats & Bellies
    ├── 📄 LEVEL 3: Heels & Wedges
    ├── 📄 LEVEL 3: Ethnic Juttis
    └── 📄 LEVEL 3: Casual Shoes

📁 LEVEL 1: ACCESSORIES (एक्सेसरीज)
├── 📂 LEVEL 2: Men's Accessories
│   ├── 📄 LEVEL 3: Belts & Wallets
│   ├── 📄 LEVEL 3: Watches
│   └── 📄 LEVEL 3: Sunglasses
└── 📂 LEVEL 2: Women's Accessories
    ├── 📄 LEVEL 3: Handbags & Clutches
    ├── 📄 LEVEL 3: Bangles & Jewellery
    └── 📄 LEVEL 3: Scarves & Stoles
```

---

## 3. तकनीकी आर्किटेक्चर (Technical Architecture)

### 3.1 डेटाबेस मॉडल (Database Layer)
हमारे Django बैकएंड में `Category` मॉडल पहले से ही **Self-Referential ForeignKey** (`parent = models.ForeignKey('self', ...)`) का उपयोग करता है। 

```mermaid
erDiagram
    CATEGORY ||--o{ CATEGORY : "parent_id (children)"
    CATEGORY ||--o{ PRODUCT : "category_id"
    
    CATEGORY {
        bigint id PK
        text name "उदा. T-Shirts"
        varchar slug UK "उदा. men-topwear-tshirts"
        text description
        text image_url
        bigint parent_id FK "लेवल 2 या लेवल 1 की ID"
        int sort_order
        boolean show_on_home
        boolean is_active
        datetime created_at
    }
```

- **लेवल 1**: `parent_id IS NULL` (उदा. `Men`, ID 1)
- **लेवल 2**: `parent_id = 1` (उदा. `Topwear`, ID 101, जिसका पैरेंट `Men` है)
- **लेवल 3**: `parent_id = 101` (उदा. `T-Shirts`, ID 1001, जिसका पैरेंट `Topwear` है)

> **फायदा**: डेटाबेस में कोई नई टेबल बनाने की आवश्यकता नहीं है! वही टेबल 3-लेवल (और आवश्यकता पड़ने पर भविष्य में 4-लेवल) को भी सपोर्ट करती है।

---

### 3.2 बैकएंड ट्री सीरियलाइज़ेशन (`routes/categories/views.py`)
वर्तमान में बैकएंड केवल 1-लेवल चिल्ड्रेन जोड़ता है। इसे **पूर्ण 3-लेवल रिकर्सिव ट्री** में बदला जाएगा:

```python
# रिकर्सिव 3-लेवल ट्री बिल्डर
def build_category_tree(categories_list, parent_id=None, current_depth=1):
    tree = []
    items = [c for c in categories_list if c["parentId"] == parent_id]
    for item in items:
        node = dict(item)
        node["level"] = current_depth
        # यदि लेवल < 3 है, तो इसके बच्चे खोजें
        if current_depth < 3:
            node["children"] = build_category_tree(categories_list, parent_id=item["id"], current_depth=current_depth + 1)
        else:
            node["children"] = []
        tree.append(node)
    return tree
```

---

## 4. एडमिन केटेगरी मैनेजमेंट सेक्शन (`/categories`) में 3-लेवल डिज़ाइन

एडमिन पैनल के `/categories` पेज को 3-लेवल में इस प्रकार प्रदर्शित किया जाएगा:

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│  📁 Men (लेवल 1: मुख्य विभाग)               [Active] [Home: ✓] [+ Subcategory] [Edit] [Del]│
├────────────────────────────────────────────────────────────────────────────────────────┤
│     ├── 📂 Topwear (लेवल 2: ग्रुप)                     [+ Subcategory] [Edit] [Del]     │
│     │     ├── 📄 T-Shirts (लेवल 3: प्रॉडक्ट टाइप)                   [Edit] [Del]        │
│     │     ├── 📄 Polos                                             [Edit] [Del]        │
│     │     ├── 📄 Casual Shirts                                     [Edit] [Del]        │
│     │     ├── 📄 Formal Shirts                                     [Edit] [Del]        │
│     │     ├── 📄 Sweaters                                          [Edit] [Del]        │
│     │     └── 📄 Sweatshirts & Hoodies                             [Edit] [Del]        │
│     │                                                                                  │
│     ├── 📂 Bottomwear (लेवल 2: ग्रुप)                  [+ Subcategory] [Edit] [Del]     │
│     │     ├── 📄 Jeans & Denims                                    [Edit] [Del]        │
│     │     ├── 📄 Trousers & Chinos                                 [Edit] [Del]        │
│     │     └── 📄 Shorts & 3/4ths                                   [Edit] [Del]        │
│     │                                                                                  │
│     └── 📂 Ethnic & Traditional (लेवल 2: ग्रुप)        [+ Subcategory] [Edit] [Del]     │
│           ├── 📄 Kurtas                                            [Edit] [Del]        │
│           ├── 📄 Kurta Sets & Pyjamas                              [Edit] [Del]        │
│           └── 📄 Nehru Jackets                                     [Edit] [Del]        │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

### केटेगरी फॉर्म मोडल (`CategoryFormModal.tsx`) में सुधार:
- जब मालिक नई केटेगरी बनाएगा, तो पैरेंट केटेगरी ड्रॉपडाउन में **2 स्तर के विकल्प** दिखेंगे:
  - `[ None (शीर्ष स्तर — लेवल 1 Main Category) ]`
  - `📁 Men (लेवल 1)` ➔ इसके अंदर बनेगा तो लेवल 2 कहलाएगा।
  - `  └── 📂 Men > Topwear (लेवल 2)` ➔ इसके अंदर बनेगा तो लेवल 3 कहलाएगा।
  - `  └── 📂 Men > Bottomwear (लेवल 2)`
  - `📁 Women (लेवल 1)`
  - `  └── 📂 Women > Ethnic Wear (लेवल 2)`

---

## 5. ऐड प्रोडक्ट (Add Product) में 3-टियर कैस्केडिंग सेलेक्टर

ऐड प्रोडक्ट फॉर्म (`CategorySelector.tsx`) में 3 स्टेप्स का कैस्केडिंग सेलेक्टर दिया जाएगा:

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ 📁 3-लेवल केटेगरी चयन (Category Hierarchy)                                            │
│                                                                                        │
│ [ 1. मुख्य विभाग (Level 1) ]    [ 2. ग्रुप (Level 2) ]     [ 3. प्रॉडक्ट प्रकार (Level 3) ]│
│ ┌──────────────────────────┐   ┌───────────────────────┐   ┌──────────────────────────┐│
│ │ Men                      │ ➔ │ Topwear               │ ➔ │ Casual Shirts            ││
│ └──────────────────────────┘   └───────────────────────┘   └──────────────────────────┘│
│                                                                                        │
│ 🏷️ पूरा पाथ: Men > Topwear > Casual Shirts                                            │
│ ⚡ ऑटो-प्रीसेट लागू: Chest Sizes (S-36, M-38, L-40, XL-42, XXL-44) | HSN 6205 | 5% GST  │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

### लेवल 3 चुनते ही ऑटो-प्रीसेट्स:
1. **Casual Shirts चुना** ➔ साइज़ M-XXL (शर्ट कॉलर, कॉटन/लिनन फैब्रिक चिप्स, HSN 6205)।
2. **Jeans चुना** ➔ कमर के साइज़ 28, 30, 32, 34, 36, 38 (डेनिम फैब्रिक, स्लिम/रेगुलर फिट, HSN 6203)।
3. **Kurtas चुना** ➔ साइज़ M-XXL (मैंडेरिन कॉलर, एथनिक वियर, HSN 6211)।
4. **Sarees चुना** ➔ साइज़ Free Size (सिल्क/जॉर्जेट, HSN 5407)।
5. **Kids T-Shirts चुना** ➔ उम्र 2-3Y, 4-5Y, 6-7Y, 8-9Y।

---

## 6. स्टोरफ्रंट (Storefront) पर 3-लेवल केटेगरी का व्यवहार

जब ग्राहक वेबसाइट (`ma-baba.com`) पर आएगा:

1. **मेगा-मेनू (Desktop Navigation)**:
   - ग्राहक ने `Men` पर कर्सर रखा ➔ एक बड़ा आकर्षक मेनू खुलेगा जिसमें `Topwear`, `Bottomwear`, `Ethnic Wear` के अलग-अलग कॉलम होंगे और हर कॉलम के नीचे उनके लेवल 3 आइटम्स (`T-Shirts`, `Jeans`, `Kurtas`) लिस्ट होंगे।
2. **स्मार्ट पैरेंट फ़िल्टरिंग (Parent Category Query)**:
   - यदि ग्राहक केवल **"Topwear" (लेवल 2)** पर क्लिक करता है, तो बैकएंड Topwear के सभी लेवल 3 बच्चों (`T-Shirts`, `Polos`, `Shirts`, `Sweaters`) के सभी प्रोडक्ट्स एक साथ दिखाएगा!
   - यदि ग्राहक **"Casual Shirts" (लेवल 3)** पर क्लिक करता है, तो सिर्फ कैजुअल शर्ट्स दिखेंगी।
3. **ब्रेडक्रम्ब्स (Breadcrumbs)**:
   - प्रोडक्ट पेज पर पूरा पाथ दिखेगा:  
     `होम > पुरुष (Men) > टॉपवियर (Topwear) > कैज़ुअल शर्ट्स (Casual Shirts) > खादी कॉटन स्ट्राइप्ड शर्ट`।

---

## 7. कार्यान्वयन योजना (Implementation Milestones)

| चरण (Milestone) | कार्य का विवरण | प्रभावित फाइलें |
| :--- | :--- | :--- |
| **चरण 1: सीमन (Seeding) व डेटा माइग्रेशन** | डेटाबेस में मानक 3-लेवल केटेगरी ट्री (Men, Women, Kids, Footwear, Accessories) इन्सर्ट करने की स्क्रिप्ट तैयार करना। | `E:\django-backend\seed_3level_categories.py` |
| **चरण 2: बैकएंड 3-लेवल ट्री API** | `CategoryTreeListView` को 3-लेवल रिकर्सिव ट्री रिटर्न करने के लिए अपडेट करना। | `routes\categories\views.py` |
| **चरण 3: एडमिन केटेगरी ट्री UI** | `CategoryTreeItem.tsx` को 3-लेवल रिकर्सिव/नेस्टेड लुक देना और सब-केटेगरी बटन जोड़ना। | `admin\src\components\categories\CategoryTreeItem.tsx` |
| **चरण 4: केटेगरी मोडल में पैरेंट चयन** | `CategoryFormModal.tsx` में लेवल 1 और लेवल 2 दोनों को पैरेंट चुनने की सुविधा देना। | `admin\src\components\categories\CategoryFormModal.tsx` |
| **चरण 5: ऐड प्रोडक्ट में 3-टियर सेलेक्टर** | `CategorySelector.tsx` में Department ➔ Group ➔ Item के 3 कैस्केडिंग ड्रॉपडाउन लगाना। | `admin\src\components\products\ProductFormModal\CategorySelector.tsx` |
| **चरण 6: पैरेंट फ़िल्टरिंग क्वेरी** | जब स्टोरफ्रंट पर लेवल 2 चुना जाए, तो उसके सभी लेवल 3 बच्चों के प्रोडक्ट्स लाने का ORM लॉजिक सुनिश्चित करना। | `routes\products\views.py` |

---

## 8. सुरक्षा एवं बैकवर्ड कम्पैटिबिलिटी

- **मौजूदा प्रोडक्ट्स सुरक्षित**: जिन पुराने प्रोडक्ट्स में पहले से `category_id` सेट है, वे किसी भी लेवल (लेवल 2 या लेवल 3) से मैप रहेंगे, कोई प्रोडक्ट गायब नहीं होगा।
- **Redis कैश इनवैलिडेशन**: केटेगरी में कोई भी बदलाव होते ही `invalidate_categories_cache()` और `invalidate_catalog_cache()` चलेगा।
- **शून्य स्कीमा माइग्रेशन रिस्क**: डेटाबेस की `categories` टेबल में `parent_id` पहले से मौजूद है, इसलिए डेटाबेस स्कीमा में किसी आल्टर (ALTER TABLE) की ज़रूरत नहीं पड़ेगी।
