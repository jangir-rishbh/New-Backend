import math
import json
import csv
import io
import re
from db.models import (
    Product, ProductVariant, VariantSize, VariantImage,
    ProductDescription, ProductInventory, ProductPolicy,
    ProductShipping, ProductFilter
)

def to_list(val):
    """
    Defensively converts any value (list, tuple, JSON string, Postgres array literal, CSV string)
    into a clean Python list of strings.
    """
    if val is None:
        return []
    if isinstance(val, list):
        return [str(x).strip() for x in val if x is not None and str(x).strip()]
    if isinstance(val, (tuple, set)):
        return [str(x).strip() for x in val if x is not None and str(x).strip()]
    if isinstance(val, str):
        v = val.strip()
        if not v or v in ("[]", "{}", '""', "''"):
            return []
        try:
            parsed = json.loads(v)
            if isinstance(parsed, (list, tuple, set)):
                return to_list(parsed)
            if isinstance(parsed, str) and (parsed.startswith("[") or parsed.startswith("{")):
                re_parsed = json.loads(parsed)
                if isinstance(re_parsed, (list, tuple, set)):
                    return to_list(re_parsed)
        except Exception:
            pass
        if v.startswith("{") and v.endswith("}"):
            inner = v[1:-1].strip()
            if not inner:
                return []
            try:
                reader = csv.reader(io.StringIO(inner))
                for row in reader:
                    return [r.strip().strip('"').strip("'") for r in row if r.strip()]
            except Exception:
                return [x.strip().strip('"').strip("'") for x in inner.split(",") if x.strip()]
        if "," in v:
            return [x.strip() for x in v.split(",") if x.strip()]
        return [v]
    return [str(val).strip()] if str(val).strip() else []

def is_excluded_spec_key(key):
    if not key:
        return False
    norm = "".join(c for c in str(key).lower() if c.isalnum())
    return (
        'color' in norm or
        'colour' in norm or
        'silhouette' in norm or
        'silouette' in norm
    )

def to_spec_list(val):
    """
    Defensively converts specifications into a list of dicts: [{'key': ..., 'value': ...}]
    Supports list of dicts, key-value dictionary, stringified JSON, or colon-delimited strings.
    Excludes internal attributes and colour/silhouette attributes.
    """
    if not val:
        return []
    raw = val
    if isinstance(val, str):
        v = val.strip()
        if not v or v in ("[]", "{}"):
            return []
        try:
            raw = json.loads(v)
        except Exception:
            raw = [v]

    if isinstance(raw, dict):
        return [
            {"key": str(k).strip(), "value": str(v).strip()}
            for k, v in raw.items()
            if str(k).strip() and str(v).strip() and not str(k).startswith("_") and not is_excluded_spec_key(k)
        ]

    if not isinstance(raw, list):
        return []

    res = []
    for item in raw:
        if isinstance(item, dict):
            if "key" in item or "name" in item:
                k = item.get("key") or item.get("name") or ""
                v = item.get("value") or ""
                if (k or v) and not str(k).startswith("_") and not is_excluded_spec_key(k):
                    res.append({"key": str(k).strip(), "value": str(v).strip()})
            else:
                for k, v in item.items():
                    if k and v and not str(k).startswith("_") and not is_excluded_spec_key(k):
                        res.append({"key": str(k).strip(), "value": str(v).strip()})
        elif isinstance(item, str):
            if ":" in item:
                parts = item.split(":", 1)
                k = parts[0].strip()
                v = parts[1].strip()
                if not is_excluded_spec_key(k):
                    res.append({"key": k, "value": v})
            elif item.strip():
                if not is_excluded_spec_key(item.strip()):
                    res.append({"key": item.strip(), "value": ""})
    return res

_CATEGORY_CACHE = {}
_CATEGORIES_INITIALIZED = False

def get_all_categories_map():
    global _CATEGORY_CACHE, _CATEGORIES_INITIALIZED
    if _CATEGORIES_INITIALIZED and _CATEGORY_CACHE:
        return _CATEGORY_CACHE
    try:
        from routes.categories.models import Category
        cats = list(Category.objects.all())
        cat_map = {c.id: c for c in cats}
        _CATEGORY_CACHE = cat_map
        _CATEGORIES_INITIALIZED = True
        return _CATEGORY_CACHE
    except Exception as e:
        logger.warning("Failed to initialize categories cache: %s", e)
        return _CATEGORY_CACHE

def invalidate_in_memory_categories_cache():
    global _CATEGORY_CACHE, _CATEGORIES_INITIALIZED
    _CATEGORY_CACHE = {}
    _CATEGORIES_INITIALIZED = False

def get_category_by_id(cat_id):
    if not cat_id:
        return None
    cat_map = get_all_categories_map()
    return cat_map.get(cat_id)

