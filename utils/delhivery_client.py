import os
import re
from pathlib import Path
import requests
from dotenv import dotenv_values
from config.product_cache import ENV_PREFIX, get_cache, set_cache


DELHIVERY_DEFAULT_BASE_URL = "https://track.delhivery.com"
DELHIVERY_PINCODE_CACHE_TTL = 1800   # 30 minutes
DELHIVERY_TAT_CACHE_TTL = 14400      # 4 hours (safe for 750 req/5min limit)
_ENV_FILE = Path(__file__).resolve().parent.parent / ".env"


def _read_env_setting(key: str, default: str = "") -> str:
    if _ENV_FILE.exists():
        file_vals = dotenv_values(_ENV_FILE)
        val = str(file_vals.get(key) or "").strip()
        if val:
            return val
    val = (os.getenv(key) or "").strip()
    if val:
        return val
    return default


def get_delhivery_env_info() -> dict:
    raw_base = _read_env_setting("DELHIVERY_PINCODE_BASE_URL", DELHIVERY_DEFAULT_BASE_URL)
    base = re.sub(r"/c/api/pin-codes/json/?.*$", "", raw_base.rstrip("/")) or DELHIVERY_DEFAULT_BASE_URL
    base = re.sub(r"/api/dc/expected_tat/?.*$", "", base.rstrip("/")) or DELHIVERY_DEFAULT_BASE_URL
    token = _read_env_setting("DELHIVERY_API_TOKEN")
    is_prod = "track.delhivery.com" in base.lower()
    return {
        "baseUrl": base,
        "environment": "production" if is_prod else "staging",
        "tokenConfigured": bool(token),
    }


