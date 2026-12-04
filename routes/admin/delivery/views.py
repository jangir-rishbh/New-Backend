from datetime import datetime, timezone
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from middlewares.require_admin import IsAdminUserStrict
from db.models import ShippingSetting, DeliveryZone, ProductShipping, ProductPolicy
from config.product_cache import (
    invalidate_delivery_cache,
    invalidate_product_cache,
    invalidate_catalog_cache,
)
from utils.delivery_engine import (
    ensure_delivery_schema,
    serialize_shipping_setting,
    serialize_delivery_zone,
    get_delivery_config,
    evaluate_delivery,
)


class AdminDeliverySettingsView(APIView):
    permission_classes = [IsAdminUserStrict]

    def get(self, request):
        cfg = get_delivery_config()
        return Response({"success": True, "data": cfg}, status=status.HTTP_200_OK)

    def put(self, request):
        ensure_delivery_schema()
        body = request.data or {}
        s = ShippingSetting.objects.order_by("id").first()
        if not s:
            s = ShippingSetting.objects.create(id=1)

        if "serviceabilityMode" in body:
            mode = str(body["serviceabilityMode"]).strip().lower()
            if mode not in ("whitelist", "pan_india"):
                return Response(
                    {"success": False, "message": "serviceabilityMode must be 'whitelist' or 'pan_india'."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            s.serviceability_mode = mode
        if "warehouseCity" in body:
            s.warehouse_city = str(body["warehouseCity"] or "").strip() or "Jodhpur"
        if "warehouseState" in body:
            s.warehouse_state = str(body["warehouseState"] or "").strip() or "Rajasthan"
        if "warehousePincode" in body:
            s.warehouse_pincode = str(body["warehousePincode"] or "").strip()
        if "defaultMinDays" in body:
            s.default_min_days = max(1, int(body["defaultMinDays"] or 1))
        if "defaultMaxDays" in body:
            s.default_max_days = max(int(s.default_min_days or 1), int(body["defaultMaxDays"] or 1))
        if "dispatchCutoffHour" in body:
            s.dispatch_cutoff_hour = max(0, min(23, int(body["dispatchCutoffHour"] or 16)))
        if "skipSundays" in body:
            s.skip_sundays = bool(body["skipSundays"])
        if "baseShippingFee" in body:
            s.base_shipping_fee = max(0.0, float(body["baseShippingFee"] or 0.0))
        if "freeDeliveryMinOrder" in body:
            s.free_delivery_min_order = max(0.0, float(body["freeDeliveryMinOrder"] or 0.0))
        if "freeDeliveryMinQty" in body:
            s.free_delivery_min_qty = max(0, int(body["freeDeliveryMinQty"] or 0))
        if "codEnabled" in body:
            s.cod_enabled = bool(body["codEnabled"])
        if "codMaxAmount" in body:
            s.cod_max_amount = max(0.0, float(body["codMaxAmount"] or 0.0))
        if "codFee" in body:
            s.cod_fee = max(0.0, float(body["codFee"] or 0.0))
        if "respectProductFreeShipping" in body:
            s.respect_product_free_shipping = bool(body["respectProductFreeShipping"])
        if "unserviceableMessage" in body:
            msg = str(body["unserviceableMessage"] or "").strip()
            if msg:
                s.unserviceable_message = msg

        s.updated_at = datetime.now(timezone.utc)
        s.save()
        invalidate_delivery_cache()
        return Response(
            {
                "success": True,
                "message": "Delivery settings updated.",
                "data": get_delivery_config(),
            },
            status=status.HTTP_200_OK,
        )


class AdminDeliveryZoneListCreateView(APIView):
    permission_classes = [IsAdminUserStrict]

    def get(self, request):
        ensure_delivery_schema()
        zones = [serialize_delivery_zone(z) for z in DeliveryZone.objects.order_by("priority", "id")]
        return Response({"success": True, "data": zones}, status=status.HTTP_200_OK)

    def post(self, request):
        ensure_delivery_schema()
        body = request.data or {}
        zone_name = str(body.get("zoneName") or "").strip()
        match_type = str(body.get("matchType") or "city_state").strip().lower()
        if not zone_name:
            return Response({"success": False, "message": "zoneName is required."}, status=status.HTTP_400_BAD_REQUEST)
        if match_type not in ("pincode_exact", "pincode_prefix", "city_state", "state"):
            return Response({"success": False, "message": "Invalid matchType."}, status=status.HTTP_400_BAD_REQUEST)

        state = str(body.get("state") or "").strip()
        city = str(body.get("city") or "").strip()
        pincodes = str(body.get("pincodes") or "").strip()
        if match_type in ("pincode_exact", "pincode_prefix") and not pincodes:
            return Response({"success": False, "message": "Provide pincode(s) or prefix(es)."}, status=status.HTTP_400_BAD_REQUEST)
        if match_type == "city_state" and not city:
            return Response({"success": False, "message": "Provide at least one city name."}, status=status.HTTP_400_BAD_REQUEST)
        if match_type == "state" and not state:
            return Response({"success": False, "message": "Provide a state name."}, status=status.HTTP_400_BAD_REQUEST)

        min_days = max(1, int(body.get("minDays") or 2))
        max_days = max(min_days, int(body.get("maxDays") or min_days))

        fee_ov = body.get("shippingFeeOverride")
        free_ov = body.get("freeDeliveryAbove")
        free_qty = body.get("freeDeliveryMinQty")

        z = DeliveryZone.objects.create(
            zone_name=zone_name,
            match_type=match_type,
            state=state or None,
            city=city or None,
            pincodes=pincodes or None,
            is_serviceable=bool(body.get("isServiceable", True)),
            min_days=min_days,
            max_days=max_days,
            shipping_fee_override=float(fee_ov) if (fee_ov is not None and str(fee_ov).strip() != "") else None,
            free_delivery_above=float(free_ov) if (free_ov is not None and str(free_ov).strip() != "") else None,
            free_delivery_min_qty=max(0, int(free_qty)) if (free_qty is not None and str(free_qty).strip() != "") else None,
            cod_available=bool(body.get("codAvailable", True)),
            express_available=bool(body.get("expressAvailable", True)),
            priority=int(body.get("priority") or 100),
            is_active=bool(body.get("isActive", True)),
        )
        invalidate_delivery_cache()
        return Response(
            {
                "success": True,
                "message": "Delivery zone created.",
                "data": serialize_delivery_zone(z),
            },
            status=status.HTTP_201_CREATED,
        )


class AdminDeliveryZoneDetailView(APIView):
    permission_classes = [IsAdminUserStrict]

    def patch(self, request, zone_id):
        ensure_delivery_schema()
        z = DeliveryZone.objects.filter(id=zone_id).first()
        if not z:
            return Response({"success": False, "message": "Delivery zone not found."}, status=status.HTTP_404_NOT_FOUND)

        body = request.data or {}
        if "zoneName" in body:
            zn = str(body["zoneName"] or "").strip()
            if not zn:
                return Response({"success": False, "message": "zoneName cannot be empty."}, status=status.HTTP_400_BAD_REQUEST)
            z.zone_name = zn
        if "matchType" in body:
            mt = str(body["matchType"] or "").strip().lower()
            if mt not in ("pincode_exact", "pincode_prefix", "city_state", "state"):
                return Response({"success": False, "message": "Invalid matchType."}, status=status.HTTP_400_BAD_REQUEST)
            z.match_type = mt
        if "state" in body:
            z.state = str(body["state"] or "").strip() or None
        if "city" in body:
            z.city = str(body["city"] or "").strip() or None
        if "pincodes" in body:
            z.pincodes = str(body["pincodes"] or "").strip() or None
        if "isServiceable" in body:
            z.is_serviceable = bool(body["isServiceable"])
        if "minDays" in body:
            z.min_days = max(1, int(body["minDays"] or 1))
        if "maxDays" in body:
            z.max_days = max(int(z.min_days or 1), int(body["maxDays"] or 1))
        if "shippingFeeOverride" in body:
            val = body["shippingFeeOverride"]
            z.shipping_fee_override = float(val) if (val is not None and str(val).strip() != "") else None
        if "freeDeliveryAbove" in body:
            val = body["freeDeliveryAbove"]
            z.free_delivery_above = float(val) if (val is not None and str(val).strip() != "") else None
        if "freeDeliveryMinQty" in body:
            val = body["freeDeliveryMinQty"]
            z.free_delivery_min_qty = max(0, int(val)) if (val is not None and str(val).strip() != "") else None
        if "codAvailable" in body:
            z.cod_available = bool(body["codAvailable"])
        if "expressAvailable" in body:
            z.express_available = bool(body["expressAvailable"])
        if "priority" in body:
            z.priority = int(body["priority"] or 100)
        if "isActive" in body:
            z.is_active = bool(body["isActive"])

        z.updated_at = datetime.now(timezone.utc)
        z.save()
        invalidate_delivery_cache()
        return Response(
            {
                "success": True,
                "message": "Delivery zone updated.",
                "data": serialize_delivery_zone(z),
            },
            status=status.HTTP_200_OK,
        )

    def delete(self, request, zone_id):
        ensure_delivery_schema()
        z = DeliveryZone.objects.filter(id=zone_id).first()
        if not z:
            return Response({"success": False, "message": "Delivery zone not found."}, status=status.HTTP_404_NOT_FOUND)
        z.delete()
        invalidate_delivery_cache()
        return Response({"success": True, "message": "Delivery zone deleted."}, status=status.HTTP_200_OK)


class AdminDeliveryTestView(APIView):
    permission_classes = [IsAdminUserStrict]

    def post(self, request):
        body = request.data or {}
        res = evaluate_delivery(
            pincode=body.get("pincode") or "",
            city=body.get("city") or "",
            state=body.get("state") or "",
            product_ids=body.get("productIds") or [],
            subtotal=float(body.get("subtotal") or 999.0),
            total_qty=int(body.get("totalQty") or 1),
        )
        return Response({"success": True, "data": res}, status=status.HTTP_200_OK)


class AdminDeliverySyncProductsView(APIView):
    """Resets product-level Free Shipping overrides to Standard and cleans stale Free Delivery badges."""
    permission_classes = [IsAdminUserStrict]

    def post(self, request):
        ensure_delivery_schema()
        body = request.data or {}
        clean_badges = bool(body.get("cleanServiceBadges", True))

        ship_qs = ProductShipping.objects.filter(shipping_class__iexact="Free Shipping")
        touched_pids = set(ship_qs.values_list("product_id", flat=True))
        updated_shipping = ship_qs.update(shipping_class="Standard")

        cleaned_badges = 0
        if clean_badges:
            for pol in ProductPolicy.objects.all():
                badges = getattr(pol, "service_badges", None)
                if isinstance(badges, list) and badges:
                    filtered = [b for b in badges if "free delivery" not in str(b).lower()]
                    if len(filtered) != len(badges):
                        pol.service_badges = filtered
                        pol.save(update_fields=["service_badges"])
                        cleaned_badges += 1
                        touched_pids.add(pol.product_id)

        for pid in touched_pids:
            try:
                invalidate_product_cache(pid)
            except Exception:
                pass
        try:
            invalidate_catalog_cache()
        except Exception:
            pass
        invalidate_delivery_cache()

        return Response(
            {
                "success": True,
                "message": f"Updated {updated_shipping} product(s) to Standard shipping.",
                "data": {
                    "updatedShippingCount": updated_shipping,
                    "cleanedBadgesCount": cleaned_badges,
                },
            },
            status=status.HTTP_200_OK,
        )