def resolve_category_info(row):
    cat_id = None
    if isinstance(row, dict):
        cat_id = row.get("category_id") or (row.get("category", {}).get("id") if isinstance(row.get("category"), dict) else None)
    elif hasattr(row, "category_id"):
        cat_id = row.category_id
    elif hasattr(row, "_state") and "category" in getattr(row._state, "fields_cache", {}):
        cat_inst = row._state.fields_cache["category"]
        cat_id = cat_inst.id if cat_inst else None

    if not cat_id:
        return {
            "categoryId": None,
            "categoryName": "Men",
            "categorySlug": "men",
            "parentCategoryName": "Men",
            "parentCategorySlug": "men",
            "rootCategoryName": "Men",
            "rootCategorySlug": "men",
            "category": None,
            "breadcrumbs": [{"name": "Home", "url": "/"}, {"name": "Men", "url": "/category/men"}],
        }

    cat_map = get_all_categories_map()
    cat_obj = cat_map.get(cat_id)
    if not cat_obj:
        return {
            "categoryId": cat_id,
            "categoryName": "Men",
            "categorySlug": "men",
            "parentCategoryName": "Men",
            "parentCategorySlug": "men",
            "rootCategoryName": "Men",
            "rootCategorySlug": "men",
            "category": None,
            "breadcrumbs": [{"name": "Home", "url": "/"}, {"name": "Men", "url": "/category/men"}],
        }

    chain = []
    curr = cat_obj
    depth = 0
    while curr and depth < 6:
        chain.append(curr)
        p_id = getattr(curr, "parent_id", None)
        curr = cat_map.get(p_id) if p_id else None
        depth += 1

    chain_rev = list(reversed(chain))
    root_cat = chain_rev[0] if chain_rev else cat_obj
    parent_cat = chain_rev[-2] if len(chain_rev) > 1 else root_cat

    breadcrumbs = [{"name": "Home", "url": "/"}]
    for c in chain_rev:
        breadcrumbs.append({"name": c.name, "url": f"/category/{c.slug}"})

    return {
        "categoryId": cat_id,
        "categoryName": cat_obj.name,
        "categorySlug": cat_obj.slug,
        "parentCategoryName": parent_cat.name,
        "parentCategorySlug": parent_cat.slug,
        "rootCategoryName": root_cat.name,
        "rootCategorySlug": root_cat.slug,
        "category": {
            "id": cat_id,
            "name": cat_obj.name,
            "slug": cat_obj.slug,
            "parentName": parent_cat.name,
            "parentSlug": parent_cat.slug,
            "rootName": root_cat.name,
            "rootSlug": root_cat.slug,
        },
        "breadcrumbs": breadcrumbs,
    }

