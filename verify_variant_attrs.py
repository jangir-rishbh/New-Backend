import os
import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from rest_framework.test import APIClient

client = APIClient()
response = client.get("/api/products/")
assert response.status_code == 200
data = response.json()

products = data.get("products") or data.get("data") or []
print(f"Total products fetched: {len(products)}")

variant_count = 0
for p in products:
    vars_list = p.get("variants") or []
    for v in vars_list:
        variant_count += 1
        assert "attributes" in v, f"Product {p['id']} variant {v['id']} missing attributes key!"
        assert isinstance(v["attributes"], dict), f"Product {p['id']} variant {v['id']} attributes is not a dict! ({type(v['attributes'])})"

print(f"Verified {variant_count} variants across {len(products)} products.")
sample_var = products[0]["variants"][0] if products and products[0].get("variants") else None
if sample_var:
    print(f"Sample Variant (ID: {sample_var['id']}) attributes: {sample_var['attributes']}")

print("=== VERIFIED: ALL VARIANTS HAVE VALID ATTRIBUTES OBJECTS! ===")

