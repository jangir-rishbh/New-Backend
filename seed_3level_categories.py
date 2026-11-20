import os
import sys
import django

# Setup Django environment
sys.path.insert(0, r"E:\django-backend")
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from db.models import Category, Product
from config.product_cache import invalidate_categories_cache, invalidate_catalog_cache

TAXONOMY = [
    {
        "name": "Men",
        "slug": "men",
        "description": "Men's fashion, ethnic wear, shirts, trousers and accessories.",
        "image_url": "https://images.unsplash.com/photo-1617137984095-74e4e5e3613f?w=600",
        "sort_order": 1,
        "show_on_home": True,
        "children": [
            {
                "name": "Topwear",
                "slug": "men-topwear",
                "description": "T-shirts, shirts, kurtas and jackets for men.",
                "sort_order": 1,
                "children": [
                    {"name": "T-Shirts", "slug": "men-tshirts", "sort_order": 1},
                    {"name": "Polos", "slug": "men-polos", "sort_order": 2},
                    {"name": "Casual Shirts", "slug": "men-casual-shirts", "sort_order": 3},
                    {"name": "Formal Shirts", "slug": "men-formal-shirts", "sort_order": 4},
                    {"name": "Sweaters & Cardigans", "slug": "men-sweaters", "sort_order": 5},
                    {"name": "Sweatshirts & Hoodies", "slug": "men-hoodies", "sort_order": 6},
                ]
            },
            {
                "name": "Bottomwear",
                "slug": "men-bottomwear",
                "description": "Jeans, trousers, chinos and shorts for men.",
                "sort_order": 2,
                "children": [
                    {"name": "Jeans & Denims", "slug": "men-jeans", "sort_order": 1},
                    {"name": "Trousers & Chinos", "slug": "men-trousers", "sort_order": 2},
                    {"name": "Shorts & 3/4ths", "slug": "men-shorts", "sort_order": 3},
                    {"name": "Track Pants & Joggers", "slug": "men-trackpants", "sort_order": 4},
                    {"name": "Cargo Pants", "slug": "men-cargos", "sort_order": 5},
                ]
            },
            {
                "name": "Ethnic & Traditional",
                "slug": "men-ethnic",
                "description": "Traditional kurtas, pyjama sets, Nehru jackets and sherwanis.",
                "sort_order": 3,
                "children": [
                    {"name": "Kurtas", "slug": "men-ethnic-kurtas", "sort_order": 1},
                    {"name": "Kurta Sets & Pyjamas", "slug": "men-ethnic-kurta-sets", "sort_order": 2},
                    {"name": "Nehru & Modi Jackets", "slug": "men-ethnic-nehru-jackets", "sort_order": 3},
                    {"name": "Sherwanis", "slug": "men-ethnic-sherwanis", "sort_order": 4},
                    {"name": "Dhotis", "slug": "men-ethnic-dhotis", "sort_order": 5},
                ]
            },
            {
                "name": "Innerwear & Loungewear",
                "slug": "men-innerwear",
                "description": "Comfortable boxers, briefs, vests and nightwear.",
                "sort_order": 4,
                "children": [
                    {"name": "Boxers & Briefs", "slug": "men-boxers", "sort_order": 1},
                    {"name": "Vests / Banians", "slug": "men-vests", "sort_order": 2},
                    {"name": "Night Suits & Pyjamas", "slug": "men-night-suits", "sort_order": 3},
                ]
            }
        ]
    },
    {
        "name": "Women",
        "slug": "women",
        "description": "Designer sarees, lehengas, kurtis, dresses and western apparel.",
        "image_url": "https://images.unsplash.com/photo-1534126511673-b6899657816a?w=600",
        "sort_order": 2,
        "show_on_home": True,
        "children": [
            {
                "name": "Ethnic Wear",
                "slug": "women-ethnic",
                "description": "Sarees, kurtis, anarkali suits and bridal lehengas.",
                "sort_order": 1,
                "children": [
                    {"name": "Kurtis & Tunics", "slug": "women-kurtis", "sort_order": 1},
                    {"name": "Anarkali & Salwar Suits", "slug": "women-anarkali-suits", "sort_order": 2},
                    {"name": "Sarees & Blouses", "slug": "women-sarees", "sort_order": 3},
                    {"name": "Lehengas & Cholis", "slug": "women-lehengas", "sort_order": 4},
                    {"name": "Dupattas & Shawls", "slug": "women-dupattas", "sort_order": 5},
                ]
            },
            {
                "name": "Western Wear",
                "slug": "women-western",
                "description": "Tops, dresses, shirts, jeans and skirts for women.",
                "sort_order": 2,
                "children": [
                    {"name": "Tops & Blouses", "slug": "women-tops", "sort_order": 1},
                    {"name": "Dresses & Gowns", "slug": "women-dresses", "sort_order": 2},
                    {"name": "T-Shirts & Shirts", "slug": "women-western-tshirts", "sort_order": 3},
                    {"name": "Jeans & Jeggings", "slug": "women-western-jeans", "sort_order": 4},
                    {"name": "Skirts & Shorts", "slug": "women-western-skirts", "sort_order": 5},
                ]
            },
            {
                "name": "Bottomwear",
                "slug": "women-bottomwear",
                "description": "Palazzos, leggings, cigarette pants and churidars.",
                "sort_order": 3,
                "children": [
                    {"name": "Palazzos & Shararas", "slug": "women-palazzos", "sort_order": 1},
                    {"name": "Leggings & Churidars", "slug": "women-leggings", "sort_order": 2},
                    {"name": "Pants & Trousers", "slug": "women-trousers", "sort_order": 3},
                ]
            }
        ]
    },
    {
        "name": "Kids",
        "slug": "kids",
        "description": "Cute, comfortable and durable clothing for boys, girls and toddlers.",
        "image_url": "https://images.unsplash.com/photo-1519457431-44ccd64a579b?w=600",
        "sort_order": 3,
        "show_on_home": True,
        "children": [
            {
                "name": "Boys Clothing",
                "slug": "kids-boys",
                "description": "T-shirts, shirts, jeans and ethnic kurta sets for boys.",
                "sort_order": 1,
                "children": [
                    {"name": "T-Shirts & Polos", "slug": "boys-tshirts", "sort_order": 1},
                    {"name": "Casual Shirts", "slug": "boys-shirts", "sort_order": 2},
                    {"name": "Jeans & Trousers", "slug": "boys-jeans", "sort_order": 3},
                    {"name": "Ethnic Wear (Kurta Sets)", "slug": "boys-ethnic", "sort_order": 4},
                ]
            },
            {
                "name": "Girls Clothing",
                "slug": "kids-girls",
                "description": "Dresses, frocks, lehenga choli and casual tops for girls.",
                "sort_order": 2,
                "children": [
                    {"name": "Dresses & Frocks", "slug": "girls-dresses", "sort_order": 1},
                    {"name": "Tops & T-Shirts", "slug": "girls-tops", "sort_order": 2},
                    {"name": "Lehenga Choli & Suits", "slug": "girls-ethnic", "sort_order": 3},
                    {"name": "Skirts & Bottoms", "slug": "girls-skirts", "sort_order": 4},
                ]
            },
            {
                "name": "Infants & Toddlers (0-2Y)",
                "slug": "kids-infants",
                "description": "Rompers, onesies, baby suits and warm clothing.",
                "sort_order": 3,
                "children": [
                    {"name": "Rompers & Onesies", "slug": "baby-rompers", "sort_order": 1},
                    {"name": "Baby Clothing Sets", "slug": "baby-sets", "sort_order": 2},
                    {"name": "Winter Baby Wear", "slug": "baby-winter", "sort_order": 3},
                ]
            }
        ]
    },
    {
        "name": "Footwear",
        "slug": "footwear",
        "description": "Sneakers, formal shoes, ethnic juttis and sandals.",
        "image_url": "https://images.unsplash.com/photo-1549298916-b41d501d3772?w=600",
        "sort_order": 4,
        "show_on_home": True,
        "children": [
            {
                "name": "Men's Footwear",
                "slug": "footwear-men",
                "description": "Sneakers, formal leather shoes, juttis and slippers for men.",
                "sort_order": 1,
                "children": [
                    {"name": "Casual Sneakers", "slug": "men-sneakers", "sort_order": 1},
                    {"name": "Formal Leather Shoes", "slug": "men-formal-shoes", "sort_order": 2},
                    {"name": "Ethnic Juttis & Mojaris", "slug": "men-juttis", "sort_order": 3},
                    {"name": "Sandals & Slippers", "slug": "men-sandals", "sort_order": 4},
                ]
            },
            {
                "name": "Women's Footwear",
                "slug": "footwear-women",
                "description": "Flats, bellies, ethnic juttis, heels and wedges.",
                "sort_order": 2,
                "children": [
                    {"name": "Flats & Bellies", "slug": "women-flats", "sort_order": 1},
                    {"name": "Heels & Wedges", "slug": "women-heels", "sort_order": 2},
                    {"name": "Ethnic Juttis", "slug": "women-juttis", "sort_order": 3},
                    {"name": "Casual Shoes", "slug": "women-casual-shoes", "sort_order": 4},
                ]
            }
        ]
    },
    {
        "name": "Accessories",
        "slug": "accessories",
        "description": "Wallets, belts, watches, sunglasses, bags and fashion jewellery.",
        "image_url": "https://images.unsplash.com/photo-1627123424574-724758594e93?w=600",
        "sort_order": 5,
        "show_on_home": True,
        "children": [
            {
                "name": "Men's Accessories",
                "slug": "accessories-men",
                "description": "Belts, leather wallets, watches and sunglasses.",
                "sort_order": 1,
                "children": [
                    {"name": "Wallets & Belts", "slug": "men-wallets-belts", "sort_order": 1},
                    {"name": "Watches", "slug": "men-watches", "sort_order": 2},
                    {"name": "Sunglasses", "slug": "men-sunglasses", "sort_order": 3},
                ]
            },
            {
                "name": "Women's Accessories",
                "slug": "accessories-women",
                "description": "Handbags, clutches, jewellery and fashion scarves.",
                "sort_order": 2,
                "children": [
                    {"name": "Handbags & Clutches", "slug": "women-handbags", "sort_order": 1},
                    {"name": "Bangles & Jewellery", "slug": "women-jewellery", "sort_order": 2},
                    {"name": "Scarves & Stoles", "slug": "women-scarves", "sort_order": 3},
                ]
            }
        ]
    }
]