def to_api_product(row, variants=None, metadata=None, include_cost_price=False):
    if not row:
        return None
    variant_list = variants if isinstance(variants, list) else []

    row_selling_price = float(row.selling_price) if row.selling_price is not None else None
    row_mrp = float(row.mrp) if row.mrp is not None else None
    row_cost_price = float(row.cost_price) if row.cost_price is not None else None

    if variant_list:
        base_price = min(float(v.get("price") or 0) for v in variant_list)
    else:
        base_price = row_selling_price or 0.0

    if metadata and metadata.get("inventory") and metadata["inventory"].get("stock_quantity") is not None:
        total_stock = int(metadata["inventory"]["stock_quantity"])
    elif variant_list:
        total_stock = sum(int(v.get("stock") or 0) for v in variant_list)
    else:
        total_stock = 0

    primary_image = None
    for v in variant_list:
        imgs = v.get("images") or []
        if imgs and len(imgs) > 0:
            primary_image = imgs[0]
            break
        elif v.get("image"):
            primary_image = v.get("image")
            break

    selling_price = row_selling_price if row_selling_price is not None else base_price

    discount = 0
    if row_mrp and selling_price and row_mrp > selling_price:
        discount = round(((row_mrp - selling_price) / row_mrp) * 100)

    desc_meta = metadata.get("description") if metadata else None
    inv_meta = metadata.get("inventory") if metadata else None
    pol_meta = metadata.get("policies") if metadata else None
    ship_meta = metadata.get("shipping") if metadata else None
    tax_meta = metadata.get("tax") if metadata else None
    seo_meta = metadata.get("seo") if metadata else None
    filt_meta = metadata.get("filters") if metadata else None
    color_family_val = filt_meta.get("color_family") if filt_meta else None

    formatted_variants = None
    if variants is not None:
        formatted_variants = []
        for v in variant_list:
            v_mrp = float(v.get("mrp") or 0)
            v_price = float(v.get("price") or 0)
            v_disc = round(((v_mrp - v_price) / v_mrp) * 100) if (v_mrp and v_price and v_mrp > v_price) else 0
            v_copy = dict(v)
            v_copy["discount"] = v_disc
            if not isinstance(v_copy.get("attributes"), dict):
                v_copy["attributes"] = {}
            else:
                v_copy["attributes"] = dict(v_copy["attributes"])

            if not any("color" in k.lower() or "colour" in k.lower() for k in v_copy["attributes"].keys()):
                if color_family_val:
                    v_copy["attributes"]["Color"] = color_family_val

            formatted_variants.append(v_copy)

    # Clean description lists
    highlights_raw = to_list(desc_meta.get("highlights")) if desc_meta else []
    import re
    highlights = []
    for h_item in highlights_raw:
        if "<li" in h_item:
            matches = re.findall(r'<li[^>]*>(.*?)</li>', h_item, re.DOTALL | re.IGNORECASE)
            for m in matches:
                clean_m = m.strip()
                if clean_m:
                    highlights.append(clean_m)
        else:
            clean_h = h_item.strip()
            if clean_h:
                highlights.append(clean_h)

    raw_specs_input = desc_meta.get("specifications") if desc_meta else None
    size_measurements = None
    size_pricing = None
    variant_size_pricing = None

    parsed_spec_data = None
    if isinstance(raw_specs_input, str):
        s_trimmed = raw_specs_input.strip()
        if s_trimmed.startswith("{") or s_trimmed.startswith("["):
            try:
                parsed_spec_data = json.loads(s_trimmed)
            except Exception:
                parsed_spec_data = None
    elif isinstance(raw_specs_input, (dict, list)):
        parsed_spec_data = raw_specs_input

    if isinstance(parsed_spec_data, dict):
        size_measurements = parsed_spec_data.get("_size_measurements")
        size_pricing = parsed_spec_data.get("_size_pricing")
        variant_size_pricing = parsed_spec_data.get("_variant_size_pricing")
    elif isinstance(parsed_spec_data, list):
        for item in parsed_spec_data:
            if isinstance(item, dict):
                k = item.get("key") or item.get("name")
                if k == "_size_measurements":
                    val = item.get("value")
                    size_measurements = json.loads(val) if isinstance(val, str) else val
                elif k == "_size_pricing":
                    val = item.get("value")
                    size_pricing = json.loads(val) if isinstance(val, str) else val
                elif k == "_variant_size_pricing":
                    val = item.get("value")
                    variant_size_pricing = json.loads(val) if isinstance(val, str) else val

    specifications = to_spec_list(raw_specs_input)
    wash_care = to_list(desc_meta.get("wash_care")) if desc_meta else []
    package_contents = to_list(desc_meta.get("package_contents")) if desc_meta else []

    # Enrich variant sizes with size-specific pricing if present
    def _to_num(val, fallback=None):
        if val is None or str(val).strip() == "":
            return fallback
        try:
            return float(val)
        except (ValueError, TypeError):
            return fallback

    if formatted_variants:
        for v_idx, v in enumerate(formatted_variants):
            v_sizes = v.get("sizes")
            if isinstance(v_sizes, list):
                v_sz_pricing = (
                    (variant_size_pricing.get(str(v_idx)) if variant_size_pricing else None)
                    or (variant_size_pricing.get(str(v.get("sku"))) if variant_size_pricing and v.get("sku") else None)
                    or (variant_size_pricing.get(str(v.get("id"))) if variant_size_pricing and v.get("id") else None)
                    or size_pricing
                    or {}
                )
                if isinstance(v_sz_pricing, dict):
                    for s in v_sizes:
                        s_label = s.get("size") or s.get("sizeName")
                        if s_label and s_label in v_sz_pricing:
                            sp_info = v_sz_pricing[s_label]
                            if isinstance(sp_info, dict):
                                num_p = _to_num(sp_info.get("price"))
                                num_m = _to_num(sp_info.get("mrp"))
                                num_c = _to_num(sp_info.get("costPrice"))
                                if num_p is not None:
                                    s["price"] = num_p
                                if num_m is not None:
                                    s["mrp"] = num_m
                                if include_cost_price and num_c is not None:
                                    s["costPrice"] = num_c
                                if sp_info.get("sku"):
                                    s["sku"] = sp_info["sku"]
                        if not include_cost_price:
                            s.pop("costPrice", None)
            if not include_cost_price:
                v.pop("costPrice", None)

    def _sanitize_size_pricing_map(sp_map):
        if not isinstance(sp_map, dict) or include_cost_price:
            return sp_map
        cleaned = {}
        for k, val in sp_map.items():
            if isinstance(val, dict):
                copy_v = dict(val)
                copy_v.pop("costPrice", None)
                cleaned[k] = copy_v
            else:
                cleaned[k] = val
        return cleaned

    def _sanitize_variant_size_pricing_map(vsp_map):
        if not isinstance(vsp_map, dict) or include_cost_price:
            return vsp_map
        return {k: _sanitize_size_pricing_map(v) for k, v in vsp_map.items()}

    is_free_delivery_flag = False
    if ship_meta and ship_meta.get("isFreeDelivery") is True:
        is_free_delivery_flag = True
    if isinstance(parsed_spec_data, list):
        for item in parsed_spec_data:
            if isinstance(item, dict) and item.get("key") == "_is_free_delivery":
                if str(item.get("value")).lower() in ("true", "1", "yes"):
                    is_free_delivery_flag = True
    if ship_meta is not None:
        ship_meta = dict(ship_meta)
        ship_meta["isFreeDelivery"] = is_free_delivery_flag

    cat_info = resolve_category_info(row)

    # Format package weight nicely: e.g. 0.35 kg -> "350g", 1.2 kg -> "1.2 kg"
    package_weight_str = None
    if ship_meta and ship_meta.get("weight"):
        try:
            w_val = float(ship_meta["weight"])
            if w_val > 0:
                if w_val < 1.0:
                    package_weight_str = f"{int(round(w_val * 1000))}g"
                else:
                    package_weight_str = f"{w_val:g} kg"
        except Exception:
            package_weight_str = None

    country_of_origin = (
        (desc_meta.get("country_of_origin") if desc_meta else None)
        or (getattr(row, "country_of_origin", None) if hasattr(row, "country_of_origin") else None)
        or "India"
    )

    root_slug = (cat_info.get("rootCategorySlug") or "men").lower()
    raw_subcat_slug = (cat_info.get("categorySlug") or "collection").lower()
    if raw_subcat_slug.startswith(f"{root_slug}-"):
        clean_subcat_slug = raw_subcat_slug[len(root_slug) + 1:]
    else:
        clean_subcat_slug = raw_subcat_slug

    prod_slug = row.slug or f"product-{row.id}"
    canonical_url = f"/{root_slug}/{clean_subcat_slug}/{prod_slug}"

    res = {
        "id": row.id,
        "name": row.name,
        "title": row.name,  # provide title alias for storefront compatibility
        "url": canonical_url,
        "canonicalUrl": canonical_url,
        "description": desc_meta.get("full_description") if desc_meta else (getattr(row, "description", "") or ""),
        "categoryId": cat_info["categoryId"],
        "categoryName": cat_info["categoryName"],
        "categorySlug": cat_info["categorySlug"],
        "parentCategoryName": cat_info["parentCategoryName"],
        "parentCategorySlug": cat_info["parentCategorySlug"],
        "rootCategoryName": cat_info["rootCategoryName"],
        "rootCategorySlug": cat_info["rootCategorySlug"],
        "category": cat_info["category"],
        "breadcrumbs": cat_info["breadcrumbs"],
        "price": selling_price,
        "sellingPrice": selling_price,
        "mrp": row_mrp,
        "costPrice": row_cost_price if include_cost_price else None,
        "pricingMode": row.pricing_mode or "same_price",
        "discount": discount,
        "stock": total_stock,
        "lowStockThreshold": int(inv_meta.get("lowStockThreshold") if inv_meta and inv_meta.get("lowStockThreshold") is not None else 5),
        "image": primary_image,
        "rating": float(getattr(row, "rating_cache", 0) or 0),
        "isNew": bool(row.is_new),
        "isVariableProduct": bool(row.is_variable),
        "slug": row.slug,
        "brand": row.brand,
        "status": row.status or "active",
        "catalogStatus": row.status or "active",
        "videoUrl": row.video_url,
        "createdAt": row.created_at.isoformat() if hasattr(row.created_at, "isoformat") else str(row.created_at),
        "shortDescription": desc_meta.get("short_description") if desc_meta else None,
        "fullDescription": desc_meta.get("full_description") if desc_meta else (getattr(row, "description", "") or ""),
        "highlights": highlights,
        "specifications": specifications,
        "washCare": wash_care,
        "packageContents": package_contents,
        "countryOfOrigin": country_of_origin,
        "packageWeight": package_weight_str,
        "sku": inv_meta.get("sku") if inv_meta else None,
        "sizeMeasurements": size_measurements,
        "sizePricing": _sanitize_size_pricing_map(size_pricing),
        "variantSizePricing": _sanitize_variant_size_pricing_map(variant_size_pricing),
        "isFreeDelivery": is_free_delivery_flag,
        "color": color_family_val,
        "colorFamily": color_family_val,
        "selectedColor": color_family_val,
        "colors": [color_family_val] if color_family_val else [],
    }

    if formatted_variants is not None:
        res["variants"] = formatted_variants

    if inv_meta:
        res["inventory"] = inv_meta

    if desc_meta:
        desc_copy = dict(desc_meta)
        desc_copy["highlights"] = highlights
        desc_copy["specifications"] = specifications
        desc_copy["wash_care"] = wash_care
        desc_copy["washCare"] = wash_care
        desc_copy["package_contents"] = package_contents
        desc_copy["packageContents"] = package_contents
        desc_copy["countryOfOrigin"] = country_of_origin
        desc_copy["packageWeight"] = package_weight_str
        desc_copy["shortDescription"] = desc_meta.get("short_description")
        desc_copy["fullDescription"] = desc_meta.get("full_description")
        res["descriptionDetails"] = desc_copy

    if pol_meta:
        pol_copy = dict(pol_meta)
        badges_list = to_list(pol_copy.get("service_badges") or pol_copy.get("serviceBadges"))
        pol_copy["service_badges"] = badges_list
        pol_copy["serviceBadges"] = badges_list
        res["policies"] = pol_copy

    if ship_meta:
        res["shipping"] = ship_meta

    if tax_meta:
        res["tax"] = tax_meta

    if seo_meta:
        seo_copy = dict(seo_meta)
        seo_copy["keywords"] = to_list(seo_copy.get("keywords"))
        res["seo"] = seo_copy

    if filt_meta:
        filt_copy = dict(filt_meta)
        filt_copy["tags"] = to_list(filt_copy.get("tags"))
        res["filters"] = filt_copy

    return res

