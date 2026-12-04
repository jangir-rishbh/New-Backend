import re
from datetime import datetime, timedelta, timezone
from django.db import connection
from config.product_cache import ENV_PREFIX, get_cache, set_cache, invalidate_delivery_cache

IST = timezone(timedelta(hours=5, minutes=30))
_SCHEMA_READY = False


def ensure_delivery_schema(force: bool = False):
    """Idempotently creates shipping_settings, delivery_zones & product_shipping columns on SQLite & Postgres."""
    global _SCHEMA_READY
    if _SCHEMA_READY and not force:
        return

    vendor = connection.vendor
    with connection.cursor() as cur:
        if vendor == "sqlite":
            cur.execute("""
                CREATE TABLE IF NOT EXISTS shipping_settings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    serviceability_mode TEXT DEFAULT 'pan_india',
                    warehouse_city TEXT DEFAULT 'Jodhpur',
                    warehouse_state TEXT DEFAULT 'Rajasthan',
                    warehouse_pincode TEXT DEFAULT '342001',
                    default_min_days INTEGER DEFAULT 3,
                    default_max_days INTEGER DEFAULT 5,
                    dispatch_cutoff_hour INTEGER DEFAULT 16,
                    skip_sundays BOOLEAN DEFAULT 0,
                    base_shipping_fee REAL DEFAULT 50.0,
                    free_delivery_min_order REAL DEFAULT 0.0,
                    free_delivery_min_qty INTEGER DEFAULT 2,
                    cod_enabled BOOLEAN DEFAULT 1,
                    cod_max_amount REAL DEFAULT 10000.0,
                    cod_fee REAL DEFAULT 0.0,
                    respect_product_free_shipping BOOLEAN DEFAULT 0,
                    unserviceable_message TEXT DEFAULT 'Sorry, we do not currently deliver to this location.',
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)
            cur.execute("PRAGMA table_info(shipping_settings);")
            setting_cols = {row[1] for row in cur.fetchall()}
            if "respect_product_free_shipping" not in setting_cols:
                cur.execute("ALTER TABLE shipping_settings ADD COLUMN respect_product_free_shipping BOOLEAN DEFAULT 0;")
            cur.execute("""
                CREATE TABLE IF NOT EXISTS delivery_zones (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    zone_name TEXT NOT NULL,
                    match_type TEXT DEFAULT 'city_state',
                    state TEXT,
                    city TEXT,
                    pincodes TEXT,
                    is_serviceable BOOLEAN DEFAULT 1,
                    min_days INTEGER DEFAULT 2,
                    max_days INTEGER DEFAULT 4,
                    shipping_fee_override REAL,
                    free_delivery_above REAL,
                    free_delivery_min_qty INTEGER,
                    cod_available BOOLEAN DEFAULT 1,
                    express_available BOOLEAN DEFAULT 1,
                    priority INTEGER DEFAULT 100,
                    is_active BOOLEAN DEFAULT 1,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)
            cur.execute("PRAGMA table_info(delivery_zones);")
            zone_cols = {row[1] for row in cur.fetchall()}
            if "free_delivery_min_qty" not in zone_cols:
                cur.execute("ALTER TABLE delivery_zones ADD COLUMN free_delivery_min_qty INTEGER;")
            cur.execute("PRAGMA table_info(product_shipping);")
            existing_cols = {row[1] for row in cur.fetchall()}
            if "dispatch_days" not in existing_cols:
                cur.execute("ALTER TABLE product_shipping ADD COLUMN dispatch_days INTEGER DEFAULT 0;")
            if "cod_eligible" not in existing_cols:
                cur.execute("ALTER TABLE product_shipping ADD COLUMN cod_eligible BOOLEAN DEFAULT 1;")
            if "delivery_note" not in existing_cols:
                cur.execute("ALTER TABLE product_shipping ADD COLUMN delivery_note TEXT;")
        else:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS shipping_settings (
                    id BIGSERIAL PRIMARY KEY,
                    serviceability_mode TEXT DEFAULT 'pan_india',
                    warehouse_city TEXT DEFAULT 'Jodhpur',
                    warehouse_state TEXT DEFAULT 'Rajasthan',
                    warehouse_pincode TEXT DEFAULT '342001',
                    default_min_days INTEGER DEFAULT 3,
                    default_max_days INTEGER DEFAULT 5,
                    dispatch_cutoff_hour INTEGER DEFAULT 16,
                    skip_sundays BOOLEAN DEFAULT FALSE,
                    base_shipping_fee NUMERIC(10, 2) DEFAULT 50.00,
                    free_delivery_min_order NUMERIC(10, 2) DEFAULT 0.00,
                    free_delivery_min_qty INTEGER DEFAULT 2,
                    cod_enabled BOOLEAN DEFAULT TRUE,
                    cod_max_amount NUMERIC(10, 2) DEFAULT 10000.00,
                    cod_fee NUMERIC(10, 2) DEFAULT 0.00,
                    respect_product_free_shipping BOOLEAN DEFAULT FALSE,
                    unserviceable_message TEXT DEFAULT 'Sorry, we do not currently deliver to this location.',
                    updated_at TIMESTAMPTZ DEFAULT NOW()
                );
            """)
            cur.execute("ALTER TABLE shipping_settings ADD COLUMN IF NOT EXISTS respect_product_free_shipping BOOLEAN DEFAULT FALSE;")
            cur.execute("""
                CREATE TABLE IF NOT EXISTS delivery_zones (
                    id BIGSERIAL PRIMARY KEY,
                    zone_name TEXT NOT NULL,
                    match_type TEXT DEFAULT 'city_state',
                    state TEXT,
                    city TEXT,
                    pincodes TEXT,
                    is_serviceable BOOLEAN DEFAULT TRUE,
                    min_days INTEGER DEFAULT 2,
                    max_days INTEGER DEFAULT 4,
                    shipping_fee_override NUMERIC(10, 2),
                    free_delivery_above NUMERIC(10, 2),
                    free_delivery_min_qty INTEGER,
                    cod_available BOOLEAN DEFAULT TRUE,
                    express_available BOOLEAN DEFAULT TRUE,
                    priority INTEGER DEFAULT 100,
                    is_active BOOLEAN DEFAULT TRUE,
                    created_at TIMESTAMPTZ DEFAULT NOW(),
                    updated_at TIMESTAMPTZ DEFAULT NOW()
                );
            """)
            cur.execute("ALTER TABLE delivery_zones ADD COLUMN IF NOT EXISTS free_delivery_min_qty INTEGER;")
            cur.execute("ALTER TABLE product_shipping ADD COLUMN IF NOT EXISTS dispatch_days INTEGER DEFAULT 0;")
            cur.execute("ALTER TABLE product_shipping ADD COLUMN IF NOT EXISTS cod_eligible BOOLEAN DEFAULT TRUE;")
            cur.execute("ALTER TABLE product_shipping ADD COLUMN IF NOT EXISTS delivery_note TEXT;")

        # Seed default singleton settings row if empty
        cur.execute("SELECT COUNT(*) FROM shipping_settings;")
        count = cur.fetchone()[0]
        if not count:
            cur.execute("""
                INSERT INTO shipping_settings (
                    id, serviceability_mode, warehouse_city, warehouse_state, warehouse_pincode,
                    default_min_days, default_max_days, dispatch_cutoff_hour, skip_sundays,
                    base_shipping_fee, free_delivery_min_order, free_delivery_min_qty,
                    cod_enabled, cod_max_amount, cod_fee, unserviceable_message
                ) VALUES (
                    1, 'pan_india', 'Jodhpur', 'Rajasthan', '342001',
                    3, 5, 16, %s,
                    50.0, 0.0, 2,
                    %s, 10000.0, 0.0, 'Sorry, we do not currently deliver to this location.'
                );
            """, [0 if vendor == "sqlite" else False, 1 if vendor == "sqlite" else True])

    _SCHEMA_READY = True


def serialize_shipping_setting(s):
    return {
        "id": s.id,
        "serviceabilityMode": s.serviceability_mode or "pan_india",
        "warehouseCity": s.warehouse_city or "Jodhpur",
        "warehouseState": s.warehouse_state or "Rajasthan",
        "warehousePincode": s.warehouse_pincode or "342001",
        "defaultMinDays": int(s.default_min_days if s.default_min_days is not None else 3),
        "defaultMaxDays": int(s.default_max_days if s.default_max_days is not None else 5),
        "dispatchCutoffHour": int(s.dispatch_cutoff_hour if s.dispatch_cutoff_hour is not None else 16),
        "skipSundays": bool(s.skip_sundays),
        "baseShippingFee": float(s.base_shipping_fee if s.base_shipping_fee is not None else 50.0),
        "freeDeliveryMinOrder": float(s.free_delivery_min_order or 0.0),
        "freeDeliveryMinQty": int(s.free_delivery_min_qty if s.free_delivery_min_qty is not None else 2),
        "codEnabled": bool(s.cod_enabled),
        "codMaxAmount": float(s.cod_max_amount if s.cod_max_amount is not None else 10000.0),
        "codFee": float(s.cod_fee or 0.0),
        "respectProductFreeShipping": bool(getattr(s, "respect_product_free_shipping", False)),
        "unserviceableMessage": s.unserviceable_message or "Sorry, we do not currently deliver to this location.",
    }


def serialize_delivery_zone(z):
    return {
        "id": z.id,
        "zoneName": z.zone_name,
        "matchType": z.match_type or "city_state",
        "state": z.state or "",
        "city": z.city or "",
        "pincodes": z.pincodes or "",
        "isServiceable": bool(z.is_serviceable),
        "minDays": int(z.min_days if z.min_days is not None else 2),
        "maxDays": int(z.max_days if z.max_days is not None else 4),
        "shippingFeeOverride": float(z.shipping_fee_override) if z.shipping_fee_override is not None else None,
        "freeDeliveryAbove": float(z.free_delivery_above) if z.free_delivery_above is not None else None,
        "freeDeliveryMinQty": int(z.free_delivery_min_qty) if getattr(z, "free_delivery_min_qty", None) is not None else None,
        "codAvailable": bool(z.cod_available),
        "expressAvailable": bool(z.express_available),
        "priority": int(z.priority if z.priority is not None else 100),
        "isActive": bool(z.is_active),
    }


def get_delivery_config():
    ensure_delivery_schema()
    cache_key = f"{ENV_PREFIX}:delivery:config"
    cached = get_cache(cache_key)
    if isinstance(cached, dict) and "settings" in cached and "zones" in cached:
        return cached

    from db.models import ShippingSetting, DeliveryZone
    setting_row = ShippingSetting.objects.order_by("id").first()
    if not setting_row:
        setting_row = ShippingSetting.objects.create(id=1)
    zones = [serialize_delivery_zone(z) for z in DeliveryZone.objects.order_by("priority", "id")]
    payload = {
        "settings": serialize_shipping_setting(setting_row),
        "zones": zones,
    }
    set_cache(cache_key, payload, ttl=300)
    return payload


def _parse_tokens(raw: str):
    if not raw:
        return []
    return [t.strip() for t in re.split(r"[,;\n]+", str(raw)) if t.strip()]


def match_delivery_zone(pincode="", city="", state="", zones=None):
    """Finds best matching active zone: exact pincode -> longest prefix -> city+state -> state."""
    pin = re.sub(r"\D", "", str(pincode or ""))
    city_norm = str(city or "").strip().lower()
    state_norm = str(state or "").strip().lower()
    active_zones = [z for z in (zones or []) if z.get("isActive", True)]

    best_exact = None
    best_prefix = None
    best_prefix_len = -1
    best_city = None
    best_state = None

    for z in active_zones:
        mtype = str(z.get("matchType") or "city_state").strip().lower()
        prio = int(z.get("priority", 100))

        if mtype == "pincode_exact" and pin:
            pins = {re.sub(r"\D", "", t) for t in _parse_tokens(z.get("pincodes", ""))}
            if pin in pins:
                if best_exact is None or prio < best_exact[0]:
                    best_exact = (prio, z)

        elif mtype == "pincode_prefix" and pin:
            prefixes = [re.sub(r"\D", "", t) for t in _parse_tokens(z.get("pincodes", ""))]
            for pref in prefixes:
                if pref and pin.startswith(pref):
                    score = (-len(pref), prio)
                    if best_prefix is None or score < best_prefix[0]:
                        best_prefix = (score, z)
                        best_prefix_len = len(pref)

        elif mtype == "city_state" and city_norm:
            z_state = str(z.get("state") or "").strip().lower()
            if z_state and state_norm and z_state != state_norm:
                continue
            cities = {c.lower() for c in _parse_tokens(z.get("city", ""))}
            if city_norm in cities or any(
                (city_norm in c or c in city_norm) and len(c) >= 3 for c in cities
            ):
                if best_city is None or prio < best_city[0]:
                    best_city = (prio, z)

        elif mtype == "state" and state_norm:
            states = {st.lower() for st in _parse_tokens(z.get("state", ""))}
            if state_norm in states:
                if best_state is None or prio < best_state[0]:
                    best_state = (prio, z)

    if best_exact:
        return best_exact[1]
    if best_prefix and best_prefix_len > 0:
        return best_prefix[1]
    if best_city:
        return best_city[1]
    if best_state:
        return best_state[1]
    return None


def _add_delivery_days(start_dt, days: int, skip_sundays: bool):
    if days <= 0:
        return start_dt.date()
    curr = start_dt.date()
    remaining = days
    while remaining > 0:
        curr += timedelta(days=1)
        if skip_sundays and curr.weekday() == 6:
            continue
        remaining -= 1
    return curr


def _format_range_label(start_d, end_d):
    if start_d == end_d:
        return start_d.strftime("%a, %d %b")
    return f"{start_d.strftime('%a, %d %b')} – {end_d.strftime('%a, %d %b')}"


def _collect_product_shipping_flags(product_ids):
    from db.models import ProductShipping
    pids = [int(p) for p in set(product_ids or []) if p]
    if not pids:
        return {
            "any_free_delivery": False,
            "any_express": False,
            "any_heavy": False,
            "max_dispatch_days": 0,
            "all_cod_eligible": True,
            "delivery_note": None,
        }

    ship_rows = {r.product_id: r for r in ProductShipping.objects.filter(product_id__in=pids)}

    any_free = False
    any_express = False
    any_heavy = False
    max_disp = 0
    all_cod = True
    notes = []

    for pid in pids:
        s = ship_rows.get(pid)
        sc = str(getattr(s, "shipping_class", "") or "standard").strip().lower()
        if sc == "free shipping":
            any_free = True
        if sc == "express":
            any_express = True
        if sc == "heavy parcel":
            any_heavy = True
        if s:
            d_days = int(getattr(s, "dispatch_days", 0) or 0)
            if d_days > max_disp:
                max_disp = d_days
            if getattr(s, "cod_eligible", True) is False:
                all_cod = False
            dn = str(getattr(s, "delivery_note", "") or "").strip()
            if dn:
                notes.append(dn)

    return {
        "any_free_delivery": any_free,
        "any_express": any_express,
        "any_heavy": any_heavy,
        "max_dispatch_days": max_disp,
        "all_cod_eligible": all_cod,
        "delivery_note": notes[0] if notes else None,
    }


def evaluate_delivery(
    pincode="",
    city="",
    state="",
    product_ids=None,
    subtotal=0.0,
    total_qty=1,
    now_ist=None,
):
    """
    Single authoritative delivery, serviceability, fee, COD, and ETA evaluator
    used by Product/Cart/Address/Checkout checks, Razorpay create-order, and OrderCreateView.
    """
    cfg = get_delivery_config()
    settings = cfg["settings"]
    zones = cfg["zones"]

    clean_pin = re.sub(r"\D", "", str(pincode or ""))
    clean_city = str(city or "").strip()
    clean_state = str(state or "").strip()

    zone = match_delivery_zone(clean_pin, clean_city, clean_state, zones)
    mode = settings.get("serviceabilityMode", "pan_india")

    loc_label = ", ".join([x for x in [clean_city, clean_state] if x])
    if clean_pin:
        loc_label = f"{loc_label} ({clean_pin})" if loc_label else clean_pin
    if not loc_label:
        loc_label = "this location"

    if zone is not None:
        serviceable = bool(zone.get("isServiceable", True))
    else:
        serviceable = mode != "whitelist"

    if not serviceable:
        base_msg = settings.get("unserviceableMessage") or "Sorry, we do not currently deliver to this location."
        if "{location}" in base_msg:
            warn_msg = base_msg.replace("{location}", loc_label)
        else:
            warn_msg = f"Delivery not available for {loc_label}. {base_msg}"
        return {
            "serviceable": False,
            "serviceabilityMode": mode,
            "zoneId": zone.get("id") if zone else None,
            "zoneName": zone.get("zoneName") if zone else "Unserviceable Area",
            "locationLabel": loc_label,
            "message": warn_msg,
            "minDays": None,
            "maxDays": None,
            "estimatedDelivery": None,
            "estimatedDeliveryStart": None,
            "estimatedDeliveryRange": None,
            "shippingFee": 0.0,
            "isFreeDelivery": False,
            "freeDeliveryMinQty": 0,
            "isExpress": False,
            "codAvailable": False,
            "codFee": 0.0,
            "codUnavailableReason": "Delivery not available at this location.",
            "deliveryNote": None,
        }

    flags = _collect_product_shipping_flags(product_ids or [])
    base_min = int(zone.get("minDays") if zone else settings.get("defaultMinDays", 3))
    base_max = int(zone.get("maxDays") if zone else settings.get("defaultMaxDays", 5))
    if base_max < base_min:
        base_max = base_min

    express_allowed = bool(zone.get("expressAvailable", True)) if zone else True
    is_express = flags["any_express"] and express_allowed
    if is_express:
        base_min = max(1, base_min - 1)
        base_max = max(1, base_max - 1)
    if flags["any_heavy"]:
        base_min += 1
        base_max += 1

    ist_now = now_ist or datetime.now(IST)
    cutoff_hour = int(settings.get("dispatchCutoffHour", 16))
    cutoff_shift = 1 if ist_now.hour >= cutoff_hour else 0
    total_min_days = max(1, base_min + cutoff_shift + flags["max_dispatch_days"])
    total_max_days = max(total_min_days, base_max + cutoff_shift + flags["max_dispatch_days"])

    skip_sun = bool(settings.get("skipSundays", False))
    eta_start = _add_delivery_days(ist_now, total_min_days, skip_sun)
    eta_end = _add_delivery_days(ist_now, total_max_days, skip_sun)
    eta_range = _format_range_label(eta_start, eta_end)

    # Authoritative shipping fee
    sub_val = float(subtotal or 0.0)
    qty_val = int(total_qty or 0)
    respect_prod_free = bool(settings.get("respectProductFreeShipping", False))
    has_zone_fee_override = bool(zone and zone.get("shippingFeeOverride") is not None)

    if zone is not None:
        # Zone manages its own Free Delivery Min Qty & Free Delivery Above rules.
        zone_free_above = zone.get("freeDeliveryAbove")
        zone_min_qty = zone.get("freeDeliveryMinQty")
        qualifies_threshold_free = (
            qty_val == 0
            or (zone_min_qty is not None and int(zone_min_qty) > 0 and qty_val >= int(zone_min_qty))
            or (zone_free_above is not None and float(zone_free_above) > 0 and sub_val >= float(zone_free_above))
        )
        effective_free_min_qty = max(0, int(zone_min_qty)) if zone_min_qty is not None else 0
    else:
        free_min_qty = int(settings.get("freeDeliveryMinQty", 0))
        free_min_order = float(settings.get("freeDeliveryMinOrder", 0.0))
        qualifies_threshold_free = (
            qty_val == 0
            or (free_min_qty > 0 and qty_val >= free_min_qty)
            or (free_min_order > 0 and sub_val >= free_min_order)
        )
        effective_free_min_qty = max(0, free_min_qty)
    # Zone shippingFeeOverride wins over per-product Free Shipping unless an order/zone threshold qualifies.
    qualifies_product_free = respect_prod_free and not has_zone_fee_override and flags["any_free_delivery"]

    if qualifies_threshold_free or qualifies_product_free:
        shipping_fee = 0.0
    elif has_zone_fee_override:
        shipping_fee = round(max(0.0, float(zone["shippingFeeOverride"])), 2)
    else:
        shipping_fee = round(max(0.0, float(settings.get("baseShippingFee", 50.0))), 2)

    # COD availability checks
    cod_available = True
    cod_reason = None
    cod_max = float(settings.get("codMaxAmount", 0.0))
    if not settings.get("codEnabled", True):
        cod_available = False
        cod_reason = "Cash on Delivery is currently disabled by store."
    elif zone and not zone.get("codAvailable", True):
        cod_available = False
        cod_reason = f"Cash on Delivery is not available in {loc_label}."
    elif not flags["all_cod_eligible"]:
        cod_available = False
        cod_reason = "Cash on Delivery is not available for selected item(s)."
    elif cod_max > 0 and sub_val > cod_max:
        cod_available = False
        cod_reason = f"COD is available only on orders up to ₹{cod_max:.0f}."

    cod_fee = round(float(settings.get("codFee", 0.0)), 2) if cod_available else 0.0
    zone_name = zone.get("zoneName") if zone else "Standard Pan-India"

    return {
        "serviceable": True,
        "serviceabilityMode": mode,
        "zoneId": zone.get("id") if zone else None,
        "zoneName": zone_name,
        "locationLabel": loc_label,
        "message": f"Delivery available to {loc_label} · Estimated {eta_range}",
        "minDays": total_min_days,
        "maxDays": total_max_days,
        "estimatedDelivery": eta_end.isoformat(),
        "estimatedDeliveryStart": eta_start.isoformat(),
        "estimatedDeliveryRange": eta_range,
        "cutoffApplied": cutoff_shift == 1,
        "dispatchDays": flags["max_dispatch_days"],
        "shippingFee": shipping_fee,
        "isFreeDelivery": shipping_fee == 0.0,
        "freeDeliveryMinQty": effective_free_min_qty,
        "isExpress": is_express,
        "codAvailable": cod_available,
        "codFee": cod_fee,
        "codUnavailableReason": cod_reason,
        "deliveryNote": flags["delivery_note"],
    }