def check_delhivery_pincode(pincode: str) -> dict:
    """
    Calls Delhivery B2C Pincode Serviceability API:
      GET {baseUrl}/c/api/pin-codes/json/?filter_codes={pincode}
      Header: Authorization: Token <DELHIVERY_API_TOKEN>
    Caches successful responses in Redis for 30 minutes.
    """
    clean_pin = re.sub(r"\D", "", str(pincode or ""))
    if not re.match(r"^[1-9][0-9]{5}$", clean_pin):
        return {
            "ok": False,
            "configured": True,
            "serviceable": False,
            "codAvailable": False,
            "prepaidAvailable": False,
            "statusCode": "INVALID_PINCODE",
            "remarks": "",
            "city": "",
            "stateCode": "",
            "pincode": clean_pin,
            "message": "Please enter a valid 6-digit Indian pincode.",
        }

    env_info = get_delhivery_env_info()
    cache_key = f"{ENV_PREFIX}:delhivery:b2c:pin:{env_info['environment']}:{clean_pin}"
    cached = get_cache(cache_key)
    if isinstance(cached, dict) and cached.get("ok") is True:
        return cached

    token = _read_env_setting("DELHIVERY_API_TOKEN")
    if not token:
        return {
            "ok": False,
            "configured": False,
            "serviceable": False,
            "codAvailable": False,
            "prepaidAvailable": False,
            "statusCode": "TOKEN_NOT_CONFIGURED",
            "remarks": "",
            "city": "",
            "stateCode": "",
            "pincode": clean_pin,
            "message": "Delivery serviceability check is unavailable (Delhivery API token not configured).",
        }

    url = f"{env_info['baseUrl']}/c/api/pin-codes/json/"
    headers = {
        "Authorization": f"Token {token}",
        "Accept": "application/json",
    }

    try:
        resp = requests.get(
            url,
            params={"filter_codes": clean_pin},
            headers=headers,
            timeout=6,
        )
    except requests.RequestException:
        return {
            "ok": False,
            "configured": True,
            "serviceable": False,
            "codAvailable": False,
            "prepaidAvailable": False,
            "statusCode": "DELHIVERY_UNREACHABLE",
            "remarks": "",
            "city": "",
            "stateCode": "",
            "pincode": clean_pin,
            "message": "Unable to verify pincode with Delhivery right now. Please try again.",
        }

    if resp.status_code in (401, 403):
        return {
            "ok": False,
            "configured": True,
            "serviceable": False,
            "codAvailable": False,
            "prepaidAvailable": False,
            "statusCode": "DELHIVERY_AUTH_ERROR",
            "remarks": "",
            "city": "",
            "stateCode": "",
            "pincode": clean_pin,
            "message": "Delivery verification failed due to courier authorization error.",
        }

    if resp.status_code >= 400:
        return {
            "ok": False,
            "configured": True,
            "serviceable": False,
            "codAvailable": False,
            "prepaidAvailable": False,
            "statusCode": f"DELHIVERY_HTTP_{resp.status_code}",
            "remarks": "",
            "city": "",
            "stateCode": "",
            "pincode": clean_pin,
            "message": "Unable to verify delivery availability right now. Please try again.",
        }

    try:
        payload = resp.json() if resp.content else {}
    except ValueError:
        payload = {}

    raw_codes = payload.get("delivery_codes") if isinstance(payload, dict) else []
    if not isinstance(raw_codes, list) or len(raw_codes) == 0:
        result = {
            "ok": True,
            "configured": True,
            "serviceable": False,
            "codAvailable": False,
            "prepaidAvailable": False,
            "statusCode": "NSZ",
            "remarks": "",
            "city": "",
            "stateCode": "",
            "pincode": clean_pin,
            "isOda": False,
        }
        set_cache(cache_key, result, ttl=DELHIVERY_PINCODE_CACHE_TTL)
        return result

    first = raw_codes[0] if isinstance(raw_codes[0], dict) else {}
    postal = first.get("postal_code") if isinstance(first.get("postal_code"), dict) else first

    remarks = str(postal.get("remarks") or "").strip()
    is_embargo = "embargo" in remarks.lower()
    serviceable = remarks == ""

    cod_flag = str(postal.get("cod") or "").strip().upper()
    prepaid_flag = str(postal.get("pre_paid") or "").strip().upper()
    oda_flag = str(postal.get("is_oda") or "").strip().upper()

    city = str(postal.get("city") or "").strip()
    state_code = str(postal.get("state_code") or "").strip()

    result = {
        "ok": True,
        "configured": True,
        "serviceable": serviceable,
        "codAvailable": bool(serviceable and cod_flag == "Y"),
        "prepaidAvailable": bool(serviceable and prepaid_flag != "N"),
        "statusCode": "EMBARGO" if is_embargo else ("SERVICEABLE" if serviceable else "NSZ"),
        "remarks": remarks,
        "city": city,
        "stateCode": state_code,
        "pincode": str(postal.get("pin") or clean_pin).strip(),
        "isOda": oda_flag == "Y",
    }
    set_cache(cache_key, result, ttl=DELHIVERY_PINCODE_CACHE_TTL)
    return result


