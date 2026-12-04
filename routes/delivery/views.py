import re
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import AllowAny
from utils.delivery_engine import evaluate_delivery, get_delivery_config


class DeliveryCheckView(APIView):
    """Public endpoint for PDP, Cart, Address Form & Checkout location serviceability and ETA."""
    permission_classes = [AllowAny]

    def _run_check(self, params_or_body):
        pincode = str(params_or_body.get("pincode") or "").strip()
        city = str(params_or_body.get("city") or "").strip()
        state = str(params_or_body.get("state") or "").strip()

        clean_pin = re.sub(r"\D", "", pincode)
        if pincode and len(clean_pin) != 6:
            return Response(
                {
                    "success": False,
                    "message": "Please enter a valid 6-digit Indian pincode.",
                    "data": {
                        "serviceable": False,
                        "message": "Please enter a valid 6-digit Indian pincode.",
                    },
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not clean_pin and not city and not state:
            return Response(
                {"success": False, "message": "Provide a pincode or city/state to check delivery."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        raw_pids = params_or_body.get("productIds") or []
        if isinstance(raw_pids, str):
            product_ids = [int(x.strip()) for x in raw_pids.split(",") if x.strip().isdigit()]
        elif isinstance(raw_pids, list):
            product_ids = [int(x) for x in raw_pids if str(x).isdigit()]
        else:
            product_ids = []

        try:
            subtotal = float(params_or_body.get("subtotal") or 0.0)
        except (TypeError, ValueError):
            subtotal = 0.0
        try:
            total_qty = int(params_or_body.get("totalQty") or params_or_body.get("quantity") or 1)
        except (TypeError, ValueError):
            total_qty = 1

        result = evaluate_delivery(
            pincode=clean_pin,
            city=city,
            state=state,
            product_ids=product_ids,
            subtotal=subtotal,
            total_qty=total_qty,
        )
        return Response({"success": True, "data": result}, status=status.HTTP_200_OK)

    def get(self, request):
        return self._run_check(request.query_params)

    def post(self, request):
        return self._run_check(request.data or {})


class PublicDeliveryConfigView(APIView):
    """Returns global non-sensitive shipping policy defaults (mode, cutoff, free delivery threshold, COD rules)."""
    permission_classes = [AllowAny]

    def get(self, request):
        cfg = get_delivery_config()
        s = cfg["settings"]
        return Response(
            {
                "success": True,
                "data": {
                    "serviceabilityMode": s["serviceabilityMode"],
                    "warehouseCity": s["warehouseCity"],
                    "warehouseState": s["warehouseState"],
                    "defaultMinDays": s["defaultMinDays"],
                    "defaultMaxDays": s["defaultMaxDays"],
                    "dispatchCutoffHour": s["dispatchCutoffHour"],
                    "skipSundays": s["skipSundays"],
                    "baseShippingFee": s["baseShippingFee"],
                    "freeDeliveryMinOrder": s["freeDeliveryMinOrder"],
                    "freeDeliveryMinQty": s["freeDeliveryMinQty"],
                    "codEnabled": s["codEnabled"],
                    "codMaxAmount": s["codMaxAmount"],
                    "codFee": s["codFee"],
                    "respectProductFreeShipping": s["respectProductFreeShipping"],
                    "unserviceableMessage": s["unserviceableMessage"],
                    "activeZonesCount": len([z for z in cfg["zones"] if z.get("isActive", True) and z.get("isServiceable", True)]),
                },
            },
            status=status.HTTP_200_OK,
        )
