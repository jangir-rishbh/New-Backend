import unittest
import os
import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from rest_framework.test import APIClient
from rest_framework import status

class ApiEndpointsTestCase(unittest.TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_get_categories_storefront(self):
        response = self.client.get("/api/categories")
        self.assertIn(response.status_code, [status.HTTP_200_OK, status.HTTP_301_MOVED_PERMANENTLY])
        if response.status_code == 301:
            response = self.client.get("/api/categories/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertTrue(data.get("success", False))
        self.assertIn("categories", data)
        self.assertIsInstance(data["categories"], list)

    def test_get_products_storefront(self):
        response = self.client.get("/api/products")
        self.assertIn(response.status_code, [status.HTTP_200_OK, status.HTTP_301_MOVED_PERMANENTLY])
        if response.status_code == 301:
            response = self.client.get("/api/products/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertTrue(data.get("success", False))
        self.assertIn("products", data)
        self.assertIsInstance(data["products"], list)

    def test_unauthenticated_cart_access_rejected(self):
        response = self.client.get("/api/cart")
        if response.status_code == 301:
            response = self.client.get("/api/cart/")
        self.assertIn(response.status_code, [status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN])

    def test_unauthenticated_wishlist_access_rejected(self):
        response = self.client.get("/api/wishlist")
        if response.status_code == 301:
            response = self.client.get("/api/wishlist/")
        self.assertIn(response.status_code, [status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN])

    def test_unauthenticated_addresses_access_rejected(self):
        response = self.client.get("/api/addresses")
        if response.status_code == 301:
            response = self.client.get("/api/addresses/")
        self.assertIn(response.status_code, [status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN])

    def test_unauthenticated_orders_access_rejected(self):
        response = self.client.get("/api/orders/my-orders")
        if response.status_code == 301:
            response = self.client.get("/api/orders/my-orders/")
        self.assertIn(response.status_code, [status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN])

    def test_unauthenticated_admin_orders_rejected(self):
        response = self.client.get("/api/admin/orders")
        if response.status_code == 301:
            response = self.client.get("/api/admin/orders/")
        self.assertIn(response.status_code, [status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN])

    def test_unauthenticated_admin_cache_rejected(self):
        response = self.client.get("/api/admin/cache/metrics")
        if response.status_code == 301:
            response = self.client.get("/api/admin/cache/metrics/")
        self.assertIn(response.status_code, [status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN])

    def test_signup_missing_fields_validation(self):
        response = self.client.post("/api/auth/signup", {}, format="json")
        if response.status_code == 301:
            response = self.client.post("/api/auth/signup/", {}, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        data = response.json()
        self.assertFalse(data.get("success", True))

    def test_login_missing_fields_validation(self):
        response = self.client.post("/api/auth/login", {}, format="json")
        if response.status_code == 301:
            response = self.client.post("/api/auth/login/", {}, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        data = response.json()
        self.assertFalse(data.get("success", True))

    def test_admin_order_detail_contract(self):
        from utils.jwt_utils import sign_access_token
        from db.models import Profile, Order
        admin_user = Profile.objects.filter(email="rishbhlamdiwal@gmail.com").first()
        admin_token = sign_access_token(admin_user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {admin_token}")
        order_obj = Order.objects.first()
        order_id = order_obj.id if order_obj else "1"
        response = self.client.get(f"/api/admin/orders/{order_id}")
        if response.status_code == 301:
            response = self.client.get(f"/api/admin/orders/{order_id}/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        body = response.json()
        self.assertTrue(body.get("success", False))
        order = body.get("data", {})
        self.assertIn("products", order)
        self.assertIsInstance(order["products"], list)
        self.assertIn("shippingAddress", order)
        self.assertIn("payment", order)
        self.assertIn("method", order["payment"])
        self.assertIn("status", order["payment"])
        self.client.credentials()

    def test_customer_create_order_authenticated(self):
        from utils.jwt_utils import sign_access_token
        from db.models import Profile, ProductVariant
        customer = Profile.objects.filter(role="customer").first() or Profile.objects.first()
        token = sign_access_token(customer)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

        # Test addresses/undefined endpoint returns 200 with user addresses instead of 404
        addr_resp = self.client.get("/api/addresses/undefined")
        if addr_resp.status_code == 301:
            addr_resp = self.client.get("/api/addresses/undefined/")
        self.assertEqual(addr_resp.status_code, status.HTTP_200_OK)
        self.assertTrue(addr_resp.json().get("success", False))

        variant = ProductVariant.objects.first()
        variant_id = variant.id if variant else 1

        payload = {
            "userId": customer.id,
            "paymentMethod": "cod",
            "totalAmount": 899,
            "address": {
                "fullName": "Test Customer",
                "phone": "+919876543210",
                "houseNo": "123 Market Street",
                "roadArea": "Commercial Area",
                "city": "Jaipur",
                "state": "Rajasthan",
                "pincode": "302001",
                "country": "India",
            },
            "products": [
                {
                    "productId": 1,
                    "variantId": variant_id,
                    "title": "Classic Oxford Shirt",
                    "price": 899,
                    "quantity": 1,
                    "selectedSize": "M",
                    "selectedColor": "Navy Blue"
                }
            ]
        }

        response = self.client.post("/api/orders/", payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        body = response.json()
        self.assertTrue(body.get("success", False))
        order_data = body.get("data", {})
        order_id = order_data.get("id")
        self.assertIn("id", order_data)
        self.assertEqual(order_data.get("totalAmount"), 899.0)
        self.assertEqual(order_data.get("paymentMethod"), "cod")
        self.assertEqual(order_data.get("paymentStatus"), "Pending")

        # Test GET /api/orders/<order_id> (customer order details)
        detail_resp = self.client.get(f"/api/orders/{order_id}")
        if detail_resp.status_code == 301:
            detail_resp = self.client.get(f"/api/orders/{order_id}/")
        self.assertEqual(detail_resp.status_code, status.HTTP_200_OK)
        detail_data = detail_resp.json().get("data", {})
        self.assertIn("shippingAddress", detail_data)
        self.assertIn("address", detail_data)
        self.assertEqual(detail_data["shippingAddress"]["fullName"], "Test Customer")
        self.assertEqual(detail_data["shippingAddress"]["city"], "Jaipur")
        self.assertIn("products", detail_data)
        self.assertGreater(len(detail_data["products"]), 0)

        self.client.credentials()

    def test_customer_create_order_with_valid_userid_no_bearer(self):
        from db.models import Profile, ProductVariant
        customer = Profile.objects.filter(role="customer").first() or Profile.objects.first()
        variant = ProductVariant.objects.first()
        variant_id = variant.id if variant else 1

        payload = {
            "userId": customer.id,
            "paymentMethod": "cod",
            "totalAmount": 899,
            "address": {
                "fullName": "Direct Customer",
                "phone": "+919876543210",
                "houseNo": "456 Market Road",
                "roadArea": "Commercial Area",
                "city": "Jaipur",
                "state": "Rajasthan",
                "pincode": "302001",
                "country": "India",
            },
            "products": [
                {
                    "productId": 1,
                    "variantId": variant_id,
                    "title": "Classic Oxford Shirt",
                    "price": 899,
                    "quantity": 1,
                }
            ]
        }

        # Clear any credentials to simulate direct COD placement with stored user id
        self.client.credentials()
        response = self.client.post("/api/orders/", payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        body = response.json()
        self.assertTrue(body.get("success", False))
        self.assertEqual(body.get("data", {}).get("paymentMethod"), "cod")

    def test_swagger_and_openapi_endpoints(self):
        # 1. OpenAPI schema YAML / JSON
        schema_resp = self.client.get("/api/schema/")
        self.assertEqual(schema_resp.status_code, status.HTTP_200_OK)
        self.assertTrue(len(schema_resp.content) > 0)

        # 2. Swagger UI documentation page
        docs_resp = self.client.get("/api/docs/")
        self.assertEqual(docs_resp.status_code, status.HTTP_200_OK)
        self.assertIn("text/html", docs_resp.get("Content-Type", ""))
        self.assertIn(b"swagger-ui", docs_resp.content.lower())

        # 3. Swagger short alias /swagger/
        swagger_resp = self.client.get("/swagger/")
        self.assertEqual(swagger_resp.status_code, status.HTTP_200_OK)
        self.assertIn("text/html", swagger_resp.get("Content-Type", ""))

        # 4. Redoc documentation page
        redoc_resp = self.client.get("/api/redoc/")
        self.assertEqual(redoc_resp.status_code, status.HTTP_200_OK)
        self.assertIn("text/html", redoc_resp.get("Content-Type", ""))
        self.assertIn(b"redoc", redoc_resp.content.lower())

if __name__ == "__main__":
    unittest.main()