def fetch_variants_by_product_ids(product_ids):
    variants = ProductVariant.objects.filter(product_id__in=product_ids).order_by("sort_order")
    v_ids = [v.id for v in variants]

    sizes = VariantSize.objects.filter(variant_id__in=v_ids)
    sizes_by_variant = {}
    for s in sizes:
        sizes_by_variant.setdefault(s.variant_id, []).append({
            "id": s.id,
            "size": s.size_name,
            "sizeName": s.size_name,
            "stock": s.stock,
            "sku": s.sku,
            "price": float(s.price) if s.price is not None else None,
            "mrp": float(s.mrp) if s.mrp is not None else None,
            "costPrice": float(s.cost_price) if s.cost_price is not None else None,
        })

    images = VariantImage.objects.filter(variant_id__in=v_ids).order_by("sort_order", "id")
    images_by_variant = {}
    for img in images:
        url = (img.image_url or "").strip()
        if url and "example.com" not in url and url.startswith("http"):
            images_by_variant.setdefault(img.variant_id, []).append(url)

    # Fetch variation attributes from variant_value_pivot
    attrs_by_variant = {}
    if v_ids:
        from db.models import VariantValuePivot
        try:
            pivots = VariantValuePivot.objects.filter(variant_id__in=v_ids).select_related("variable_value__variable")
            for p in pivots:
                if p.variable_value and p.variable_value.variable:
                    var_name = p.variable_value.variable.name
                    val_label = p.variable_value.label
                    if var_name and val_label:
                        attrs_by_variant.setdefault(p.variant_id, {})[var_name] = val_label
        except Exception as err:
            pass

    filter_color_by_pid = {}
    try:
        from db.models import ProductFilter
        for pf in ProductFilter.objects.filter(product_id__in=product_ids).values("product_id", "color_family"):
            if pf.get("color_family"):
                filter_color_by_pid[pf["product_id"]] = pf["color_family"]
    except Exception:
        pass

    res_map = {}
    for v in variants:
        imgs = images_by_variant.get(v.id, [])
        szs = sizes_by_variant.get(v.id, [])
        attrs = dict(attrs_by_variant.get(v.id, {}))
        if not any("color" in k.lower() or "colour" in k.lower() for k in attrs.keys()):
            fam_color = filter_color_by_pid.get(v.product_id)
            if fam_color:
                attrs["Color"] = fam_color

        v_dict = {
            "id": v.id,
            "productId": v.product_id,
            "sku": v.sku,
            "attributes": attrs,
            "price": float(v.price),
            "mrp": float(v.mrp or 0),
            "stock": v.stock,
            "sortOrder": v.sort_order,
            "image": imgs[0] if imgs else None,
            "images": imgs,
            "sizes": szs,
        }
        res_map.setdefault(v.product_id, []).append(v_dict)

    return res_map

