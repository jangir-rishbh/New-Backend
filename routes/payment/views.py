import os
import hmac
import hashlib
import time
import razorpay
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from middlewares.authenticate import IsAuthenticatedCustom
from db.models import Address
from utils.delivery_engine import evaluate_delivery

def get_razorpay_client():
    key_id = os.getenv("RAZORPAY_KEY_ID")
    key_secret = os.getenv("RAZORPAY_KEY_SECRET")
    if not key_id or not key_secret:
        raise ValueError("Razorpay credentials are not configured")
    return razorpay.Client(auth=(key_id, key_secret))

class RazorpayCreateOrderView(APIView):
    permission_classes = [IsAuthenticatedCustom]

    def post(self, request):
        try:
            body = request.data or {}
            amount = float(body.get("amount", 0))
            if not amount or amount <= 0:
                return Response({"success": False, "message": "Valid amount is required"}, status=status.HTTP_400_BAD_REQUEST)

            # Enforce location serviceability BEFORE opening Razorpay payment sheet
            address_id = body.get("addressId")
            pincode = str(body.get("pincode") or "").strip()
            city = str(body.get("city") or "").strip()
            state = str(body.get("state") or "").strip()
            if address_id and not pincode:
                addr = Address.objects.filter(id=address_id, user_id=request.user.id).first()
                if addr:
                    pincode = addr.pincode or ""
                    city = city or addr.city or ""
                    state = state or addr.state or ""
            if address_id or pincode or city or state:
                deliv_check = evaluate_delivery(
                    pincode=pincode,
                    city=city,
                    state=state,
                    product_ids=body.get("productIds") or [],
                    subtotal=float(body.get("subtotal") or amount),
                    total_qty=int(body.get("totalQty") or 1),
                )
                if not deliv_check.get("serviceable"):
                    return Response(
                        {
                            "success": False,
                            "code": "LOCATION_NOT_SERVICEABLE",
                            "message": deliv_check.get("message") or "Delivery is not available for the selected address.",
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )

            client = get_razorpay_client()
            order = client.order.create({
                "amount": round(amount * 100),
                "currency": "INR",
                "receipt": f"rcpt_{int(time.time() * 1000)}",
            })

            resp_data = {
                "orderId": order["id"],
                "amount": order["amount"],
                "currency": order["currency"],
                "keyId": os.getenv("RAZORPAY_KEY_ID"),
            }
            return Response({
                "success": True,
                **resp_data,
                "data": resp_data,
            }, status=status.HTTP_200_OK)
        except Exception as err:
            return Response({"success": False, "message": str(err)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

class RazorpayVerifyView(APIView):
    permission_classes = [IsAuthenticatedCustom]

    def post(self, request):
        body = request.data or {}
        order_id = body.get("razorpay_order_id")
        payment_id = body.get("razorpay_payment_id")
        signature = body.get("razorpay_signature")

        if not order_id or not payment_id or not signature:
            return Response({
                "success": False,
                "verified": False,
                "message": "Missing payment verification fields"
            }, status=status.HTTP_400_BAD_REQUEST)

        secret = os.getenv("RAZORPAY_KEY_SECRET")
        if not secret:
            return Response({
                "success": False,
                "verified": False,
                "message": "Razorpay secret is not configured"
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        msg = f"{order_id}|{payment_id}".encode("utf-8")
        expected = hmac.new(secret.encode("utf-8"), msg, hashlib.sha256).hexdigest()

        if expected != signature:
            return Response({
                "success": False,
                "verified": False,
                "message": "Invalid payment signature"
            }, status=status.HTTP_400_BAD_REQUEST)

        return Response({
            "success": True,
            "verified": True,
            "message": "Payment verified successfully"
        }, status=status.HTTP_200_OK)

