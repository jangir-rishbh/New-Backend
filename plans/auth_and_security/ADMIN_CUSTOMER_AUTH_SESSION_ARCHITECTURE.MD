# Customer Storefront vs Admin Panel: Authentication & Session Architecture Report

---

## 📌 Executive Summary (समरी)

Jab aap **Customer Storefront** me superadmin se login karte hain aur uske baad **Admin Panel** kholte hain, to do cheezein hoti hain:
1. **Admin Panel fir se login mangta hai** (Auto-login nahi hota).
2. **Customer Storefront se logout karne par Admin Panel bhi logout ho jata hai** (ya Admin se logout karne par Customer bhi logout ho jata hai).

Ye issue **Same-Origin Cookie Clash** aur **LocalStorage Isolation** ke karan ho raha hai. Is document me hum detail me samjhenge ki:
- **Abhi backend aur browser me kya chal raha hai?**
- **Ye kyu ho raha hai? (Technical Root Cause)**
- **Hamara kya suggestion hai? (Industry Standards)**
- **Isko solve karne ke liye kya step-by-step badlav karne honge?**

---

## 🔍 1. Abhi Kya Ho Raha Hai? (Technical Root Cause)

Is issue ke peeche **4 mukhy technical kaaran** hain:

### A. Same Cookie Name (`mb_refresh_token`) Dono Apps Share Kar Rahi Hain
- Chahe aap **Customer Storefront** (`localhost:3000` ya `mababa.store`) me login karein ya **Admin Panel** (`localhost:3001` ya `admin.mababa.store`) me login karein:
- Dono apps ek hi backend endpoint `/api/auth/login` ko call karti hain.
- Backend dono ke browser me **ek hi naam ki cookie** set karta hai:
  $$\text{Cookie Name: } \texttt{mb\_refresh\_token}$$

```mermaid
flowchart TD
    subgraph Browser["Browser Context"]
        CustomerApp["Customer Storefront (Port 3000)"]
        AdminApp["Admin Panel (Port 3001)"]
        SharedCookie[("Cookie: mb_refresh_token<br/>(Domain: localhost / Path: /)")]
    end
    
    subgraph Backend["Django Backend (Port 8000)"]
        AuthLogin["/api/auth/login"]
        AuthLogout["/api/auth/logout"]
        DB[(PostgreSQL RefreshToken Table)]
    end

    CustomerApp -->|"1. Login Superadmin"| AuthLogin
    AuthLogin -->|"Sets Cookie Session A"| SharedCookie
    SharedCookie -->|"Session A Hash"| DB

    AdminApp -->|"2. Login Admin"| AuthLogin
    AuthLogin -->|"OVERWRITES Cookie Session B"| SharedCookie
    SharedCookie -->|"Session B Hash"| DB

    CustomerApp -->|"3. Logout Clicked"| AuthLogout
    AuthLogout -->|"Revokes Session B & DELETES Cookie"| SharedCookie
    AuthLogout -->|"Marks Revoked in DB"| DB
    
    AdminApp -.->|"4. Next Refresh Fails (401)"| AdminApp
    AdminApp -->|"FORCED LOGOUT"| AdminApp
```

---

### B. Admin Panel Pehle Bar Kholne Par Login Kyu Mangta Hai?
Aapne socha hoga ki jab superadmin customer side par login ho chuka hai, to admin panel ne automatically pehchan kyu nahi liya?
Iske do kaaran hain:

1. **LocalStorage Alag-Alag Port / Domain Par Isolate Hota Hai**:
   - Web browser ki security (Same-Origin Policy) ke mutabik:
     `http://localhost:3000` ka LocalStorage **100% alag** hota hai `http://localhost:3001` se.
   - Customer site login details store karti hai: `ma_baba_user` aur `ma_baba_session`.
   - Admin site login details dhoondti hai: `mb_admin_user`.
   - Jab aap Admin Panel kholte hain, to use `mb_admin_user` nahi milta.

