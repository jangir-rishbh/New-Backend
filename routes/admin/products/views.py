import math
import logging
from decimal import Decimal, InvalidOperation
from django.db import transaction, connection
from django.db.models import F, OuterRef, Q, Subquery
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from middlewares.require_admin import IsAdminUserStrict
from db.models import (
    Category, Product, ProductVariant, VariantSize, VariantImage,
    ProductDescription, ProductInventory, ProductPolicy,
    ProductShipping, ProductFilter,
    Variable, VariableValue, OrderItem, Cart
)
from utils.product_helpers import (
    to_api_product,
    to_admin_lean_product,
    fetch_variants_by_product_ids,
    fetch_admin_lean_products,
    fetch_product_metadata_map,
    to_list,
    to_spec_list,
)
from utils.slugify_utils import slugify
from config.product_cache import (
    invalidate_catalog_cache,
    invalidate_product_cache,
    get_admin_product_list_cache,
    set_admin_product_list_cache,
)

logger = logging.getLogger(__name__)


def parse_decimal(val, default=None):
    if val is None or val == "":
        return default
    try:
        return float(Decimal(str(val).strip()))
    except (InvalidOperation, ValueError, TypeError):
        return default


def parse_int(val, default=0):
    if val is None or val == "":
        return default
    try:
        return int(float(str(val).strip()))
    except (ValueError, TypeError):
        return default


def parse_category_id(val):
    if val is None or val == "" or val == 0 or val == "0":
        return None
    try:
        cat_id = int(val)
        if Category.objects.filter(id=cat_id).exists():
            return cat_id
        return None
    except (ValueError, TypeError):
        return None


def _ensure_unique_slug(raw_slug, exclude_product_id=None):
    base = slugify(raw_slug or "product") or "product"
    candidate = base
    suffix = 2
    while True:
        qs = Product.objects.filter(slug=candidate)
        if exclude_product_id is not None:
            qs = qs.exclude(id=exclude_product_id)
        if not qs.exists():
            return candidate
        candidate = f"{base}-{suffix}"
        suffix += 1


def _validate_product_payload(body, is_create=True):
    """
    Validates product payload and returns (errors_dict, first_message).
    """
    errors = {}
    status_val = str(body.get("status") or "active").strip().lower()
    is_partial_toggle = (not is_create) and ("status" in body) and not any(
        k in body for k in ("name", "price", "sellingPrice", "mrp", "variants")
    )
    if is_partial_toggle:
        if status_val not in ("active", "draft", "archived"):
            errors["status"] = "Invalid status value."
        return errors, next(iter(errors.values()), None)

    if is_create or ("name" in body):
        name = str(body.get("name") or "").strip()
        if not name:
            errors["name"] = "Product name is required."

    if "categoryId" in body and body.get("categoryId") not in (None, "", 0, "0"):
        raw_cat = body.get("categoryId")
        if parse_category_id(raw_cat) is None:
            errors["categoryId"] = f"Selected category ({raw_cat}) does not exist."

    price_present = is_create or ("sellingPrice" in body) or ("price" in body)
    raw_price = body.get("sellingPrice") if "sellingPrice" in body else body.get("price")
    num_price = parse_decimal(raw_price) if price_present else None
    raw_mrp = body.get("mrp")
    num_mrp = parse_decimal(raw_mrp)

    if price_present and raw_price is not None and raw_price != "":
        if num_price is None or num_price < 0 or (num_price == 0 and status_val != "draft"):
            errors["price"] = "Selling price must be greater than ₹0."
    elif is_create and status_val != "draft" and not (body.get("variants") or []):
        errors["price"] = "Selling price must be greater than ₹0."

    if num_mrp is not None and num_mrp < 0:
        errors["mrp"] = "MRP cannot be negative."
    if num_price is not None and num_mrp is not None and num_mrp > 0 and num_price > num_mrp:
        errors["price"] = "Selling price cannot be greater than MRP."

    raw_stock = body.get("stock") if "stock" in body else body.get("stockQuantity")
    if raw_stock is not None and str(raw_stock).strip() != "":
        st_num = parse_int(raw_stock, default=0)
        if st_num < 0:
            errors["stock"] = "Stock quantity cannot be negative."

    variants_in = body.get("variants")
    if isinstance(variants_in, list):
        for v_idx, v in enumerate(variants_in):
            if not isinstance(v, dict):
                continue
            vp = parse_decimal(v.get("price"))
            vm = parse_decimal(v.get("mrp"))
            if vp is not None and (vp < 0 or (vp == 0 and status_val != "draft")):
                errors[f"variants.{v_idx}.price"] = f"Variant #{v_idx + 1} selling price must be greater than ₹0."
            if vp is not None and vm is not None and vm > 0 and vp > vm:
                errors[f"variants.{v_idx}.price"] = f"Variant #{v_idx + 1} selling price cannot exceed MRP."
            for s_idx, sz in enumerate(v.get("sizes") or []):
                if not isinstance(sz, dict):
                    continue
                sp = parse_decimal(sz.get("price"))
                sm = parse_decimal(sz.get("mrp"))
                ss = parse_int(sz.get("stock"), default=0)
                s_label = sz.get("size") or sz.get("sizeName") or f"#{s_idx + 1}"
                if ss < 0:
                    errors[f"sizes.{s_label}.stock"] = f"Size {s_label} stock cannot be negative."
                if sp is not None and (sp < 0 or (sp == 0 and status_val != "draft")):
                    errors[f"sizes.{s_label}.price"] = f"Size {s_label} selling price must be greater than ₹0."
                if sp is not None and sm is not None and sm > 0 and sp > sm:
                    errors[f"sizes.{s_label}.price"] = f"Size {s_label} selling price cannot exceed MRP."

    return errors, next(iter(errors.values()), None)


