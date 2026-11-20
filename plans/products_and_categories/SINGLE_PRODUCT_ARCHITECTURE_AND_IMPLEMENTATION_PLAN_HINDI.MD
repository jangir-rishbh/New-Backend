# सिंगल प्रोडक्ट (Single Product) आर्किटेक्चर एवं इम्प्लीमेंटेशन प्लान

---

## 1. मुख्य उद्देश्य और कार्यप्रणाली (Executive Summary & Objective)

हमारे ई-कॉमर्स फैशन और अपैरल कैटलॉग में, जब एडमिन **Single Product** (एकल उत्पाद) चुनता है, तो पूरा फॉर्म सिंगल प्रोडक्ट के अनुसार डायनामिक हो जाएगा। 

### मुख्य विशेषताएँ:
1. **एक ही कलर (Single Colour Only)**: प्रोडक्ट में केवल **1 कलर** चुना जाएगा (जो कैटेगरी में असाइन किए गए `Colour` वेरिएबल से आएगा, जैसे `Black`)।
2. **उपलब्ध साइज़ (Available Sizes)**: कैटेगरी में असाइन किए गए साइज़ वेरिएबल (जैसे `Clothing Size`: S, M, L, XL, XXL) से साइज़ के चेक करने वाले बटन (Pills) दिखेंगे। एडमिन इस प्रोडक्ट के लिए उपलब्ध साइज़ चुनेगा।
3. **साइज़-वाइज़ इन्वेंटरी, प्राइसिंग एवं माप टेबल (Size-wise Table)**:
   पुराने अलग-अलग Pricing और Stock फील्ड्स की जगह एक पूरी टेबल खुलेगी जिसमें:
   $$\text{कॉलम्स: साइज़} \mid \text{SKU} \mid \text{MRP (₹)} \mid \text{Selling Price (₹)} \mid \mathbf{\text{Cost Price (₹)}} \mid \text{Stock} \mid \mathbf{\text{[कैटेगरी से आने वाले माप कॉलम्स]}} \mid \text{हटाएं}$$
4. **स्टॉक के पास कैटेगरी से आने वाले माप कॉलम्स (Size Measurement Columns)**:
   कैटेगरी के आधार पर साइज़ टेबल में स्टॉक के बगल में माप के अतिरिक्त कॉलम्स दिखेंगे (जैसे टी-शर्ट के लिए `Chest (inch)`, `Length (inch)`, `Shoulder (inch)` और जीन्स के लिए `Waist (inch)`, `Inseam (inch)`)।
5. **1-क्लिक क्विक बल्क फिल (Quick Bulk Fill Bar)**:
   सभी साइज़ में एक-एक करके रेट न भरना पड़े, इसके लिए ऊपर एक टूल रहेगा—एक बार MRP, Selling Price, Cost Price, और Stock डालकर "सभी साइज़ पर लागू करें" दबाने से पूरी टेबल भर जाएगी। एडमिन किसी खास साइज़ (जैसे XL) का रेट अलग कर सकेगा।
6. **प्रोडक्ट मीडिया (Product Media)**:
   केवल इसी 1 कलर की सामान्य फोटो गैलरी (Front, Back, Side, Angles) रहेगी। अलग-अलग कलर वाले टैब नहीं होंगे।
7. **टैग्स और फिल्टर्स (Tags & Filters)**:
   कैटेगरी में जो मास्टर एट्रीब्यूट्स असाइन हैं (जैसे `Fabric`, `Fit`, `Pattern`, `Neck Type`, `Sleeve Type`, `Occasion`), वे डायनामिक चिप्स बनकर आएँगे।
8. **दायरा (Scope)**: यह केवल **Single Product** चुनने पर ही लागू होगा। (Variable Product को हम इसके बाद करेंगे)।

---

## 2. दो अलग-अलग कंट्रोल्स की कार्यप्रणाली (Two Distinct Category Controls)

