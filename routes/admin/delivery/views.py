from datetime import datetime, timezone
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from middlewares.require_admin import IsAdminUserStrict
from db.models import ShippingSetting
from config.product_cache import invalidate_delivery_cache
from utils.delivery_engine import ensure_delivery_schema, get_delivery_config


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

        if "warehousePincode" in body:
            pin = "".join(ch for ch in str(body["warehousePincode"] or "") if ch.isdigit())[:6]
            if len(pin) == 6:
                s.warehouse_pincode = pin
        if "deliveryDateMode" in body:
            mode = str(body["deliveryDateMode"] or "").strip().lower()
            if mode in ("delhivery_tat", "manual_days"):
                s.delivery_date_mode = mode
        if "delhiveryMot" in body:
            mot = str(body["delhiveryMot"] or "").strip().upper()
            if mot in ("S", "E", "N"):
                s.delhivery_mot = mot
        if "dispatchHandlingDays" in body:
            try:
                s.dispatch_handling_days = max(0, min(15, int(body["dispatchHandlingDays"])))
            except (TypeError, ValueError):
                pass
        if "deliveryDays" in body:
            try:
                days = max(1, min(60, int(body["deliveryDays"] or 7)))
            except (TypeError, ValueError):
                days = 7
            s.default_min_days = days
            s.default_max_days = days
        if "skipSundays" in body:
            s.skip_sundays = bool(body["skipSundays"])
        if "codFee" in body:
            s.cod_fee = max(0.0, float(body["codFee"] or 0.0))
        if "unserviceableMessage" in body:
            msg = str(body["unserviceableMessage"] or "").strip()
            if msg:
                s.unserviceable_message = msg

        # Always keep storefront free delivery & Delhivery-driven COD eligibility
        s.serviceability_mode = "delhivery_b2c"
        s.base_shipping_fee = 0.0
        s.free_delivery_min_order = 0.0
        s.free_delivery_min_qty = 0
        s.cod_enabled = True
        s.cod_max_amount = 0.0
        s.respect_product_free_shipping = False

        s.updated_at = datetime.now(timezone.utc)
        s.save()
        invalidate_delivery_cache()
        return Response(
            {
                "success": True,
                "message": "Global delivery settings updated.",
                "data": get_delivery_config(),
            },
            status=status.HTTP_200_OK,
        )
