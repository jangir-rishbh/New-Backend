import os
import sys
import sqlite3
import json
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dotenv import load_dotenv

# Ensure backend root is in sys.path
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.append(BASE_DIR)

load_dotenv(os.path.join(BASE_DIR, ".env"))

import cloudinary
import cloudinary.uploader
from config.cloudinary_config import configure_cloudinary

configure_cloudinary()

DB_PATH = os.path.join(BASE_DIR, "db.sqlite3")

def get_unique_supabase_urls():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT DISTINCT image_url FROM variant_images WHERE image_url LIKE '%supabase%'")
    urls = [row[0] for row in c.fetchall()]
    
    # Also include the HeroBanner fallback image if not present
    hero_fallback = "https://teylhzljunyagwlagrrh.supabase.co/storage/v1/object/public/Products/1783435889508-400945533.jpeg"
    if hero_fallback not in urls:
        urls.append(hero_fallback)
        
    conn.close()
    return urls

def upload_to_cloudinary(supabase_url, retries=2):
    for attempt in range(retries + 1):
        try:
            res = cloudinary.uploader.upload(
                supabase_url,
                folder="ma-baba-cloth-store/Products",
                use_filename=True,
                unique_filename=True,
                resource_type="image"
            )
            secure_url = res.get("secure_url")
            if secure_url:
                return supabase_url, secure_url, None
        except Exception as e:
            if attempt == retries:
                return supabase_url, None, str(e)
            time.sleep(1)
    return supabase_url, None, "Unknown error"

def run_migration():
    print("=" * 60)
    print("Starting Supabase -> Cloudinary Image Migration")
    print("=" * 60)

    urls = get_unique_supabase_urls()
    total_unique = len(urls)
    print(f"Found {total_unique} unique Supabase URLs to migrate.")

    url_mapping = {}
    failures = []
    
    completed_count = 0
    start_time = time.time()

    # Upload with 6 concurrent threads
    with ThreadPoolExecutor(max_workers=6) as executor:
        future_to_url = {executor.submit(upload_to_cloudinary, url): url for url in urls}
        
        for future in as_completed(future_to_url):
            orig_url, new_url, error = future.result()
            completed_count += 1
            if new_url:
                url_mapping[orig_url] = new_url
                print(f"[{completed_count}/{total_unique}] SUCCESS: {orig_url.split('/')[-1]} -> {new_url.split('/')[-1]}")
            else:
                failures.append((orig_url, error))
                print(f"[{completed_count}/{total_unique}] FAILED: {orig_url} (Error: {error})")

    elapsed = time.time() - start_time
    print("-" * 60)
    print(f"Cloudinary Upload Finished in {elapsed:.2f}s")
    print(f"Successful: {len(url_mapping)} / {total_unique}")
    print(f"Failed: {len(failures)}")
    print("-" * 60)

    if failures:
        print("Warning: Some images failed to upload. Reviewing failures:")
        for f_url, f_err in failures:
            print(f"  {f_url}: {f_err}")

    # Save mapping file
    mapping_path = os.path.join(BASE_DIR, "cloudinary_migration_mapping.json")
    with open(mapping_path, "w", encoding="utf-8") as f:
        json.dump(url_mapping, f, indent=2)
    print(f"Mapping saved to {mapping_path}")

    # Now update SQLite database
    print("\nUpdating SQLite Database...")
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    updated_variant_rows = 0
    for old_url, new_url in url_mapping.items():
        c.execute("UPDATE variant_images SET image_url = ? WHERE image_url = ?", (new_url, old_url))
        updated_variant_rows += c.rowcount

    # Also update cart table snapshots
    updated_cart_rows = 0
    c.execute("SELECT id, product_data FROM cart WHERE product_data LIKE '%supabase%'")
    cart_rows = c.fetchall()
    for cart_id, p_data in cart_rows:
        new_data = p_data
        for old_url, new_url in url_mapping.items():
            if old_url in new_data:
                new_data = new_data.replace(old_url, new_url)
        c.execute("UPDATE cart SET product_data = ? WHERE id = ?", (new_data, cart_id))
        updated_cart_rows += 1

    conn.commit()
    conn.close()

    print(f"Database update complete!")
    print(f" - Updated variant_images rows: {updated_variant_rows}")
    print(f" - Updated cart table rows: {updated_cart_rows}")

    # Verify counts
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM variant_images WHERE image_url LIKE '%supabase%'")
    remaining_supabase = c.fetchone()[0]
    c.execute("SELECT COUNT(*) FROM variant_images WHERE image_url LIKE '%cloudinary%'")
    total_cloudinary = c.fetchone()[0]
    conn.close()

    print("\nVerification:")
    print(f" - Remaining Supabase images in variant_images: {remaining_supabase}")
    print(f" - Total Cloudinary images in variant_images: {total_cloudinary}")

    # Update HeroBanner fallback if present in mapping
    hero_fallback = "https://teylhzljunyagwlagrrh.supabase.co/storage/v1/object/public/Products/1783435889508-400945533.jpeg"
    if hero_fallback in url_mapping:
        hero_new_url = url_mapping[hero_fallback]
        hero_file_path = os.path.abspath(os.path.join(BASE_DIR, "..", "frontend", "src", "components", "home", "HeroBanner", "index.tsx"))
        if os.path.exists(hero_file_path):
            with open(hero_file_path, "r", encoding="utf-8") as hf:
                content = hf.read()
            if hero_fallback in content:
                content = content.replace(hero_fallback, hero_new_url)
                with open(hero_file_path, "w", encoding="utf-8") as hf:
                    hf.write(content)
                print(f"Updated HeroBanner fallback to Cloudinary URL: {hero_new_url}")

    print("=" * 60)
    print("MIGRATION FULLY COMPLETED")
    print("=" * 60)

if __name__ == "__main__":
    run_migration()