print("Seeding full 3-level taxonomy...")
total_l1 = 0
total_l2 = 0
total_l3 = 0

for l1_data in TAXONOMY:
    l1, _ = Category.objects.update_or_create(
        slug=l1_data["slug"],
        defaults={
            "name": l1_data["name"],
            "description": l1_data.get("description"),
            "image_url": l1_data.get("image_url"),
            "sort_order": l1_data["sort_order"],
            "show_on_home": l1_data.get("show_on_home", False),
            "is_active": True,
            "parent": None,
        }
    )
    total_l1 += 1
    print(f"[L1] {l1.name} (id: {l1.id})")

    for l2_data in l1_data.get("children", []):
        l2, _ = Category.objects.update_or_create(
            slug=l2_data["slug"],
            defaults={
                "name": l2_data["name"],
                "description": l2_data.get("description"),
                "image_url": l2_data.get("image_url"),
                "sort_order": l2_data["sort_order"],
                "show_on_home": l2_data.get("show_on_home", False),
                "is_active": True,
                "parent": l1,
            }
        )
        total_l2 += 1
        print(f"  └── [L2] {l2.name} (id: {l2.id})")

        for l3_data in l2_data.get("children", []):
            l3, _ = Category.objects.update_or_create(
                slug=l3_data["slug"],
                defaults={
                    "name": l3_data["name"],
                    "description": l3_data.get("description"),
                    "image_url": l3_data.get("image_url"),
                    "sort_order": l3_data["sort_order"],
                    "show_on_home": l3_data.get("show_on_home", False),
                    "is_active": True,
                    "parent": l2,
                }
            )
            total_l3 += 1
            print(f"        └── [L3] {l3.name} (id: {l3.id})")

invalidate_categories_cache()
invalidate_catalog_cache()
print(f"\nDone! Seeded: Level 1: {total_l1}, Level 2: {total_l2}, Level 3: {total_l3}. Total: {total_l1 + total_l2 + total_l3}")