2. **Admin Panel Cookie Check Kiye Bina Login Par Redirect Kar Deta Hai (`AdminShell/index.tsx`)**:
   Admin Panel ke code me ye logic laga hua hai:
   ```typescript
   // e:\admin\admin\src\layout\AdminShell\index.tsx
   async function verifyAdmin() {
     const user = getAdminUser(); // <-- LocalStorage se user check karta hai
     if (!user) {
       router.replace("/login"); // <-- Cookie check kiye bina turant /login bhej deta hai
       return;
     }
     ...
   }
   ```
   Aur `AdminAuthProvider.tsx` me:
   ```typescript
   useEffect(() => {
     if (getAdminUser()) { // <-- Agar LocalStorage me user nahi hai, to refresh request bhejta hi nahi!
       refreshAdminAuthToken();
     }
   }, []);
   ```
   **Nateeja:** Cookie browser me maujood hone ke bavjood Admin panel use read hi nahi karta aur seedha `/login` screen dikha deta hai!

---

### C. Ek Jagah Se Logout Karne Par Dusri Jagah Bhi Logout Kyu Ho Jata Hai?
Jab aap Customer Storefront par "Logout" button dabate hain:
1. Customer site backend ko request bhejti hai: `POST /api/auth/logout`.
2. Browser sath me `mb_refresh_token` cookie bhejta hai.
3. Django backend ka `LogoutView` do kaam karta hai:
   - **Database me session revoke karta hai**: `revoke_session_by_token(raw_token)` $\rightarrow$ DB me `revoked_at = now()` ho jata hai.
   - **Browser se cookie delete karta hai**: `response.delete_cookie("mb_refresh_token")`.
4. Ab Admin Panel par jo user baitha tha:
   - Uski in-memory access token (jo 15 minute ke liye valid hoti hai) jab expire hoti hai ya background me silent refresh (`/api/auth/refresh`) chalta hai:
   - Backend dekhta hai ki ya to cookie gayab hai, ya database me token pehle hi revoke ho chuka hai!
   - Backend `401 Unauthorized` return karta hai.
   - Admin frontend ka `tokenStorage.ts` `clearAdminAuth()` call karta hai aur Admin Panel se bhi user **automatically logout** ho jata hai!

---

## 💡 2. Tumhara Kya Suggestion Hai? (Kon sa Tarika Best Hai?)

Industry me e-commerce platforms (jaise Shopify, Amazon, Flipkart, Myntra) isko do tariko se handle karte hain:

| Feature / Scenario | Option 1: Dedicated Admin Session (RECOMMENDED) ⭐ | Option 2: Unified SSO (Single Sign-On) |
| :--- | :--- | :--- |
| **Concept** | Customer aur Admin ka session **100% alag aur independent** hota hai. | Ek baar login karo, dono jagah auto-login ho jao. |
| **Cookie Names** | Customer: `mb_refresh_token`<br>Admin: `mb_admin_refresh_token` | Dono me same cookie: `mb_refresh_token` |
| **Customer Logout Asar** | Customer logout karne par **Admin chalu rahega** (No Impact). | Customer logout karne par **Admin bhi logout hoga** (SSO behavior). |
| **Admin Logout Asar** | Admin logout karne par **Customer chalu rahega** (No Impact). | Admin logout karne par **Customer bhi logout hoga**. |
| **Security Standard** | **High (SOC-2 / PCI-DSS Compliant)**: Customer session hack hone par bhi Admin safe rehta hai. | Medium: Ek session compromise hone se dono access ho sakte hain. |
| **Testing & Usability** | Store owner store me test shopping kar sakta hai aur admin panel me orders track kar sakta hai bina clash ke. | Confusing: Dono jagah same session sync hoti hai. |

---

### 🏆 Hamara Final Suggestion: **Option 1 (Dedicated Admin Session)**

> [!IMPORTANT]
> **Option 1 E-Commerce Platforms ke liye Best Practice hai.**
> Ek store owner ko din bhar Customer Frontend par jakar product check karna hota hai, test orders lagane hote hain, ya kabhi normal user ki tarah browse karna hota hai.
> 
> Agar customer site se logout karte hi Admin panel band ho jaye, ya Admin me login karte hi customer cart/session mess up ho jaye, to daily operations me bohot pareshani aati hai.
> 
> **Solution:** Customer Session aur Admin Session ko **100% Separate (Azad)** kar dena chahiye!

---

## 🛠️ 3. Option 1 Ko Kaise Implement Karein? (Step-by-Step Plan)

Is solution ko implement karne ke liye sirf **4 seedhe aur safe changes** karne honge:

### Step 1: Backend Cookie & Session Separation (`refresh_token.py`)
File: [`e:\django-backend\utils\refresh_token.py`](file:///e:/django-backend/utils/refresh_token.py)

Backend me do alag cookie names define karein:
- Customer Cookie: `mb_refresh_token`
- Admin Cookie: `mb_admin_refresh_token`

```python
CUSTOMER_COOKIE_NAME = "mb_refresh_token"
ADMIN_COOKIE_NAME = "mb_admin_refresh_token"

def get_cookie_name(is_admin=False):
    return ADMIN_COOKIE_NAME if is_admin else CUSTOMER_COOKIE_NAME
```

---

### Step 2: Backend Auth Views Me Client Detection (`routes/auth/views.py`)
File: [`e:\django-backend\routes\auth\views.py`](file:///e:/django-backend/routes/auth/views.py)

Jab koi request aaye, backend check kare ki request Admin app se aayi hai ya Customer app se:
- Header check: `request.headers.get("x-app-client") == "admin"` ya request body me `role: "admin"` / URL path.
- **Login View**:
  - Agar request Admin app se hai: `mb_admin_refresh_token` cookie set hogi.
  - Agar Customer app se hai: `mb_refresh_token` cookie set hogi.
- **Refresh View**:
  - Admin app `/api/auth/refresh` call karegi with header `x-app-client: admin` $\rightarrow$ Backend `mb_admin_refresh_token` se refresh karega.
  - Customer app bina header ke call karegi $\rightarrow$ Backend `mb_refresh_token` se refresh karega.
- **Logout View**:
  - Admin app logout karegi to **sirf `mb_admin_refresh_token`** delete aur revoke hoga.
  - Customer app logout karegi to **sirf `mb_refresh_token`** delete aur revoke hoga.

---

### Step 3: Admin Frontend Updates (`lib/adminAuth/tokenStorage.ts` & `lib/api/index.ts`)
Files:
- [`e:\admin\admin\src\lib\adminAuth\tokenStorage.ts`](file:///e:/admin/admin/src/lib/adminAuth/tokenStorage.ts)
- [`e:\admin\admin\src\lib\api\index.ts`](file:///e:/admin/admin/src/lib/api/index.ts)

Admin panel ki saari auth requests (`login`, `refresh`, `logout`) me ek custom header pass karein:
```typescript
headers: {
  "Content-Type": "application/json",
  "x-app-client": "admin"
}
```

---

### Step 4: Admin Panel Auto-Restore (Optional Feature)
File: [`e:\admin\admin\src\layout\AdminShell\index.tsx`](file:///e:/admin/admin/src/layout/AdminShell/index.tsx)

Agar aap chahte hain ki Admin panel kholte hi agar pehle se Admin session active hai, to wo turant silent refresh kare aur bina login page dikhaye dashboard open kar de:
- `AdminShell` me pehle `refreshAdminAuthToken()` try karein.
- Agar valid admin cookie mili $\rightarrow$ Direct dashboard par enter!
- Agar nahi mili $\rightarrow$ Fir `/login` par redirect karein.

---

## 📊 Comparison Summary (Before vs After)

| Situation | Abhi Kya Hota Hai (Before) | Fix Hone Ke Baad (After) |
| :--- | :--- | :--- |
| **Customer Storefront Login** | `mb_refresh_token` banta hai | `mb_refresh_token` banta hai (Customer session) |
| **Admin Panel Login** | Wahi `mb_refresh_token` overwrite ho jata hai | `mb_admin_refresh_token` alag cookie banti hai (Admin session) |
| **Customer Logout Kiya** | Backend ne cookie delete kardi aur DB me token revoke kar diya $\rightarrow$ **Admin bhi logout ho gaya!** ❌ | Sirf `mb_refresh_token` delete hoga $\rightarrow$ **Admin panel mast chalta rahega!** ✅ |
| **Admin Logout Kiya** | Same cookie revoke ho gayi $\rightarrow$ **Customer bhi logout ho gaya!** ❌ | Sirf `mb_admin_refresh_token` delete hoga $\rightarrow$ **Customer account open rahega!** ✅ |
| **Security** | Risk of privilege mixing | 100% Isolated, Role-Based Security |

---

## 🚀 Agla Kadam (Next Steps)

Aap bataiye agar aapko ye **Option 1 (Dedicated Admin Session - Alag Alag Cookies)** pasand hai, to hum ise implement kar dete hain:
1. Backend me `mb_admin_refresh_token` aur `x-app-client: admin` routing integrate karenge.
2. Admin frontend me `x-app-client: admin` header enable karenge.
3. Dono portals me test karke verify karenge ki ek taraf logout karne par dusri taraf koi asar na pade!
