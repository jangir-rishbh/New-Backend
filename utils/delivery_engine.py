import re
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from django.db import connection
from config.product_cache import ENV_PREFIX, get_cache, set_cache, invalidate_delivery_cache
from utils.delhivery_client import (
    check_delhivery_expected_tat,
    check_delhivery_pincode,
    get_delhivery_env_info,
)

IST = timezone(timedelta(hours=5, minutes=30))
_SCHEMA_READY = False


def ensure_delivery_schema(force: bool = False):
    """Idempotently ensures shipping_settings exists on SQLite & Postgres."""
    global _SCHEMA_READY
    if _SCHEMA_READY and not force:
        return

    vendor = connection.vendor
    with connection.cursor() as cur:
        if vendor == "sqlite":
            cur.execute("""
                CREATE TABLE IF NOT EXISTS shipping_settings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    serviceability_mode TEXT DEFAULT 'delhivery_b2c',
                    warehouse_city TEXT DEFAULT 'Jodhpur',
                    warehouse_state TEXT DEFAULT 'Rajasthan',
                    warehouse_pincode TEXT DEFAULT '333033',
                    delivery_date_mode TEXT DEFAULT 'delhivery_tat',
                    delhivery_mot TEXT DEFAULT 'S',
                    dispatch_handling_days INTEGER DEFAULT 1,
                    default_min_days INTEGER DEFAULT 7,
                    default_max_days INTEGER DEFAULT 7,
                    dispatch_cutoff_hour INTEGER DEFAULT 16,
                    skip_sundays BOOLEAN DEFAULT 0,
                    base_shipping_fee REAL DEFAULT 0.0,
                    free_delivery_min_order REAL DEFAULT 0.0,
                    free_delivery_min_qty INTEGER DEFAULT 0,
                    cod_enabled BOOLEAN DEFAULT 1,
                    cod_max_amount REAL DEFAULT 0.0,
                    cod_fee REAL DEFAULT 0.0,
                    respect_product_free_shipping BOOLEAN DEFAULT 0,
                    unserviceable_message TEXT DEFAULT 'Sorry, we do not currently deliver to this location.',
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)
            cur.execute("PRAGMA table_info(shipping_settings);")
            cols = {row[1] for row in cur.fetchall()}
            if "delivery_date_mode" not in cols:
                cur.execute("ALTER TABLE shipping_settings ADD COLUMN delivery_date_mode TEXT DEFAULT 'delhivery_tat';")
            if "delhivery_mot" not in cols:
                cur.execute("ALTER TABLE shipping_settings ADD COLUMN delhivery_mot TEXT DEFAULT 'S';")
            if "dispatch_handling_days" not in cols:
                cur.execute("ALTER TABLE shipping_settings ADD COLUMN dispatch_handling_days INTEGER DEFAULT 1;")
        else:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS shipping_settings (
                    id BIGSERIAL PRIMARY KEY,
                    serviceability_mode TEXT DEFAULT 'delhivery_b2c',
                    warehouse_city TEXT DEFAULT 'Jodhpur',
                    warehouse_state TEXT DEFAULT 'Rajasthan',
                    warehouse_pincode TEXT DEFAULT '333033',
                    delivery_date_mode TEXT DEFAULT 'delhivery_tat',
                    delhivery_mot TEXT DEFAULT 'S',
                    dispatch_handling_days INTEGER DEFAULT 1,
                    default_min_days INTEGER DEFAULT 7,
                    default_max_days INTEGER DEFAULT 7,
                    dispatch_cutoff_hour INTEGER DEFAULT 16,
                    skip_sundays BOOLEAN DEFAULT FALSE,
                    base_shipping_fee NUMERIC(10, 2) DEFAULT 0.00,
                    free_delivery_min_order NUMERIC(10, 2) DEFAULT 0.00,
                    free_delivery_min_qty INTEGER DEFAULT 0,
                    cod_enabled BOOLEAN DEFAULT TRUE,
                    cod_max_amount NUMERIC(10, 2) DEFAULT 0.00,
                    cod_fee NUMERIC(10, 2) DEFAULT 0.00,
                    respect_product_free_shipping BOOLEAN DEFAULT FALSE,
                    unserviceable_message TEXT DEFAULT 'Sorry, we do not currently deliver to this location.',
                    updated_at TIMESTAMPTZ DEFAULT NOW()
                );
            """)
            cur.execute("ALTER TABLE shipping_settings ADD COLUMN IF NOT EXISTS delivery_date_mode TEXT DEFAULT 'delhivery_tat';")
            cur.execute("ALTER TABLE shipping_settings ADD COLUMN IF NOT EXISTS delhivery_mot TEXT DEFAULT 'S';")
            cur.execute("ALTER TABLE shipping_settings ADD COLUMN IF NOT EXISTS dispatch_handling_days INTEGER DEFAULT 1;")

        cur.execute("SELECT COUNT(*) FROM shipping_settings;")
        count = cur.fetchone()[0]
        if not count:
            cur.execute(
                """
                INSERT INTO shipping_settings (
                    id, serviceability_mode, warehouse_city, warehouse_state, warehouse_pincode,
                    delivery_date_mode, delhivery_mot, dispatch_handling_days,
                    default_min_days, default_max_days, dispatch_cutoff_hour, skip_sundays,
                    base_shipping_fee, free_delivery_min_order, free_delivery_min_qty,
                    cod_enabled, cod_max_amount, cod_fee, unserviceable_message
                ) VALUES (
                    1, 'delhivery_b2c', 'Jodhpur', 'Rajasthan', '333033',
                    'delhivery_tat', 'S', 1,
                    7, 7, 16, %s,
                    0.0, 0.0, 0,
                    %s, 0.0, 0.0, 'Sorry, we do not currently deliver to this location.'
                );
                """,
                [0 if vendor == "sqlite" else False, 1 if vendor == "sqlite" else True],
            )

    _SCHEMA_READY = True


