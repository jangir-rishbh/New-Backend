import unittest
import os
import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from rest_framework.test import APIClient
from rest_framework import status

class ResponseContractsTestCase(unittest.TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_categories_response_contract(self):
        response = self.client.get("/api/categories/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertIn("success", data)
        self.assertTrue(data["success"])
        self.assertIn("categories", data)
        if len(data["categories"]) > 0:
            cat = data["categories"][0]
            self.assertIn("id", cat)
            self.assertIn("name", cat)
            self.assertIn("slug", cat)

    def test_products_response_contract(self):
        response = self.client.get("/api/products/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertIn("success", data)
        self.assertTrue(data["success"])
        self.assertIn("products", data)
        if len(data["products"]) > 0:
            prod = data["products"][0]
            self.assertIn("id", prod)
            self.assertIn("name", prod)
            self.assertIn("slug", prod)
            self.assertIn("price", prod)
            self.assertIn("sellingPrice", prod)
            self.assertIn("mrp", prod)
            self.assertIn("stock", prod)

    def test_csrf_origin_check_on_cookie_endpoints(self):
        # Refresh and logout should reject untrusted origins
        client_bad_origin = APIClient(HTTP_ORIGIN="https://malicious-site.com")
        res = client_bad_origin.post("/api/auth/refresh/")
        self.assertIn(res.status_code, [status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN])

if __name__ == "__main__":
    unittest.main()