def check_delhivery_expected_tat(
    origin_pin: str,
    destination_pin: str,
    mot: str = "S",
    expected_pickup_date: str | None = None,
) -> dict:
    """
    Calls Delhivery Expected TAT API:
      GET {baseUrl}/api/dc/expected_tat?origin_pin=...&destination_pin=...&mot=S&pdt=B2C&expected_pickup_date=YYYY-MM-DD HH:mm
    Caches successful responses in Redis for 4 hours.
    """
    clean_orig = re.sub(r"\D", "", str(origin_pin or ""))
    clean_dest = re.sub(r"\D", "", str(destination_pin or ""))
    mot_clean = str(mot or "S").strip().upper()
    if mot_clean not in ("S", "E", "N"):
        mot_clean = "S"

    if not re.match(r"^[1-9][0-9]{5}$", clean_orig) or not re.match(r"^[1-9][0-9]{5}$", clean_dest):
        return {"ok": False, "tat": None, "expectedDeliveryDate": None}

    token = _read_env_setting("DELHIVERY_API_TOKEN")
    if not token:
        return {"ok": False, "tat": None, "expectedDeliveryDate": None}

    env_info = get_delhivery_env_info()
    pickup_day_key = (expected_pickup_date or "today").split(" ")[0]
    cache_key = (
        f"{ENV_PREFIX}:delhivery:tat:{env_info['environment']}:"
        f"{clean_orig}:{clean_dest}:{mot_clean}:{pickup_day_key}"
    )
    cached = get_cache(cache_key)
    if isinstance(cached, dict) and cached.get("ok") is True:
        return cached

    params = {
        "origin_pin": clean_orig,
        "destination_pin": clean_dest,
        "mot": mot_clean,
        "pdt": "B2C",
    }
    if expected_pickup_date:
        params["expected_pickup_date"] = expected_pickup_date

    url = f"{env_info['baseUrl']}/api/dc/expected_tat"
    headers = {
        "Authorization": f"Token {token}",
        "Accept": "application/json",
        "Content-Type": "application/json",
    }

    try:
        resp = requests.get(url, params=params, headers=headers, timeout=6)
    except requests.RequestException:
        return {"ok": False, "tat": None, "expectedDeliveryDate": None}

    if resp.status_code >= 400:
        return {"ok": False, "tat": None, "expectedDeliveryDate": None}

    try:
        payload = resp.json() if resp.content else {}
    except ValueError:
        return {"ok": False, "tat": None, "expectedDeliveryDate": None}

    if not isinstance(payload, dict) or not payload.get("success"):
        return {"ok": False, "tat": None, "expectedDeliveryDate": None}

    data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
    raw_tat = data.get("tat")
    try:
        tat_val = int(raw_tat) if raw_tat is not None else None
    except (TypeError, ValueError):
        tat_val = None

    exp_date = str(data.get("expected_delivery_date") or "").strip() or None
    if tat_val is None and not exp_date:
        return {"ok": False, "tat": None, "expectedDeliveryDate": None}

    result = {
        "ok": True,
        "tat": tat_val,
        "expectedDeliveryDate": exp_date,
        "mot": mot_clean,
    }
    set_cache(cache_key, result, ttl=DELHIVERY_TAT_CACHE_TTL)
    return result


def fetch_delhivery_waybill() -> dict:
    """
    Calls Delhivery Fetch Single WayBill API:
      GET {baseUrl}/waybill/api/fetch/json/?token={DELHIVERY_API_TOKEN}
      Header: Accept: application/json
    Never cached — each call allocates 1 fresh waybill from Delhivery.
    """
    token = _read_env_setting("DELHIVERY_API_TOKEN")
    if not token:
        return {
            "ok": False,
            "waybill": None,
            "message": "Delhivery API token is not configured in server .env.",
        }

    env_info = get_delhivery_env_info()
    url = f"{env_info['baseUrl']}/waybill/api/fetch/json/"
    headers = {
        "Accept": "application/json",
        "Authorization": f"Token {token}",
    }

    try:
        resp = requests.get(
            url,
            params={"token": token},
            headers=headers,
            timeout=8,
        )
    except requests.RequestException:
        return {
            "ok": False,
            "waybill": None,
            "message": "Unable to reach Delhivery WayBill API right now.",
        }

    if resp.status_code in (401, 403):
        return {
            "ok": False,
            "waybill": None,
            "message": "Delhivery authorization failed. Check DELHIVERY_API_TOKEN.",
        }

    if resp.status_code >= 400:
        return {
            "ok": False,
            "waybill": None,
            "message": f"Delhivery WayBill API returned HTTP {resp.status_code}.",
        }

    waybill = ""
    try:
        parsed = resp.json() if resp.content else ""
        if isinstance(parsed, str):
            waybill = parsed.strip()
        elif isinstance(parsed, (int, float)):
            waybill = str(int(parsed))
        elif isinstance(parsed, list) and parsed:
            waybill = str(parsed[0]).strip()
        elif isinstance(parsed, dict):
            waybill = str(
                parsed.get("waybill")
                or parsed.get("awb")
                or (parsed.get("data") if isinstance(parsed.get("data"), str) else "")
                or ""
            ).strip()
    except ValueError:
        waybill = (resp.text or "").strip().strip('"').strip("'")

    if not waybill:
        return {
            "ok": False,
            "waybill": None,
            "message": "Delhivery did not return a valid waybill number.",
        }

    return {
        "ok": True,
        "waybill": waybill,
        "trackingUrl": f"https://www.delhivery.com/track-v2/package/{waybill}",
        "environment": env_info["environment"],
    }