कैटेगरी से 2 प्रकार के एट्रीब्यूट्स/फ़ील्ड्स आते हैं, और दोनों का अलग-अलग कंट्रोल रहेगा:

### कंट्रोल 1: साइज़ टेबल माप कॉलम्स (Size Measurement Columns Control)
* **यह क्या है**: वे माप जो **हर साइज़ के हिसाब से बदलते हैं** (जैसे S का Chest 38, M का 40)। यह ग्राहकों के लिए साइज़ चार्ट (Size Chart) का काम करता है।
* **उदाहरण**:
  * *टॉपवियर (T-Shirts/Shirts)*: `Chest (inch)`, `Length (inch)`, `Shoulder (inch)`, `Sleeve Length (inch)`
  * *बॉटमवियर (Jeans/Trousers)*: `Waist (inch)`, `Inseam (inch)`, `Hip (inch)`
  * *जूते (Footwear)*: `Foot Length (cm)`, `Insole (cm)`
* **कहाँ मैनेज होगा**:
  * सब-कैटेगरी L3 एडिट फॉर्म (`CategoryFormModal.tsx`) में इसका अलग सेक्शन रहेगा: **"Size Table Measurement Columns"**।
  * एडमिन चेक करेगा कि इस कैटेगरी के प्रोडक्ट्स में कौन-से माप कॉलम्स टेबल में आने चाहिए।
  * जब प्रोडक्ट फॉर्म खुलेगा, तो वे कॉलम्स अपने-आप साइज़ टेबल में स्टॉक के बगल में दिखाई देंगे।

### कंट्रोल 2: प्रोडक्ट-लेवल एट्रीब्यूट्स (Tags & Filters Control)
* **यह क्या है**: वे विशेषताएँ जो **पूरे प्रोडक्ट पर एक समान लागू होती हैं** (साइज़ से उनका मतलब नहीं होता)।
* **उदाहरण**: `Fabric` (कॉटन), `Fit` (स्लिम फिट), `Pattern` (प्लेन), `Neck Type` (राउंड नेक), `Occasion` (कैजुअल)।
* **कहाँ मैनेज होगा**:
  * कैटेगरी में **"Applicable Attributes"** सेक्शन से मैनेज होगा।
  * प्रोडक्ट फॉर्म में यह **"Tags & Filters"** सेक्शन में डायनामिक बटन्स बनकर दिखेगा।

---

## 3. सिंगल प्रोडक्ट फॉर्म का UI लेआउट (User Interface)

### A. बेसिक इन्फॉर्मेशन + प्रोडक्ट कलर (Basic Info & Colour)
* Product Name, Auto URL Slug, 3-Level Category path, Brand, Product Type (Single Product).
* **Product Colour**: कैटेगरी के कलर में से केवल 1 कलर चुनने का विकल्प (स्विच/कलर स्वैच और कस्टम कलर के साथ)।

### B. उपलब्ध साइज़ सेलेक्टर (Available Sizes Selector)
* कैटेगरी के साइज़ वेरिएबल (जैसे `Clothing Size` $\rightarrow$ S, M, L, XL, XXL) से साइज़ के चेक करने वाले बटन्स दिखेंगे।
* एडमिन पिल्स पर क्लिक करके उपलब्ध साइज़ चुनेगा और नीचे साइज़ टेबल अपने-आप खुल जाएगी।

### C. साइज़-वाइज़ इन्वेंटरी, प्राइसिंग एवं माप टेबल (Size-wise Table)
* **कॉलम्स**: `Size` | `SKU` | `MRP (₹)` | `Selling Price (₹)` | `Cost Price (₹)` | `Stock` | `[माप कॉलम्स जैसे Chest/Length/Shoulder]` | `Action`
* **⚡ क्विक बल्क फिल**: 1 क्लिक में MRP, Selling Price, Cost Price, Stock सभी साइज़ में भर जाएगा।
* **लाइव सारांश**: कुल साइज़, कुल स्टॉक (जैसे 53 पीस), कुल लागत मूल्य (इन्वेस्टमेंट), और कीमत रेंज (₹399 – ₹449)।