def save_product_metadata(product, body):
    """
    Safely upserts all auxiliary metadata tables:
    ProductDescription, ProductInventory, ProductPolicy, ProductShipping, ProductTax, ProductSeo, ProductFilter.
    """
    # 1. ProductDescription
    desc_in = body.get("details", {}).get("description") or body.get("descriptionDetails") or {}
    short_desc = body.get("shortDescription") or desc_in.get("shortDescription") or desc_in.get("short_description")
    full_desc = body.get("fullDescription") or body.get("description") or desc_in.get("fullDescription") or desc_in.get("full_description")
    highlights = body.get("highlights") or desc_in.get("highlights") or []
    specifications = body.get("specifications") or desc_in.get("specifications") or []
    wash_care = body.get("washCare") or desc_in.get("wash_care") or []
    package_contents = body.get("packageContents") or desc_in.get("package_contents") or []
    size_measurements = body.get("sizeMeasurements") or body.get("size_measurements")
    size_pricing = body.get("sizePricing") or body.get("size_pricing")
    variant_size_pricing = body.get("variantSizePricing") or body.get("variant_size_pricing")

    # Auto-extract size pricing from variants list if not explicitly provided
    variants_input = body.get("variants")
    if isinstance(variants_input, list) and variants_input:
        if not size_pricing:
            extracted_pricing = {}
            for v in variants_input:
                v_sizes = v.get("sizes") or []
                if isinstance(v_sizes, list):
                    for sz in v_sizes:
                        if isinstance(sz, dict):
                            s_name = sz.get("size") or sz.get("sizeName")
                            if s_name and (sz.get("price") is not None or sz.get("mrp") is not None):
                                if s_name not in extracted_pricing:
                                    extracted_pricing[s_name] = {
                                        "price": str(sz.get("price") or ""),
                                        "mrp": str(sz.get("mrp") or ""),
                                        "costPrice": str(sz.get("costPrice") or ""),
                                        "sku": str(sz.get("sku") or ""),
                                        "stock": str(sz.get("stock") or ""),
                                    }
            if extracted_pricing:
                size_pricing = extracted_pricing

        if not variant_size_pricing:
            extracted_var_pricing = {}
            for v_idx, v in enumerate(variants_input):
                v_sizes = v.get("sizes") or []
                if isinstance(v_sizes, list):
                    v_map = {}
                    for sz in v_sizes:
                        if isinstance(sz, dict):
                            s_name = sz.get("size") or sz.get("sizeName")
                            if s_name and (sz.get("price") is not None or sz.get("mrp") is not None):
                                v_map[s_name] = {
                                    "price": str(sz.get("price") or ""),
                                    "mrp": str(sz.get("mrp") or ""),
                                    "costPrice": str(sz.get("costPrice") or ""),
                                    "sku": str(sz.get("sku") or ""),
                                    "stock": str(sz.get("stock") or ""),
                                }
                    if v_map:
                        extracted_var_pricing[str(v_idx)] = v_map
                        if v.get("sku"):
                            extracted_var_pricing[str(v["sku"])] = v_map
            if extracted_var_pricing:
                variant_size_pricing = extracted_var_pricing

    filt_in = body.get("filters") or {}
    known_filter_fields = {"tags", "fabric", "pattern", "sleeve", "neck", "fit", "occasion", "season", "colorFamily", "color_family"}
    attr_key_names = {
        "material": "Material",
        "cardSlots": "Card Slots",
        "card_slots": "Card Slots",
        "compartments": "Compartments",
        "closureType": "Closure Type",
        "closure_type": "Closure Type",
        "coinPocket": "Coin Pocket",
        "coin_pocket": "Coin Pocket",
        "soleMaterial": "Sole Material",
        "sole_material": "Sole Material",
        "upperMaterial": "Upper Material",
        "upper_material": "Upper Material",
    }
    filter_specs = []
    for k, v in filt_in.items():
        if k not in known_filter_fields and v:
            val_str = str(v).strip()
            if val_str:
                label = attr_key_names.get(k, k.replace("_", " ").title())
                filter_specs.append({"key": label, "value": val_str})

    ship_meta_in = body.get("shipping") or {}
    has_free_deliv_flag = "isFreeDelivery" in ship_meta_in or "isFreeDelivery" in body
    is_free_delivery_val = bool(
        ship_meta_in.get("isFreeDelivery") if "isFreeDelivery" in ship_meta_in else body.get("isFreeDelivery", False)
    )

    if short_desc or full_desc or highlights or specifications or wash_care or package_contents or size_measurements or size_pricing or variant_size_pricing or filter_specs or has_free_deliv_flag:
        d, _ = ProductDescription.objects.get_or_create(product=product)
        if short_desc is not None:
            d.short_description = str(short_desc).strip() or None
        if full_desc is not None:
            d.full_description = str(full_desc).strip() or None
        if highlights is not None:
            d.highlights = to_list(highlights)
        clean_specs = to_spec_list(specifications) if specifications is not None else []
        existing_keys = {sp.get("key") for sp in clean_specs if isinstance(sp, dict)}
        for fsp in filter_specs:
            if fsp["key"] not in existing_keys:
                clean_specs.append(fsp)

        # Existing specifications mapping to prevent wiping out data during partial updates
        raw_existing_specs = d.specifications if isinstance(d.specifications, list) else []
        existing_map = {}
        for esp in raw_existing_specs:
            if isinstance(esp, dict) and esp.get("key") is not None:
                existing_map[esp.get("key")] = esp.get("value")

        import json
        if has_free_deliv_flag:
            clean_specs = [sp for sp in clean_specs if sp.get("key") != "_is_free_delivery"]
            clean_specs.append({"key": "_is_free_delivery", "value": "true" if is_free_delivery_val else "false"})
        elif "_is_free_delivery" in existing_map:
            clean_specs.append({"key": "_is_free_delivery", "value": existing_map["_is_free_delivery"]})

        if size_measurements and isinstance(size_measurements, dict):
            clean_specs = [sp for sp in clean_specs if sp.get("key") != "_size_measurements"]
            clean_specs.append({"key": "_size_measurements", "value": json.dumps(size_measurements)})
        elif "_size_measurements" in existing_map and not any(sp.get("key") == "_size_measurements" for sp in clean_specs):
            clean_specs.append({"key": "_size_measurements", "value": existing_map["_size_measurements"]})

        if size_pricing and isinstance(size_pricing, dict):
            clean_specs = [sp for sp in clean_specs if sp.get("key") != "_size_pricing"]
            clean_specs.append({"key": "_size_pricing", "value": json.dumps(size_pricing)})
        elif "_size_pricing" in existing_map and not any(sp.get("key") == "_size_pricing" for sp in clean_specs):
            clean_specs.append({"key": "_size_pricing", "value": existing_map["_size_pricing"]})

        if variant_size_pricing and isinstance(variant_size_pricing, dict):
            clean_specs = [sp for sp in clean_specs if sp.get("key") != "_variant_size_pricing"]
            clean_specs.append({"key": "_variant_size_pricing", "value": json.dumps(variant_size_pricing)})
        elif "_variant_size_pricing" in existing_map and not any(sp.get("key") == "_variant_size_pricing" for sp in clean_specs):
            clean_specs.append({"key": "_variant_size_pricing", "value": existing_map["_variant_size_pricing"]})

        d.specifications = clean_specs
        if wash_care is not None:
            d.wash_care = to_list(wash_care)
        if package_contents is not None:
            d.package_contents = to_list(package_contents)
        d.save()

    # 2. ProductInventory
    inv_in = body.get("inventory") or {}
    sku = body.get("sku") or inv_in.get("sku")
    manage_stock = body.get("manageStock") if body.get("manageStock") is not None else inv_in.get("manageStock", True)
    stock_qty = body.get("stockQuantity") or body.get("stock") or inv_in.get("stockQuantity") or inv_in.get("stock_quantity")
    low_stock = body.get("lowStockThreshold") or body.get("lowStockAlert") or inv_in.get("lowStockThreshold") or inv_in.get("low_stock_threshold")
    stock_status = body.get("stockStatus") or inv_in.get("stockStatus") or inv_in.get("stock_status")

    if sku is not None or stock_qty is not None or low_stock is not None or stock_status is not None:
        clean_sku = str(sku).strip() if (sku and str(sku).strip()) else None
        inv, _ = ProductInventory.objects.get_or_create(
            product=product,
            defaults={
                "sku": clean_sku,
                "manage_stock": bool(manage_stock) if manage_stock is not None else True,
                "stock_quantity": parse_int(stock_qty, default=0),
                "low_stock_threshold": parse_int(low_stock, default=5),
                "stock_status": str(stock_status).strip() if stock_status else "in_stock",
            }
        )
        if sku is not None:
            inv.sku = clean_sku
        if manage_stock is not None:
            inv.manage_stock = bool(manage_stock)
        if stock_qty is not None:
            inv.stock_quantity = parse_int(stock_qty, default=0)
        if low_stock is not None:
            inv.low_stock_threshold = parse_int(low_stock, default=5)
        if stock_status is not None:
            inv.stock_status = str(stock_status).strip() or ("in_stock" if inv.stock_quantity > 0 else "out_of_stock")
        else:
            inv.stock_status = "in_stock" if inv.stock_quantity > 0 else "out_of_stock"
        inv.save()

    # 3. ProductPolicy
    pol_in = body.get("policies") or body.get("details", {}).get("policies") or {}
    ret_pol = body.get("returnPolicy") or pol_in.get("returnPolicy") or pol_in.get("return_policy")
    war_per = body.get("warrantyPeriod") or pol_in.get("warrantyPeriod") or pol_in.get("warranty_period")
    badges = body.get("serviceBadges") or pol_in.get("serviceBadges") or pol_in.get("service_badges")

    cleaned_badges = to_list(badges) if badges is not None else []
    if ret_pol or war_per or len(cleaned_badges) > 0:
        pol, _ = ProductPolicy.objects.get_or_create(product=product)
        if ret_pol is not None:
            pol.return_policy = str(ret_pol).strip() or "7 Days Return & Exchange"
        if war_per is not None:
            pol.warranty_period = str(war_per).strip() or "No Warranty"
        if badges is not None:
            pol.service_badges = cleaned_badges
        pol.save()

    # 4. ProductShipping
    ship_in = body.get("shipping") or {}
    if ship_in:
        from utils.delivery_engine import ensure_delivery_schema
        ensure_delivery_schema()
        s, _ = ProductShipping.objects.get_or_create(product=product)
        if "weight" in ship_in:
            s.weight = parse_decimal(ship_in["weight"])
        if "length" in ship_in:
            s.length = parse_decimal(ship_in["length"])
        if "width" in ship_in:
            s.width = parse_decimal(ship_in["width"])
        if "height" in ship_in:
            s.height = parse_decimal(ship_in["height"])
        if "shippingClass" in ship_in or "shipping_class" in ship_in:
            s.shipping_class = str(ship_in.get("shippingClass") or ship_in.get("shipping_class") or "standard").strip()
        if "packageType" in ship_in or "package_type" in ship_in:
            s.package_type = str(ship_in.get("packageType") or ship_in.get("package_type") or "box").strip()
        if "fragile" in ship_in:
            s.fragile = bool(ship_in["fragile"])
        if "dispatchDays" in ship_in or "dispatch_days" in ship_in:
            try:
                s.dispatch_days = max(0, int(ship_in.get("dispatchDays") if "dispatchDays" in ship_in else ship_in.get("dispatch_days") or 0))
            except (TypeError, ValueError):
                s.dispatch_days = 0
        if "codEligible" in ship_in or "cod_eligible" in ship_in:
            raw_cod = ship_in.get("codEligible") if "codEligible" in ship_in else ship_in.get("cod_eligible")
            s.cod_eligible = bool(raw_cod)
        if "deliveryNote" in ship_in or "delivery_note" in ship_in:
            s.delivery_note = str(ship_in.get("deliveryNote") if "deliveryNote" in ship_in else ship_in.get("delivery_note") or "").strip() or None
        s.save()

    # 7. ProductFilter
    filt_in = body.get("filters") or {}
    tags_in = body.get("tags") or filt_in.get("tags") or []
    if filt_in or tags_in:
        f, _ = ProductFilter.objects.get_or_create(product=product)
        if tags_in is not None:
            f.tags = to_list(tags_in)
        for attr in ("fabric", "pattern", "sleeve", "neck", "fit", "occasion", "season"):
            if attr in filt_in:
                val = str(filt_in[attr] or "").strip()
                setattr(f, attr, val or None)
        if "colorFamily" in filt_in or "color_family" in filt_in:
            val = str(filt_in.get("colorFamily") or filt_in.get("color_family") or "").strip()
            f.color_family = val or None
        f.save()