def fetch_product_metadata_map(product_ids):
    descriptions = {d.product_id: d for d in ProductDescription.objects.filter(product_id__in=product_ids)}
    inventories = {i.product_id: i for i in ProductInventory.objects.filter(product_id__in=product_ids)}
    policies = {p.product_id: p for p in ProductPolicy.objects.filter(product_id__in=product_ids)}
    from utils.delivery_engine import ensure_delivery_schema
    ensure_delivery_schema()
    shipping = {s.product_id: s for s in ProductShipping.objects.filter(product_id__in=product_ids)}
    filters = {f.product_id: f for f in ProductFilter.objects.filter(product_id__in=product_ids)}

    res_map = {}
    for pid in product_ids:
        meta = {}
        d = descriptions.get(pid)
        if d:
            meta["description"] = {
                "short_description": d.short_description,
                "highlights": to_list(d.highlights),
                "full_description": d.full_description,
                "wash_care": to_list(d.wash_care),
                "package_contents": to_list(d.package_contents),
                "specifications": d.specifications,
                "country_of_origin": getattr(d, "country_of_origin", "India"),
            }
        i = inventories.get(pid)
        if i:
            meta["inventory"] = {
                "sku": i.sku,
                "manage_stock": i.manage_stock,
                "manageStock": i.manage_stock,
                "stock_quantity": i.stock_quantity,
                "stockQuantity": i.stock_quantity,
                "low_stock_threshold": i.low_stock_threshold,
                "lowStockThreshold": i.low_stock_threshold,
                "stock_status": i.stock_status,
                "stockStatus": i.stock_status,
            }
        p = policies.get(pid)
        if p:
            badges_list = to_list(p.service_badges)
            meta["policies"] = {
                "return_policy": p.return_policy,
                "returnPolicy": p.return_policy,
                "warranty_period": p.warranty_period,
                "warrantyPeriod": p.warranty_period,
                "service_badges": badges_list,
                "serviceBadges": badges_list,
            }
        s = shipping.get(pid)
        if s:
            sc = s.shipping_class or "Standard"
            is_free_ship = sc.strip().lower() == "free shipping"
            meta["shipping"] = {
                "weight": float(s.weight) if s.weight else None,
                "length": float(s.length) if s.length else None,
                "width": float(s.width) if s.width else None,
                "height": float(s.height) if s.height else None,
                "shipping_class": sc,
                "shippingClass": sc,
                "package_type": s.package_type,
                "packageType": s.package_type,
                "fragile": s.fragile,
                "dispatch_days": int(getattr(s, "dispatch_days", 0) or 0),
                "dispatchDays": int(getattr(s, "dispatch_days", 0) or 0),
                "cod_eligible": bool(getattr(s, "cod_eligible", True) is not False),
                "codEligible": bool(getattr(s, "cod_eligible", True) is not False),
                "delivery_note": getattr(s, "delivery_note", None),
                "deliveryNote": getattr(s, "delivery_note", None),
                "isFreeDelivery": is_free_ship,
            }
        f = filters.get(pid)
        if f:
            meta["filters"] = {
                "tags": to_list(f.tags),
                "fabric": f.fabric,
                "pattern": f.pattern,
                "sleeve": f.sleeve,
                "neck": f.neck,
                "fit": f.fit,
                "occasion": f.occasion,
                "season": f.season,
                "color_family": f.color_family,
            }
        res_map[pid] = meta

    return res_map