### D. प्रोडक्ट मीडिया गैलरी (Product Media)
* केवल इसी 1 कलर के लिए सामान्य इमेज गैलरी (Front, Back, Side, Angles).

### E. टैग्स और फिल्टर्स (Tags & Filters)
* कैटेगरी के अनुसार मास्टर एट्रीब्यूट्स डायनामिक चिप्स बनकर दिखेंगे (`Fabric`, `Fit`, `Pattern`, `Neck Type`, `Sleeve Type`, `Occasion`).

### F. बाकी सेक्शन्स (कोई बदलाव नहीं)
* Description, Shipping & Delivery, Policies & Warranty, Tax, SEO पहले जैसे ही रहेंगे।

---

## 4. डेटाबेस और बैकएंड आर्किटेक्चर (Database Architecture)

1. **`products` टेबल**:
   * `is_variable = False` (सिंगल प्रोडक्ट)।
   * `selling_price`: न्यूनतम सेलिंग प्राइस (जैसे ₹399).
   * `mrp`: बेस MRP (जैसे ₹599).
   * `cost_price`: बेस कॉस्ट प्राइस (जैसे ₹180).
   * `stock`: सभी साइज़ के स्टॉक का कुल जोड़ (जैसे 53 पीस).
   * `sku`: मुख्य प्रोडक्ट SKU.
2. **`product_variants` एवं `variant_sizes` टेबल्स**:
   * साइज़ टेबल की हर रो डेटाबेस में वेरिएंट के रूप में सेव होगी, जिससे ग्राहक स्टोरफ्रंट पर अलग-अलग साइज़ को अलग-अलग रेट पर बिना किसी एरर के खरीद सकें।
3. **माप कॉलम्स का स्टोरेज (`size_measurements`)**:
   * साइज़ टेबल के चेस्ट, लेंथ, शोल्डर आदि माप JSON के रूप में सेव होंगे जो ग्राहक की स्क्रीन पर **Size Chart Table** बनाकर दिखाएगा।
4. **`product_filters` टेबल**:
   * प्रोडक्ट-लेवल की वैल्यूज (`fabric`, `fit`, `pattern`, `neck`, `sleeve`, `occasion`) सेव होंगी।

---

## 5. कार्य करने का चरणबद्ध रोडमैप (7 Phases Roadmap)

* **चरण 1 (Types & State)**: स्टेट में `singleProductColour`, `singleProductSizes` (Size, SKU, MRP, Price, Cost Price, Stock, Measurements) जोड़ना।
* **चरण 2 (Category Measurements Control)**: कैटेगरी L3 एडिट फॉर्म में **"Size Table Measurement Columns"** का अलग सेलेक्टर जोड़ना।
* **चरण 3 (Colour & Size Selectors)**: `SingleProductColourPicker.tsx` और `SingleProductSizeSelector.tsx` कॉम्पोनेन्ट्स तैयार करना।
* **चरण 4 (Size-wise Table with Dynamic Columns)**: `SingleProductSizePricingTable.tsx` बनाना जिसमें Cost Price, MRP, Price, Stock, माप कॉलम्स और Quick Bulk Fill bar हो।
* **चरण 5 (Dynamic Tags & Filters)**: `CategoryAttributesChips.tsx` बनाकर कैटेगरी के एट्रीब्यूट्स से डायनामिक चिप्स जोड़ना।
* **चरण 6 (ProductFormModal & Django Sync)**: सिंगल प्रोडक्ट मोड में इन सभी को सेट करना और बैकएंड `sync_product_variants` में सेव कराना।
* **चरण 7 (Testing & Verification)**: TypeScript कम्पाइलेशन चेक (`npx tsc --noEmit`), डेटाबेस वेरिफिकेशन, और नया सिंगल प्रोडक्ट बनाकर टेस्ट करना।