def sync_product_variants(product, variants_in):
    """
    Safely synchronizes variants, images, sizes, and attributes for product.
    Updates existing variants in-place to avoid breaking restricted foreign keys (OrderItem, Cart).
    """
    if not isinstance(variants_in, list):
        return

    # Build attribute resolution cache
    val_map = {}
    try:
        var_values = list(VariableValue.objects.select_related("variable").all())
        for vv in var_values:
            if vv.variable and vv.variable.name and vv.label:
                val_map[f"{vv.variable.name.lower()}::{vv.label.lower()}"] = vv.id
                # Generic size aliases for Men Footwear Size, Men Waist Size, Free Size, Size
                if vv.variable.variable_type == "size" or "size" in vv.variable.name.lower():
                    val_map[f"size::{vv.label.lower()}"] = vv.id
                    val_map[vv.label.lower()] = vv.id
                # Generic colour aliases
                if vv.variable.variable_type == "color" or "colour" in vv.variable.name.lower() or "color" in vv.variable.name.lower():
                    val_map[f"colour::{vv.label.lower()}"] = vv.id
                    val_map[f"color::{vv.label.lower()}"] = vv.id
    except Exception as err:
        logger.warning("Could not build variable value map: %s", err)

    existing_variants = list(ProductVariant.objects.filter(product=product).order_by("id"))
    num_existing = len(existing_variants)
    num_incoming = len(variants_in)

    reused_ids = [pv.id for pv in existing_variants[:num_incoming]]
    if reused_ids:
        VariantImage.objects.filter(variant_id__in=reused_ids).delete()
        VariantSize.objects.filter(variant_id__in=reused_ids).delete()
        placeholders = ",".join(["%s"] * len(reused_ids))
        with connection.cursor() as cursor:
            cursor.execute(f"DELETE FROM variant_value_pivot WHERE variant_id IN ({placeholders})", reused_ids)

    images_to_create = []
    sizes_to_create = []
    pivot_pairs = []
    cached_var_targets = {}

    for idx, v in enumerate(variants_in):
        price = parse_decimal(v.get("price"), default=product.selling_price or 0.0)
        mrp = parse_decimal(v.get("mrp"), default=product.mrp or 0.0)
        stock = parse_int(v.get("stock"), default=0)
        sort_order = parse_int(v.get("sortOrder"), default=idx)

        # Sizes
        sizes_in = v.get("sizes") or []
        if isinstance(sizes_in, list) and sizes_in:
            size_stock_sum = sum(parse_int(sz.get("stock")) for sz in sizes_in if isinstance(sz, dict))
            if size_stock_sum > 0:
                stock = size_stock_sum

        v_sku = str(v.get("sku") or "").strip() or None
        if idx < num_existing:
            pv = existing_variants[idx]
            pv.sku = v_sku
            pv.price = price
            pv.mrp = mrp
            pv.stock = stock
            pv.sort_order = sort_order
            pv.save()
        else:
            pv = ProductVariant.objects.create(
                product=product,
                sku=v_sku,
                price=price,
                mrp=mrp,
                stock=stock,
                sort_order=sort_order,
            )

        # Queue images for bulk insert
        imgs_in = v.get("images") or []
        if not imgs_in and v.get("image"):
            imgs_in = [v["image"]]
        for img_idx, img_url in enumerate(imgs_in):
            if img_url and str(img_url).strip():
                images_to_create.append(
                    VariantImage(variant=pv, image_url=str(img_url).strip(), sort_order=img_idx)
                )

        # Queue sizes for bulk insert
        for sz in sizes_in:
            if isinstance(sz, dict):
                s_name = str(sz.get("sizeName") or sz.get("name") or sz.get("size") or "").strip()
                s_stock = parse_int(sz.get("stock"), default=0)
                s_sku = str(sz.get("sku") or "").strip() or (f"{v_sku}-{s_name}" if v_sku else f"SKU-{product.id}-{pv.id}-{s_name}")
                s_price = parse_decimal(sz.get("price"), default=price)
                s_mrp = parse_decimal(sz.get("mrp"), default=mrp)
                s_cost = parse_decimal(sz.get("costPrice")) if sz.get("costPrice") is not None else None
                if s_name:
                    sizes_to_create.append(
                        VariantSize(
                            variant=pv,
                            size_name=s_name,
                            stock=s_stock,
                            sku=s_sku,
                            price=s_price,
                            mrp=s_mrp,
                            cost_price=s_cost,
                        )
                    )

        # Resolve attribute variable values
        attrs = v.get("attributes")
        if isinstance(attrs, dict) and attrs:
            for k, val in attrs.items():
                if not val or not str(val).strip():
                    continue
                k_str = str(k).strip().lower()
                val_str = str(val).strip().lower()
                matched_id = val_map.get(f"{k_str}::{val_str}") if val_map else None
                if not matched_id and val_map:
                    matched_id = val_map.get(val_str)

                if not matched_id:
                    try:
                        if k_str not in cached_var_targets:
                            if "colour" in k_str or "color" in k_str:
                                cached_var_targets[k_str] = Variable.objects.filter(Q(name__icontains="colour") | Q(name__icontains="color")).first()
                            elif "size" in k_str:
                                cached_var_targets[k_str] = Variable.objects.filter(Q(name__icontains="size")).first()
                            else:
                                cached_var_targets[k_str] = Variable.objects.filter(name__iexact=str(k).strip()).first()
                        v_target = cached_var_targets.get(k_str)

                        if v_target:
                            new_vv, _ = VariableValue.objects.get_or_create(
                                variable=v_target,
                                label=str(val).strip(),
                                defaults={"value": str(val).strip().lower()}
                            )
                            matched_id = new_vv.id
                            if val_map is not None:
                                val_map[f"{k_str}::{val_str}"] = matched_id
                                val_map[val_str] = matched_id
                    except Exception as auto_err:
                        logger.warning("Could not auto-create variable value for %s=%s: %s", k, val, auto_err)

                if matched_id:
                    pivot_pairs.append((pv.id, matched_id))

    if images_to_create:
        VariantImage.objects.bulk_create(images_to_create, batch_size=100)
    if sizes_to_create:
        VariantSize.objects.bulk_create(sizes_to_create, batch_size=100)
    if pivot_pairs:
        unique_pairs = list(dict.fromkeys(pivot_pairs))
        with connection.cursor() as cursor:
            cursor.executemany(
                "INSERT INTO variant_value_pivot (variant_id, variable_value_id) VALUES (%s, %s) ON CONFLICT DO NOTHING",
                unique_pairs
            )

    # Surplus variants: clean up or preserve if referenced by orders/cart
    if num_incoming < num_existing:
        for pv in existing_variants[num_incoming:]:
            has_orders = OrderItem.objects.filter(variant=pv).exists()
            has_cart = Cart.objects.filter(variant=pv).exists()
            if has_orders or has_cart:
                pv.stock = 0
                pv.save()
            else:
                try:
                    pv.delete()
                except Exception as del_err:
                    logger.warning("Could not delete surplus variant %s: %s", pv.id, del_err)
                    pv.stock = 0
                    pv.save()


