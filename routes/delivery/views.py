import re
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import AllowAny
from utils.delivery_engine import evaluate_delivery, get_delivery_config


class DeliveryCheckView(APIView):
    """Public endpoint for PDP, Cart, Address Form & Checkout Delhivery B2C pincode verification."""
    permission_classes = [AllowAny]

    def _run_check(self, params_or_body):
        pincode = str(params_or_body.get("pincode") or "").strip()
        city = str(params_or_body.get("city") or "").strip()
        state = str(params_or_body.get("state") or "").strip()

        clean_pin = re.sub(r"\D", "", pincode)
        if not re.match(r"^[1-9][0-9]{5}$", clean_pin):
            return Response(
                {
                    "success": False,
                    "message": "Please enter a valid 6-digit Indian pincode.",
                    "data": {
                        "serviceable": False,
                        "codAvailable": False,
                        "codFee": 0.0,
                        "shippingFee": 0.0,
                        "isFreeDelivery": True,
                        "message": "Please enter a valid 6-digit Indian pincode.",
                    },
                },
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
    """Returns global non-sensitive delivery defaults (always free shipping, ETA schedule, COD fee)."""
    permission_classes = [AllowAny]

    def get(self, request):
        cfg = get_delivery_config()
        s = cfg["settings"]
        dlv = cfg.get("delhivery") or {}
        return Response(
            {
                "success": True,
                "data": {
                    "courier": "Delhivery",
                    "delhiveryEnvironment": dlv.get("environment", "production"),
                    "warehouseCity": s["warehouseCity"],
                    "warehouseState": s["warehouseState"],
                    "warehousePincode": s["warehousePincode"],
                    "deliveryDateMode": s["deliveryDateMode"],
                    "delhiveryMot": s["delhiveryMot"],
                    "dispatchHandlingDays": s["dispatchHandlingDays"],
                    "deliveryDays": s["deliveryDays"],
                    "skipSundays": s["skipSundays"],
                    "baseShippingFee": 0.0,
                    "freeDeliveryMinOrder": 0.0,
                    "freeDeliveryMinQty": 0,
                    "codEnabled": True,
                    "codFee": s["codFee"],
                    "unserviceableMessage": s["unserviceableMessage"],
                },
            },
            status=status.HTTP_200_OK,
        )