def fetch_listing_variants_by_product_ids(product_ids):
    """
    Optimized variant fetcher for storefront listing grids.
    Executes only 2 batch queries:
    1. ProductVariant (price, mrp, stock, sort_order)
    2. VariantImage (image_url, sort_order)
    Skips sizes, attribute pivots, and join operations not needed for cards.
    """
    if not product_ids:
        return {}
    variants = ProductVariant.objects.filter(product_id__in=product_ids).order_by("sort_order")
    v_ids = [v.id for v in variants]

    images = VariantImage.objects.filter(variant_id__in=v_ids).order_by("sort_order", "id") if v_ids else []
    images_by_variant = {}
    for img in images:
        url = (img.image_url or "").strip()
        if url and "example.com" not in url and url.startswith("http"):
            images_by_variant.setdefault(img.variant_id, []).append(url)

    # Fetch variation attributes from variant_value_pivot
    attrs_by_variant = {}
    if v_ids:
        from db.models import VariantValuePivot
        try:
            pivots = VariantValuePivot.objects.filter(variant_id__in=v_ids).select_related("variable_value__variable")
            for p in pivots:
                if p.variable_value and p.variable_value.variable:
                    var_name = p.variable_value.variable.name
                    val_label = p.variable_value.label
                    if var_name and val_label:
                        attrs_by_variant.setdefault(p.variant_id, {})[var_name] = val_label
        except Exception:
            pass

    filter_color_by_pid = {}
    try:
        from db.models import ProductFilter
        for pf in ProductFilter.objects.filter(product_id__in=product_ids).values("product_id", "color_family"):
            if pf.get("color_family"):
                filter_color_by_pid[pf["product_id"]] = pf["color_family"]
    except Exception:
        pass

    res_map = {}
    for v in variants:
        imgs = images_by_variant.get(v.id, [])
        attrs = dict(attrs_by_variant.get(v.id, {}))
        if not any("color" in k.lower() or "colour" in k.lower() for k in attrs.keys()):
            fam_color = filter_color_by_pid.get(v.product_id)
            if fam_color:
                attrs["Color"] = fam_color

        v_dict = {
            "id": v.id,
            "productId": v.product_id,
            "attributes": attrs,
            "color": attrs.get("Color") or filter_color_by_pid.get(v.product_id),
            "price": float(v.price),
            "mrp": float(v.mrp or 0),
            "stock": v.stock,
            "sortOrder": v.sort_order,
            "image": imgs[0] if imgs else None,
            "images": imgs,
            "sizes": [],
        }
        res_map.setdefault(v.product_id, []).append(v_dict)

    return res_map

def fetch_delivery_flags_by_product_ids(product_ids):
    """
    Lightweight batch helper for product cards & cart items: returns
    {product_id: {"shippingClass": str, "isFreeDelivery": bool}}.
    """
    if not product_ids:
        return {}
    ship_rows = {
        s["product_id"]: (s.get("shipping_class") or "Standard")
        for s in ProductShipping.objects.filter(product_id__in=product_ids).values("product_id", "shipping_class")
    }
    free_spec_map = {}
    for d in ProductDescription.objects.filter(product_id__in=product_ids).values("product_id", "specifications"):
        raw_specs = d.get("specifications")
        specs = raw_specs
        if isinstance(raw_specs, str):
            try:
                specs = json.loads(raw_specs)
            except Exception:
                specs = None
        if isinstance(specs, list):
            for item in specs:
                if isinstance(item, dict) and item.get("key") == "_is_free_delivery":
                    if str(item.get("value")).lower() in ("true", "1", "yes"):
                        free_spec_map[d["product_id"]] = True
                    break
    res = {}
    for pid in product_ids:
        sc = ship_rows.get(pid) or "Standard"
        is_free = bool(free_spec_map.get(pid)) or sc.strip().lower() == "free shipping"
        res[pid] = {
            "shippingClass": sc,
            "isFreeDelivery": is_free,
        }
    return res