class AdminProductListView(APIView):
    permission_classes = [IsAdminUserStrict]

    def get(self, request):
        page = max(1, int(request.query_params.get("page", 1)))
        limit_param = request.query_params.get("limit")
        if limit_param and str(limit_param).strip().lower() in ("all", "0"):
            limit = 500
        elif limit_param:
            limit = max(1, min(500, int(limit_param)))
        else:
            limit = 100
        category_id = request.query_params.get("categoryId")
        search = request.query_params.get("search")
        status_filter = request.query_params.get("status")
        brand_filter = (request.query_params.get("brand") or "").strip()
        sort_by = (request.query_params.get("sort") or "newest").strip().lower()
        low_stock_only = str(request.query_params.get("lowStock") or "").strip().lower() in ("true", "1")
        refresh = str(request.query_params.get("refresh", "false")).lower() in ("true", "1")

        cache_query_hash = (
            f"cat={category_id or 'all'}&page={page}&limit={limit}"
            f"&s={search or 'none'}&st={status_filter or 'all'}"
            f"&br={brand_filter or 'all'}&sort={sort_by}&low={1 if low_stock_only else 0}"
        )
        if not refresh:
            cached = get_admin_product_list_cache(cache_query_hash)
            if cached is not None:
                return Response(cached, status=status.HTTP_200_OK)

        qs = Product.objects.all()
        if category_id:
            qs = qs.filter(category_id=category_id)
        if search:
            qs = qs.filter(name__icontains=search)
        if status_filter and str(status_filter).strip().lower() not in ("all", ""):
            qs = qs.filter(status=str(status_filter).strip().lower())
        if brand_filter:
            qs = qs.filter(brand__iexact=brand_filter)
        if low_stock_only:
            low_pids = list(
                ProductInventory.objects.filter(
                    stock_quantity__lte=F("low_stock_threshold")
                ).values_list("product_id", flat=True)
            )
            qs = qs.filter(id__in=low_pids)

        if sort_by == "price_asc":
            qs = qs.order_by("selling_price", "-id")
        elif sort_by == "price_desc":
            qs = qs.order_by("-selling_price", "-id")
        elif sort_by == "stock_asc":
            qs = qs.annotate(
                _inv_stock=Subquery(
                    ProductInventory.objects.filter(product_id=OuterRef("pk")).values("stock_quantity")[:1]
                )
            ).order_by("_inv_stock", "-id")
        else:
            qs = qs.order_by("-id")

        total = qs.count()
        start = (page - 1) * limit
        products = list(qs[start:start+limit])
        product_ids = [p.id for p in products]

        variants_map, inv_map = fetch_admin_lean_products(product_ids) if product_ids else ({}, {})

        data_list = [to_admin_lean_product(p, variants_map.get(p.id), inv_map.get(p.id), include_cost_price=True) for p in products]

        summary = None
        if page == 1:
            try:
                with connection.cursor() as cursor:
                    cursor.execute("""
                        SELECT
                            COUNT(*) AS total_count,
                            COALESCE(SUM(CASE WHEN status = 'active' THEN 1 ELSE 0 END), 0) AS active_count,
                            COALESCE(SUM(CASE WHEN status = 'draft' THEN 1 ELSE 0 END), 0) AS draft_count,
                            (SELECT COUNT(*) FROM product_inventory WHERE stock_quantity <= COALESCE(low_stock_threshold, 5)) AS low_stock_count
                        FROM products;
                    """)
                    s_row = cursor.fetchone()
                    if s_row:
                        summary = {
                            "total": int(s_row[0] or 0),
                            "active": int(s_row[1] or 0),
                            "drafts": int(s_row[2] or 0),
                            "lowStock": int(s_row[3] or 0),
                        }
            except Exception as sum_err:
                logger.warning("Could not compute product summary stats: %s", sum_err)

        resp_payload = {
            "success": True,
            "data": data_list,
            "pagination": {
                "page": page,
                "limit": limit,
                "total": total,
                "totalPages": math.ceil(total / limit) if limit else 1,
            },
            "summary": summary,
        }
        set_admin_product_list_cache(cache_query_hash, resp_payload)
        return Response(resp_payload, status=status.HTTP_200_OK)

    def post(self, request):
        try:
            body = request.data or {}
            errors, err_msg = _validate_product_payload(body, is_create=True)
            if errors:
                return Response(
                    {"success": False, "message": err_msg or "Validation failed.", "errors": errors},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            name = (body.get("name") or "").strip()
            slug_val = _ensure_unique_slug((body.get("slug") or slugify(name)).strip())
            cat_id = parse_category_id(body.get("categoryId"))
            is_var = bool(body.get("isVariableProduct") if "isVariableProduct" in body else body.get("isVariable", False))

            with transaction.atomic():
                product = Product.objects.create(
                    name=name,
                    category_id=cat_id,
                    is_variable=is_var,
                    is_new=bool(body.get("isNew", True)),
                    slug=slug_val,
                    brand=(body.get("brand") or "").strip() or None,
                    status=body.get("status", "active"),
                    mrp=parse_decimal(body.get("mrp")),
                    selling_price=parse_decimal(body.get("sellingPrice") if "sellingPrice" in body else body.get("price")),
                    cost_price=parse_decimal(body.get("costPrice")),
                    pricing_mode=body.get("pricingMode", "same_price"),
                    video_url=(body.get("videoUrl") or body.get("productVideoUrl") or "").strip() or None,
                )

                # Save auxiliary metadata
                save_product_metadata(product, body)

                # Save variants
                variants_in = body.get("variants") or []
                if variants_in:
                    sync_product_variants(product, variants_in)
                elif not is_var:
                    pv = ProductVariant.objects.create(
                        product=product,
                        price=product.selling_price or 0.0,
                        mrp=product.mrp or 0.0,
                        stock=parse_int(body.get("stock") or body.get("stockQuantity"), default=0),
                        sort_order=0,
                    )
                    img_url = body.get("image")
                    if img_url:
                        VariantImage.objects.create(variant=pv, image_url=str(img_url).strip(), sort_order=0)

            invalidate_product_cache(product.id, slug=product.slug)
            invalidate_catalog_cache()
            variants_map = fetch_variants_by_product_ids([product.id])
            meta_map = fetch_product_metadata_map([product.id])
            data = to_api_product(product, variants_map.get(product.id), meta_map.get(product.id), include_cost_price=True)

            return Response({
                "success": True,
                "message": "Product created successfully.",
                "data": data
            }, status=status.HTTP_201_CREATED)
        except Exception as e:
            logger.exception("AdminProductListView.post error: %s", e)
            return Response({"success": False, "message": f"Failed to create product: {str(e)}"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class AdminProductDetailView(APIView):
    permission_classes = [IsAdminUserStrict]

    def get(self, request, pk):
        product = Product.objects.filter(id=pk).first()
        if not product:
            return Response({"success": False, "message": "Product not found."}, status=status.HTTP_404_NOT_FOUND)

        variants_map = fetch_variants_by_product_ids([product.id])
        meta_map = fetch_product_metadata_map([product.id])
        data = to_api_product(product, variants_map.get(product.id), meta_map.get(product.id), include_cost_price=True)
        return Response({"success": True, "data": data}, status=status.HTTP_200_OK)

    def put(self, request, pk):
        try:
            product = Product.objects.filter(id=pk).first()
            if not product:
                return Response({"success": False, "message": "Product not found."}, status=status.HTTP_404_NOT_FOUND)

            old_slug = product.slug
            old_category = getattr(product, "category", None)
            old_cat_slug = old_category.slug if old_category else None

            body = request.data or {}
            errors, err_msg = _validate_product_payload(body, is_create=False)
            if errors:
                return Response(
                    {"success": False, "message": err_msg or "Validation failed.", "errors": errors},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            with transaction.atomic():
                for field in ("name", "brand", "status"):
                    if field in body:
                        val = body[field]
                        setattr(product, field, str(val).strip() if val is not None else None)

                if "isNew" in body:
                    product.is_new = bool(body["isNew"])

                if "slug" in body:
                    desired_slug = str(body["slug"]).strip() if body["slug"] else slugify(product.name)
                    product.slug = _ensure_unique_slug(desired_slug, exclude_product_id=product.id)

                if "pricingMode" in body or "pricing_mode" in body:
                    product.pricing_mode = str(body.get("pricingMode") or body.get("pricing_mode") or "same_price").strip()

                if "videoUrl" in body or "productVideoUrl" in body:
                    val = body.get("videoUrl") or body.get("productVideoUrl")
                    product.video_url = str(val).strip() if val else None

                if "categoryId" in body:
                    product.category_id = parse_category_id(body["categoryId"])

                if "isVariableProduct" in body or "isVariable" in body:
                    product.is_variable = bool(body.get("isVariableProduct") if "isVariableProduct" in body else body.get("isVariable"))

                if "mrp" in body:
                    product.mrp = parse_decimal(body["mrp"])

                if "sellingPrice" in body or "price" in body:
                    p_val = body.get("sellingPrice") if "sellingPrice" in body else body.get("price")
                    product.selling_price = parse_decimal(p_val)

                if "costPrice" in body:
                    product.cost_price = parse_decimal(body["costPrice"])

                product.save()

                # Update metadata
                save_product_metadata(product, body)

                # Update variants
                if "variants" in body and isinstance(body["variants"], list):
                    sync_product_variants(product, body["variants"])
                elif not product.is_variable:
                    existing_v = ProductVariant.objects.filter(product=product).first()
                    if existing_v:
                        if "sellingPrice" in body or "price" in body:
                            p_val = body.get("sellingPrice") if "sellingPrice" in body else body.get("price")
                            existing_v.price = parse_decimal(p_val, default=existing_v.price)
                        if "mrp" in body:
                            existing_v.mrp = parse_decimal(body.get("mrp"), default=existing_v.mrp)
                        if "stock" in body or "stockQuantity" in body:
                            s_val = body.get("stock") if "stock" in body else body.get("stockQuantity")
                            existing_v.stock = parse_int(s_val, default=existing_v.stock)
                        existing_v.save()
                        if "image" in body and body["image"]:
                            VariantImage.objects.filter(variant=existing_v).delete()
                            VariantImage.objects.create(variant=existing_v, image_url=str(body["image"]).strip(), sort_order=0)
                    elif "price" in body or "stock" in body or "image" in body:
                        pv = ProductVariant.objects.create(
                            product=product,
                            price=product.selling_price or 0.0,
                            mrp=product.mrp or 0.0,
                            stock=parse_int(body.get("stock") or body.get("stockQuantity"), default=0),
                            sort_order=0
                        )
                        if body.get("image"):
                            VariantImage.objects.create(variant=pv, image_url=str(body["image"]).strip(), sort_order=0)

            new_slug = product.slug
            new_category = getattr(product, "category", None)
            new_cat_slug = new_category.slug if new_category else None

            extra_paths = []
            if old_cat_slug:
                extra_paths.append(f"/category/{old_cat_slug}")
            if new_cat_slug:
                extra_paths.append(f"/category/{new_cat_slug}")
            extra_slugs = [old_slug] if old_slug and old_slug != new_slug else []

            invalidate_product_cache(
                product.id,
                slug=new_slug,
                extra_slugs=extra_slugs,
                category_slug=new_cat_slug,
                extra_paths=extra_paths
            )
            invalidate_catalog_cache()

            variants_map = fetch_variants_by_product_ids([product.id])
            meta_map = fetch_product_metadata_map([product.id])
            data = to_api_product(product, variants_map.get(product.id), meta_map.get(product.id), include_cost_price=True)

            return Response({
                "success": True,
                "message": "Product updated successfully.",
                "data": data
            }, status=status.HTTP_200_OK)
        except Exception as e:
            logger.exception("AdminProductDetailView.put error: %s", e)
            return Response({"success": False, "message": f"Failed to update product: {str(e)}"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    def delete(self, request, pk):
        product = Product.objects.filter(id=pk).first()
        if not product:
            return Response({"success": False, "message": "Product not found."}, status=status.HTTP_404_NOT_FOUND)
        pid = product.id
        pslug = product.slug
        pcat = getattr(product, "category", None)
        pcat_slug = pcat.slug if pcat else None
        product.delete()
        invalidate_product_cache(pid, slug=pslug, category_slug=pcat_slug)
        invalidate_catalog_cache()
        return Response({"success": True, "message": "Product deleted successfully."}, status=status.HTTP_200_OK)


class AdminProductBulkDeleteView(APIView):
    permission_classes = [IsAdminUserStrict]

    def delete(self, request):
        ids = (request.data or {}).get("ids") or []
        if not ids:
            return Response({"success": False, "message": "IDs required for bulk delete."}, status=status.HTTP_400_BAD_REQUEST)
        Product.objects.filter(id__in=ids).delete()
        invalidate_catalog_cache()
        return Response({"success": True, "message": f"{len(ids)} products deleted."}, status=status.HTTP_200_OK)


class AdminProductSeedCatalogView(APIView):
    permission_classes = [IsAdminUserStrict]

    def post(self, request):
        invalidate_catalog_cache()
        return Response({"success": True, "message": "Catalog seeded."}, status=status.HTTP_200_OK)


def _sync_inventory_stock_from_variants(product_id):
    """Recalculates total variant stock and updates ProductInventory.stock_quantity & status."""
    variants = list(ProductVariant.objects.filter(product_id=product_id))
    total_qty = sum(max(0, int(v.stock or 0)) for v in variants)
    inv, _ = ProductInventory.objects.get_or_create(product_id=product_id)
    inv.stock_quantity = total_qty
    inv.stock_status = "in_stock" if total_qty > 0 else "out_of_stock"
    inv.save(update_fields=["stock_quantity", "stock_status"])


class AdminVariantListView(APIView):
    permission_classes = [IsAdminUserStrict]

    def get(self, request, product_id):
        v_map = fetch_variants_by_product_ids([product_id])
        return Response({"success": True, "data": v_map.get(int(product_id), [])}, status=status.HTTP_200_OK)

    def post(self, request, product_id):
        product = Product.objects.filter(id=product_id).first()
        if not product:
            return Response({"success": False, "message": "Product not found."}, status=status.HTTP_404_NOT_FOUND)
        body = request.data or {}
        v = ProductVariant.objects.create(
            product_id=product_id,
            price=parse_decimal(body.get("price"), default=product.selling_price or 0.0),
            mrp=parse_decimal(body.get("mrp"), default=product.mrp or 0.0),
            stock=parse_int(body.get("stock"), default=0),
            sort_order=parse_int(body.get("sortOrder"), default=0)
        )
        for img in body.get("images", []):
            if img and str(img).strip():
                VariantImage.objects.create(variant=v, image_url=str(img).strip())
        for sz in body.get("sizes", []):
            s_name = str(sz.get("sizeName") or sz.get("name") or sz.get("size") or "").strip()
            if s_name:
                VariantSize.objects.create(variant=v, size_name=s_name, stock=parse_int(sz.get("stock"), default=0))

        _sync_inventory_stock_from_variants(int(product_id))
        invalidate_product_cache(int(product_id))
        invalidate_catalog_cache()
        return Response({"success": True, "message": "Variant created.", "data": {"id": v.id}}, status=status.HTTP_201_CREATED)

    def put(self, request, product_id):
        product = Product.objects.filter(id=product_id).first()
        if not product:
            return Response({"success": False, "message": "Product not found."}, status=status.HTTP_404_NOT_FOUND)

        variants_in = request.data if isinstance(request.data, list) else (request.data.get("variants") or [])
        sync_product_variants(product, variants_in)
        _sync_inventory_stock_from_variants(int(product_id))
        invalidate_product_cache(int(product_id))
        invalidate_catalog_cache()

        v_map = fetch_variants_by_product_ids([product_id])
        return Response({"success": True, "message": "Variants replaced successfully.", "data": v_map.get(int(product_id), [])}, status=status.HTTP_200_OK)


class AdminVariantDetailView(APIView):
    permission_classes = [IsAdminUserStrict]

    def put(self, request, product_id, variant_id):
        v = ProductVariant.objects.filter(id=variant_id, product_id=product_id).first()
        if not v:
            return Response({"success": False, "message": "Variant not found."}, status=status.HTTP_404_NOT_FOUND)
        body = request.data or {}
        if "price" in body:
            v.price = parse_decimal(body["price"], default=v.price)
        if "mrp" in body:
            v.mrp = parse_decimal(body["mrp"], default=v.mrp)
        if "stock" in body:
            v.stock = parse_int(body["stock"], default=v.stock)
        if "sortOrder" in body:
            v.sort_order = parse_int(body["sortOrder"], default=v.sort_order)
        v.save()

        if "images" in body:
            VariantImage.objects.filter(variant=v).delete()
            for img in body["images"]:
                if img and str(img).strip():
                    VariantImage.objects.create(variant=v, image_url=str(img).strip())

        _sync_inventory_stock_from_variants(int(product_id))
        invalidate_product_cache(int(product_id))
        invalidate_catalog_cache()
        return Response({"success": True, "message": "Variant updated."}, status=status.HTTP_200_OK)

    def delete(self, request, product_id, variant_id):
        v = ProductVariant.objects.filter(id=variant_id, product_id=product_id).first()
        if not v:
            return Response({"success": False, "message": "Variant not found."}, status=status.HTTP_404_NOT_FOUND)
        has_orders = OrderItem.objects.filter(variant=v).exists()
        if has_orders:
            v.stock = 0
            v.save()
            _sync_inventory_stock_from_variants(int(product_id))
            invalidate_product_cache(int(product_id))
            invalidate_catalog_cache()
            return Response({"success": True, "message": "Variant archived (referenced by existing orders)."}, status=status.HTTP_200_OK)

        v.delete()
        _sync_inventory_stock_from_variants(int(product_id))
        invalidate_product_cache(int(product_id))
        invalidate_catalog_cache()
        return Response({"success": True, "message": "Variant deleted."}, status=status.HTTP_200_OK)