def serialize_shipping_setting(s):
    days = max(1, int(s.default_max_days if s.default_max_days is not None else (s.default_min_days if s.default_min_days is not None else 7)))
    mode = str(getattr(s, "delivery_date_mode", None) or "delhivery_tat").strip().lower()
    if mode not in ("delhivery_tat", "manual_days"):
        mode = "delhivery_tat"
    mot = str(getattr(s, "delhivery_mot", None) or "S").strip().upper()
    if mot not in ("S", "E", "N"):
        mot = "S"
    handling = max(0, min(15, int(getattr(s, "dispatch_handling_days", 1) if getattr(s, "dispatch_handling_days", None) is not None else 1)))
    wh_pin = re.sub(r"\D", "", str(s.warehouse_pincode or "333033"))[:6] or "333033"

    return {
        "id": s.id,
        "warehouseCity": s.warehouse_city or "Jodhpur",
        "warehouseState": s.warehouse_state or "Rajasthan",
        "warehousePincode": wh_pin,
        "deliveryDateMode": mode,
        "delhiveryMot": mot,
        "dispatchHandlingDays": handling,
        "deliveryDays": days,
        "skipSundays": bool(s.skip_sundays),
        "baseShippingFee": 0.0,
        "codFee": round(max(0.0, float(s.cod_fee or 0.0)), 2),
        "unserviceableMessage": s.unserviceable_message or "Sorry, we do not currently deliver to this location.",
    }


def get_delivery_config():
    ensure_delivery_schema()
    cache_key = f"{ENV_PREFIX}:delivery:config"
    cached = get_cache(cache_key)
    env_info = get_delhivery_env_info()
    if isinstance(cached, dict) and "settings" in cached and "delhivery" in cached:
        cached["delhivery"] = env_info
        return cached

    from db.models import ShippingSetting

    setting_row = ShippingSetting.objects.order_by("id").first()
    if not setting_row:
        setting_row = ShippingSetting.objects.create(id=1)

    payload = {
        "settings": serialize_shipping_setting(setting_row),
        "delhivery": env_info,
    }
    set_cache(cache_key, payload, ttl=300)
    return payload