def to_listing_api_product(
    row,
    variants=None,
    default_stock=0,
    include_cost_price=False,
    shipping_info=None,
    low_stock_threshold=5,
):
    """
    High-performance, lean serializer for storefront product cards.
    Omits heavy metadata (wash_care, SEO, shipping, tax) to minimize payload and DB overhead.
    """
    if not row:
        return None
    variant_list = variants if isinstance(variants, list) else []

    row_selling_price = float(row.selling_price) if row.selling_price is not None else None
    row_mrp = float(row.mrp) if row.mrp is not None else None
    row_cost_price = float(row.cost_price) if row.cost_price is not None else None

    if variant_list:
        base_price = min(float(v.get("price") or 0) for v in variant_list)
        total_stock = sum(int(v.get("stock") or 0) for v in variant_list)
    else:
        base_price = row_selling_price or 0.0
        total_stock = int(default_stock or 0)

    primary_image = None
    for v in variant_list:
        imgs = v.get("images") or []
        if imgs and len(imgs) > 0:
            primary_image = imgs[0]
            break
        elif v.get("image"):
            primary_image = v.get("image")
            break

    selling_price = row_selling_price if row_selling_price is not None else base_price

    discount = 0
    if row_mrp and selling_price and row_mrp > selling_price:
        discount = round(((row_mrp - selling_price) / row_mrp) * 100)

    formatted_variants = []
    for v in variant_list:
        v_mrp = float(v.get("mrp") or 0)
        v_price = float(v.get("price") or 0)
        v_disc = round(((v_mrp - v_price) / v_mrp) * 100) if (v_mrp and v_price and v_mrp > v_price) else 0
        v_copy = dict(v)
        v_copy["discount"] = v_disc
        if not isinstance(v_copy.get("attributes"), dict):
            v_copy["attributes"] = {}
        formatted_variants.append(v_copy)

    cat_info = resolve_category_info(row)

    color_val = None
    for v in formatted_variants:
        if v.get("attributes") and v["attributes"].get("Color"):
            color_val = v["attributes"]["Color"]
            break
        elif v.get("color"):
            color_val = v["color"]
            break

    ship_class = (shipping_info or {}).get("shippingClass") or "Standard"
    is_free_delivery = bool((shipping_info or {}).get("isFreeDelivery")) or ship_class.strip().lower() == "free shipping"

    return {
        "id": row.id,
        "name": row.name,
        "title": row.name,
        "description": getattr(row, "description", "") or "",
        "categoryId": cat_info["categoryId"],
        "categoryName": cat_info["categoryName"],
        "categorySlug": cat_info["categorySlug"],
        "parentCategoryName": cat_info["parentCategoryName"],
        "parentCategorySlug": cat_info["parentCategorySlug"],
        "rootCategoryName": cat_info["rootCategoryName"],
        "rootCategorySlug": cat_info["rootCategorySlug"],
        "category": cat_info["category"],
        "price": selling_price,
        "sellingPrice": selling_price,
        "mrp": row_mrp,
        "costPrice": row_cost_price if include_cost_price else None,
        "pricingMode": row.pricing_mode or "same_price",
        "discount": discount,
        "stock": total_stock,
        "lowStockThreshold": int(low_stock_threshold if low_stock_threshold is not None else 5),
        "image": primary_image,
        "rating": float(getattr(row, "rating_cache", 0) or 0),
        "isNew": bool(row.is_new),
        "isVariableProduct": bool(row.is_variable),
        "slug": row.slug,
        "brand": row.brand,
        "status": row.status or "active",
        "catalogStatus": row.status or "active",
        "videoUrl": row.video_url,
        "isFreeDelivery": is_free_delivery,
        "shippingClass": ship_class,
        "shipping": {
            "shippingClass": ship_class,
            "isFreeDelivery": is_free_delivery,
        },
        "createdAt": row.created_at.isoformat() if hasattr(row.created_at, "isoformat") else str(row.created_at),
        "variants": formatted_variants,
        "color": color_val,
        "colorFamily": color_val,
        "selectedColor": color_val,
        "colors": [color_val] if color_val else [],
    }


