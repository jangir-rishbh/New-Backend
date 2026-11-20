# Swagger UI & Server Startup Link Implementation Plan

Is plan ke tahat hum **Django REST Framework** backend (`E:\django-backend`) mein **Swagger UI (OpenAPI 3.0)** integrate karenge aur server start hone par terminal par directly clickable Swagger links display karenge.

---

## 1. Uddeshya (Objective)

1. **Interactive Swagger UI**:
   - Ek modern, clean interactive API documentation dashboard banana jahan se sabhi API endpoints (`Auth`, `Products`, `Categories`, `Orders`, `Addresses`, `Cart`, `Wishlist`, `Payment`, `Admin`) ko browser se directly test kiya ja sake.
   - **Bearer JWT Authentication**: Swagger UI mein **"Authorize"** button support add karna jisse user access token daal kar protected endpoints test kar sake.
2. **Terminal Startup Link**:
   - Jab bhi `python manage.py runserver` run ho, console/terminal par ek clear, attractive banner print ho jisme Swagger UI aur API links clearly visible hon:
     ```text
     ======================================================================
       MA BABA CLOTH STORE - DJANGO API SERVER RUNNING
     ======================================================================
       [API Base]:     http://127.0.0.1:8000/api/
       [Swagger UI]:   http://127.0.0.1:8000/api/docs/
       [OpenAPI Schema]:http://127.0.0.1:8000/api/schema/
       [Redoc UI]:     http://127.0.0.1:8000/api/redoc/
       [Active DB]:    LOCAL (SQLite -> db.sqlite3) [100% Isolated]
     ======================================================================
     ```
3. **Standard OpenAPI 3.0 Spec**:
   - Django 5.1 aur DRF 3.15+ ke official recommended engine `drf-spectacular` ka upayog karenge jo lightweight aur robust hai.

---

## 2. Proposed Architecture & URLs

```
http://127.0.0.1:8000/
│
├── api/docs/          ──> Swagger UI (Interactive API Tester)
├── swagger/           ──> Swagger UI (Short Alias)
├── api/schema/        ──> OpenAPI 3.0 YAML / JSON Schema
├── api/schema/json/   ──> OpenAPI 3.0 JSON Schema
└── api/redoc/         ──> Redoc UI (Clean Reader View)
```

### Swagger UI Features:
- **Title**: `Ma Baba Cloth Store API`
- **Version**: `2.0.0 (Django DRF Edition)`
- **Security Scheme**: `HTTP Bearer JWT Token` (`Authorization: Bearer <token>`)
- **Category Tags**:
  - `Auth`: Signup, Login, OTP, Refresh Token, Reset Password
  - `Products`: Storefront products, details, variants, search
  - `Categories`: Category tree, home categories
  - `Cart & Wishlist`: Customer cart items, wishlist toggle
  - `Addresses`: Customer delivery addresses, default toggle
  - `Orders`: Place COD/Online order, track, cancel, return
  - `Payment`: Razorpay order creation & payment verification
  - `Admin`: Products management, inventory, orders management, cache metrics

---

## 3. Step-by-Step Implementation Plan

### Step 1: Dependencies (`requirements.txt`)
- `drf-spectacular>=0.28.0` ko [requirements.txt](file:///E:/django-backend/requirements.txt) mein add karna.

### Step 2: Settings Configuration (`config/settings.py`)
- `INSTALLED_APPS` mein `'drf_spectacular'` add karna.
- `REST_FRAMEWORK` dictionary mein `DEFAULT_SCHEMA_CLASS`:
  ```python
  REST_FRAMEWORK = {
      # ... existing configs ...
      'DEFAULT_SCHEMA_CLASS': 'drf_spectacular.openapi.AutoSchema',
  }
  ```
- `SPECTACULAR_SETTINGS` configure karna:
  - Title, description, version
  - Server URL configurations (`http://127.0.0.1:8000` & `http://localhost:5000`)
  - Component security schemes (`bearerAuth`: type `http`, scheme `bearer`, bearerFormat `JWT`)

### Step 3: URL Routing (`config/urls.py`)
- `config/urls.py` mein `SpectacularAPIView`, `SpectacularSwaggerView`, aur `SpectacularRedocView` ko import karke routes mount karna:
  ```python
  from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView, SpectacularRedocView

  urlpatterns = [
      # ... existing routes ...
      re_path(r"^api/schema/?$", SpectacularAPIView.as_view(), name="schema"),
      re_path(r"^api/docs/?$", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
      re_path(r"^swagger/?$", SpectacularSwaggerView.as_view(url_name="schema")),
      re_path(r"^api/redoc/?$", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
  ]
  ```

### Step 4: Server Run Par Terminal Link Banner Dikhana
- Jab bhi Django server start hoga (`runserver` command ke execution par), terminal par automatic formatted banner print hoga jo clickable links provide karega.
- Ise `config/apps.py` ya `config/settings.py` / `manage.py` startup hook mein implement karenge taaki double print na ho (reloader ke doran clean rahe).

### Step 5: Verification & Automated Tests
- Swagger schema generation test: `GET /api/schema/` returns 200 OK with valid OpenAPI spec.
- Swagger UI view test: `GET /api/docs/` returns 200 OK with HTML and Swagger bundle assets.
- Automated test suite run: Ensure all 23 existing unit & integration tests continue passing.

---

## 4. Verification Checkpoints

1. Terminal mein server run karte hi `http://127.0.0.1:8000/api/docs/` link print hona.
2. Browser mein `http://127.0.0.1:8000/api/docs/` kholne par poori API list aur test buttons dikhna.
3. JWT Bearer token authorize karke protected endpoints test karna.
4. Next.js website aur local SQLite database uninterrupted chalte rehna.