def _add_delivery_days(start_dt, days: int, skip_sundays: bool):
    base_date = start_dt.date() if isinstance(start_dt, datetime) else start_dt
    if days <= 0:
        return base_date
    curr = base_date
    remaining = days
    while remaining > 0:
        curr += timedelta(days=1)
        if skip_sundays and curr.weekday() == 6:
            continue
        remaining -= 1
    return curr


def _format_single_date_label(target_d):
    return target_d.strftime("%a, %d %b %Y")


def _format_dispatch_label(handling_days: int, pickup_d):
    date_txt = pickup_d.strftime("%a, %d %b")
    if handling_days <= 0:
        return f"Same-day dispatch ({date_txt})"
    if handling_days == 1:
        return f"Dispatched in 24 hours ({date_txt})"
    return f"Dispatched in {handling_days} days ({date_txt})"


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
    Single authoritative delivery & COD evaluator powered by Delhivery B2C Pincode API,
    Delhivery Expected TAT API, and Global Settings (free shipping always, COD fee from global settings).
    """
    cfg = get_delivery_config()
    settings = cfg["settings"]

    clean_pin = re.sub(r"\D", "", str(pincode or ""))
    clean_city = str(city or "").strip()
    clean_state = str(state or "").strip()

    if not re.match(r"^[1-9][0-9]{5}$", clean_pin):
        return {
            "serviceable": False,
            "courier": "Delhivery",
            "statusCode": "INVALID_PINCODE",
            "pincode": clean_pin,
            "city": clean_city,
            "stateCode": "",
            "locationLabel": clean_pin or "this location",
            "message": "Please enter a valid 6-digit Indian pincode.",
            "dateSource": settings.get("deliveryDateMode", "delhivery_tat"),
            "deliveryDays": None,
            "tatDays": None,
            "mot": settings.get("delhiveryMot", "S"),
            "minDays": None,
            "maxDays": None,
            "estimatedDelivery": None,
            "estimatedDeliveryStart": None,
            "estimatedDeliveryRange": None,
            "shippingFee": 0.0,
            "isFreeDelivery": True,
            "isExpress": False,
            "codAvailable": False,
            "codFee": 0.0,
            "codUnavailableReason": "Please enter a valid 6-digit pincode.",
            "prepaidAvailable": False,
        }

    ist_now = now_ist or datetime.now(IST)
    date_mode = settings.get("deliveryDateMode", "delhivery_tat")
    origin_pin = settings.get("warehousePincode") or "333033"
    mot = settings.get("delhiveryMot") or "S"
    handling_days = max(0, int(settings.get("dispatchHandlingDays", 1)))
    skip_sun = bool(settings.get("skipSundays", False))
    fallback_days = max(1, int(settings.get("deliveryDays") or 7))

    pickup_date = _add_delivery_days(ist_now, handling_days, skip_sun)
    if handling_days == 0:
        pickup_dt_str = ist_now.strftime("%Y-%m-%d %H:%M")
    else:
        pickup_dt_str = f"{pickup_date.isoformat()} 11:00"

    if date_mode == "delhivery_tat":
        with ThreadPoolExecutor(max_workers=2) as pool:
            f_pin = pool.submit(check_delhivery_pincode, clean_pin)
            f_tat = pool.submit(check_delhivery_expected_tat, origin_pin, clean_pin, mot, pickup_dt_str)
            dlv = f_pin.result()
            tat_res = f_tat.result()
    else:
        dlv = check_delhivery_pincode(clean_pin)
        tat_res = {"ok": False, "tat": None, "expectedDeliveryDate": None}

    dlv_city = dlv.get("city") or clean_city
    dlv_state_code = dlv.get("stateCode") or ""
    loc_parts = [x for x in [dlv_city, dlv_state_code or clean_state] if x]
    loc_label = ", ".join(loc_parts)
    loc_label = f"{loc_label} ({clean_pin})" if loc_label else clean_pin

    if not dlv.get("serviceable"):
        status_code = dlv.get("statusCode") or "NSZ"
        if not dlv.get("ok"):
            warn_msg = dlv.get("message") or "Unable to verify pincode delivery availability right now."
        elif status_code == "EMBARGO":
            warn_msg = (
                f"Delivery is temporarily unavailable (Embargo) for {loc_label}. "
                f"{settings.get('unserviceableMessage') or ''}"
            ).strip()
        else:
            base_msg = settings.get("unserviceableMessage") or "Sorry, we do not currently deliver to this location."
            if "{location}" in base_msg:
                warn_msg = base_msg.replace("{location}", loc_label)
            else:
                warn_msg = f"Delivery not available for {loc_label}. {base_msg}"

        return {
            "serviceable": False,
            "courier": "Delhivery",
            "statusCode": status_code,
            "remarks": dlv.get("remarks") or "",
            "pincode": clean_pin,
            "city": dlv_city,
            "stateCode": dlv_state_code,
            "locationLabel": loc_label,
            "message": warn_msg,
            "dateSource": date_mode,
            "deliveryDays": None,
            "tatDays": None,
            "mot": mot,
            "minDays": None,
            "maxDays": None,
            "estimatedDelivery": None,
            "estimatedDeliveryStart": None,
            "estimatedDeliveryRange": None,
            "shippingFee": 0.0,
            "isFreeDelivery": True,
            "isExpress": False,
            "codAvailable": False,
            "codFee": 0.0,
            "codUnavailableReason": "Delivery not available at this pincode.",
            "prepaidAvailable": False,
        }

    # Resolve single target delivery date (Delhivery Expected TAT or Manual fallback)
    target_date = None
    tat_days = None
    date_source = "manual_days"

    if date_mode == "delhivery_tat" and isinstance(tat_res, dict) and tat_res.get("ok"):
        tat_days = tat_res.get("tat")
        exp_str = tat_res.get("expectedDeliveryDate")
        if exp_str:
            try:
                target_date = date.fromisoformat(exp_str.split("T")[0])
                date_source = "delhivery_tat"
            except ValueError:
                target_date = None
        if target_date is None and isinstance(tat_days, int) and tat_days >= 0:
            target_date = _add_delivery_days(pickup_date, tat_days, True)
            date_source = "delhivery_tat"

    if target_date is None:
        target_date = _add_delivery_days(ist_now, fallback_days, skip_sun)
        date_source = "manual_days" if date_mode == "manual_days" else "manual_fallback"

    total_days = max(1, (target_date - ist_now.date()).days)
    date_label = _format_single_date_label(target_date)
    dispatch_label = _format_dispatch_label(handling_days, pickup_date)

    # Storefront is always 100% Free Delivery
    shipping_fee = 0.0

    # COD availability comes strictly from Delhivery B2C response; COD fee comes from Global Settings
    cod_available = bool(dlv.get("codAvailable"))
    cod_reason = None if cod_available else f"No Cash on Delivery at {loc_label}. Prepaid payment only."
    cod_fee = round(max(0.0, float(settings.get("codFee", 0.0))), 2) if cod_available else 0.0

    return {
        "serviceable": True,
        "courier": "Delhivery",
        "statusCode": dlv.get("statusCode") or "SERVICEABLE",
        "remarks": dlv.get("remarks") or "",
        "pincode": clean_pin,
        "city": dlv_city,
        "stateCode": dlv_state_code,
        "locationLabel": loc_label,
        "message": f"Eligible for delivery to {loc_label} · Delivery by {date_label}",
        "dateSource": date_source,
        "warehousePincode": origin_pin,
        "dispatchHandlingDays": handling_days,
        "expectedDispatchDate": pickup_date.isoformat(),
        "expectedDispatchLabel": dispatch_label,
        "mot": mot,
        "tatDays": tat_days,
        "deliveryDays": total_days,
        "minDays": total_days,
        "maxDays": total_days,
        "estimatedDelivery": target_date.isoformat(),
        "estimatedDeliveryStart": target_date.isoformat(),
        "estimatedDeliveryRange": date_label,
        "skipSundays": skip_sun,
        "shippingFee": shipping_fee,
        "isFreeDelivery": True,
        "isExpress": mot == "E",
        "codAvailable": cod_available,
        "codFee": cod_fee,
        "codUnavailableReason": cod_reason,
        "prepaidAvailable": bool(dlv.get("prepaidAvailable", True)),
        "isOda": bool(dlv.get("isOda", False)),
    }