def fetch_admin_lean_products(product_ids):
    """
    Ultra-fast batch fetcher for Admin Products Table.
    Executes ONLY 3 lightweight batch queries:
    1. ProductVariant (price, mrp, stock, sort_order)
    2. VariantImage (image_url, sort_order)
    3. ProductInventory (sku, stock_quantity)
    Completely bypasses 7 heavy metadata tables:
    - ProductDescription (HTML, wash care, package contents, size measurements)
    - ProductPolicy (return policy, warranty, trust badges)
    - ProductShipping (dimensions, weight)
    - ProductTax (GST rate, HSN code)
    - ProductSeo (meta title, keywords, description)
    - ProductFilter (tags, fabric, fit, neck, season)
    - VariantValuePivot + VariableValue + Variable (3-table SQL join)
    """
    if not product_ids:
        return {}, {}

    variants = ProductVariant.objects.filter(product_id__in=product_ids).order_by("sort_order")
    v_ids = [v.id for v in variants]

    images = VariantImage.objects.filter(variant_id__in=v_ids).order_by("sort_order", "id") if v_ids else []
    images_by_variant = {}
    for img in images:
        url = (img.image_url or "").strip()
        if url and "example.com" not in url and url.startswith("http"):
            images_by_variant.setdefault(img.variant_id, []).append(url)

    variants_map = {}
    for v in variants:
        imgs = images_by_variant.get(v.id, [])
        v_dict = {
            "id": v.id,
            "productId": v.product_id,
            "sku": v.sku,
            "price": float(v.price),
            "mrp": float(v.mrp or 0),
            "stock": v.stock,
            "sortOrder": v.sort_order,
            "image": imgs[0] if imgs else None,
            "images": imgs,
        }
        variants_map.setdefault(v.product_id, []).append(v_dict)

    inventories = {i.product_id: i for i in ProductInventory.objects.filter(product_id__in=product_ids)}

    return variants_map, inventories


def to_admin_lean_product(row, variants=None, inventory=None, include_cost_price=True):
    """
    Ultra-fast, lightweight serializer tailored specifically for the Admin Products Manager table.
    Provides all columns required by the UI table (Image, Name, SKU, Category, Price, Stock, Status, Variants)
    with zero JSON parsing overhead and minimal memory footprint.
    """
    if not row:
        return None
    variant_list = variants if isinstance(variants, list) else []

    row_selling_price = float(row.selling_price) if row.selling_price is not None else None
    row_mrp = float(row.mrp) if row.mrp is not None else None
    row_cost_price = float(row.cost_price) if row.cost_price is not None else None

    # Calculate stock and SKU
    if variant_list:
        total_stock = sum(int(v.get("stock") or 0) for v in variant_list)
    elif inventory and inventory.stock_quantity is not None:
        total_stock = int(inventory.stock_quantity)
    else:
        total_stock = 0

    sku_val = inventory.sku if (inventory and inventory.sku) else None
    low_stock_thr = (
        int(inventory.low_stock_threshold)
        if (inventory and inventory.low_stock_threshold is not None)
        else 5
    )

    if variant_list:
        base_price = min(float(v.get("price") or 0) for v in variant_list)
    else:
        base_price = row_selling_price or 0.0

    primary_image = None
    for v in variant_list:
        imgs = v.get("images") or []
        if imgs and len(imgs) > 0:
            primary_image = imgs[0]
            break
        elif v.get("image"):
            primary_image = v.get("image")
            break

    selling_price = row_selling_price if row_selling_price is not None else base_price

    discount = 0
    if row_mrp and selling_price and row_mrp > selling_price:
        discount = round(((row_mrp - selling_price) / row_mrp) * 100)

    formatted_variants = []
    for v in variant_list:
        v_mrp = float(v.get("mrp") or 0)
        v_price = float(v.get("price") or 0)
        v_disc = round(((v_mrp - v_price) / v_mrp) * 100) if (v_mrp and v_price and v_mrp > v_price) else 0
        v_copy = dict(v)
        v_copy["discount"] = v_disc
        v_copy["attributes"] = {}
        formatted_variants.append(v_copy)

    cat_info = resolve_category_info(row)

    return {
        "id": row.id,
        "name": row.name,
        "title": row.name,
        "description": getattr(row, "description", "") or "",
        "categoryId": cat_info["categoryId"],
        "categoryName": cat_info["categoryName"],
        "categorySlug": cat_info["categorySlug"],
        "parentCategoryName": cat_info["parentCategoryName"],
        "parentCategorySlug": cat_info["parentCategorySlug"],
        "rootCategoryName": cat_info["rootCategoryName"],
        "rootCategorySlug": cat_info["rootCategorySlug"],
        "category": cat_info["category"],
        "price": selling_price,
        "sellingPrice": selling_price,
        "mrp": row_mrp,
        "costPrice": row_cost_price if include_cost_price else None,
        "pricingMode": row.pricing_mode or "same_price",
        "discount": discount,
        "stock": total_stock,
        "lowStockThreshold": low_stock_thr,
        "sku": sku_val,
        "image": primary_image,
        "rating": float(getattr(row, "rating_cache", 0) or 0),
        "isNew": bool(row.is_new),
        "isVariableProduct": bool(row.is_variable),
        "slug": row.slug,
        "brand": row.brand,
        "status": row.status or "active",
        "catalogStatus": row.status or "active",
        "videoUrl": row.video_url,
        "createdAt": row.created_at.isoformat() if hasattr(row.created_at, "isoformat") else str(row.created_at),
        "variants": formatted_variants,
    }
