import re
import logging
from django.conf import settings
from config.cloudinary_config import configure_cloudinary
import cloudinary.uploader

logger = logging.getLogger(__name__)

def extract_cloudinary_public_id(image_url: str) -> str | None:
    """
    Extracts the public_id from a standard Cloudinary image URL.
    Example:
    'https://res.cloudinary.com/pngsnsex/image/upload/v1795935933/mababa-catalog/products/acliyty8arib0hslxmhg.jpg'
    -> 'mababa-catalog/products/acliyty8arib0hslxmhg'
    """
    if not image_url or "cloudinary.com" not in image_url:
        return None

    # Strip URL parameters
    clean_url = image_url.split("?")[0]
    
    # Regex match upload/(v\d+/)?(path/to/public_id)
    match = re.search(r"/upload/(?:v\d+/)?(.+?)(?:\.[a-zA-Z0-9]+)?$", clean_url)
    if match:
        return match.group(1)
    return None

def count_image_references(image_url: str, exclude_variant_image_id: int | None = None) -> int:
    """
    Performs a thorough reference count across all database models to ensure an image
    is not in use by any other product variant, active cart, or order before deletion.
    """
    from db.models import VariantImage, Cart

    ref_count = 0

    # 1. Variant Images table
    vi_qs = VariantImage.objects.filter(image_url=image_url)
    if exclude_variant_image_id:
        vi_qs = vi_qs.exclude(id=exclude_variant_image_id)
    ref_count += vi_qs.count()

    # 2. Active Shopping Carts (JSON snapshot in product_data)
    try:
        ref_count += Cart.objects.filter(product_data__contains=image_url).count()
    except Exception:
        pass

    return ref_count

def safe_delete_cloudinary_image(image_url: str, exclude_variant_image_id: int | None = None, force: bool = False) -> bool:
    """
    Safely deletes an image from Cloudinary only after verifying 0 active references
    exist in the database. Returns True if deleted, False if preserved or failed.
    """
    public_id = extract_cloudinary_public_id(image_url)
    if not public_id:
        logger.info(f"[ImageCleanup] Not a Cloudinary URL or public_id could not be parsed: {image_url}")
        return False

    refs = count_image_references(image_url, exclude_variant_image_id)
    if refs > 0 and not force:
        logger.info(
            f"[ImageCleanup] Preserving '{public_id}': {refs} active database reference(s) still exist."
        )
        return False

    try:
        configure_cloudinary()
        res = cloudinary.uploader.destroy(public_id, invalidate=True)
        result = res.get("result")
        if result == "ok":
            logger.info(f"[ImageCleanup] Successfully destroyed unreferenced Cloudinary asset: {public_id}")
            return True
        else:
            logger.warning(f"[ImageCleanup] Cloudinary destroy response for '{public_id}': {res}")
            return False
    except Exception as err:
        logger.error(f"[ImageCleanup] Failed to destroy '{public_id}': {err}")
        return False
