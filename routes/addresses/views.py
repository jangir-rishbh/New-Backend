from datetime import datetime, timezone
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import AllowAny
from middlewares.authenticate import IsAuthenticatedCustom
from db.models import Address

def format_address(row):
    if not row:
        return None
    house_no = getattr(row, "house_no", None) or getattr(row, "address_line1", None) or ""
    road_area = getattr(row, "road_area", None) or getattr(row, "address_line2", None) or ""
    line1 = getattr(row, "address_line1", None) or house_no or ""
    line2 = getattr(row, "address_line2", None) or road_area or ""
    return {
        "id": str(getattr(row, "id", "")),
        "userId": getattr(row, "user_id", None),
        "fullName": getattr(row, "full_name", "") or "",
        "name": getattr(row, "full_name", "") or "",
        "phone": getattr(row, "phone", "") or "",
        "altPhone": getattr(row, "alt_phone", "") or "",
        "pincode": getattr(row, "pincode", "") or "",
        "state": getattr(row, "state", "") or "",
        "city": getattr(row, "city", "") or "",
        "houseNo": house_no,
        "roadArea": road_area,
        "landmark": getattr(row, "landmark", "") or "",
        "addressLine": house_no,
        "addressLine1": line1,
        "address_line1": line1,
        "addressLine2": line2,
        "address_line2": line2,
        "locality": road_area,
        "addressType": "work" if getattr(row, "address_type", "") in ("office", "work") else "home",
        "isDefault": bool(getattr(row, "is_default", False)),
        "country": getattr(row, "country", "India") or "India",
        "createdAt": getattr(row, "created_at", "").isoformat() if hasattr(getattr(row, "created_at", None), "isoformat") else str(getattr(row, "created_at", "")),
        "updatedAt": getattr(row, "updated_at", "").isoformat() if hasattr(getattr(row, "updated_at", None), "isoformat") else str(getattr(row, "updated_at", "")),
    }

class AddressListView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, user_id=None):
        if not user_id or str(user_id).lower() in ("undefined", "null", "none"):
            requested_uid = request.user.id if request.user else request.query_params.get("userId")
        else:
            requested_uid = user_id

        if not requested_uid:
            return Response({"success": False, "message": "userId is required"}, status=status.HTTP_401_UNAUTHORIZED)

        try:
            requested_uid = int(requested_uid)
        except (ValueError, TypeError):
            return Response({"success": False, "message": "Invalid userId"}, status=status.HTTP_400_BAD_REQUEST)

        if request.user and str(requested_uid) != str(request.user.id) and not getattr(request.user, "is_admin_flag", False):
            return Response({"success": False, "message": "Forbidden: Cannot access another user's addresses."}, status=status.HTTP_403_FORBIDDEN)

        addresses = Address.objects.filter(user_id=requested_uid).order_by("-is_default", "-created_at")
        data = [format_address(a) for a in addresses]
        return Response({"success": True, "data": data}, status=status.HTTP_200_OK)

    def post(self, request):
        body = request.data or {}
        user_id = body.get("userId")
        effective_uid = request.user.id if request.user and not getattr(request.user, "is_admin_flag", False) else (user_id or (request.user.id if request.user else None))
        if not effective_uid:
            return Response({"success": False, "message": "userId is required"}, status=status.HTTP_401_UNAUTHORIZED)
        try:
            effective_uid = int(effective_uid)
        except (ValueError, TypeError):
            return Response({"success": False, "message": "Invalid userId"}, status=status.HTTP_400_BAD_REQUEST)

        full_name = body.get("fullName") or ""
        phone = body.get("phone") or ""
        alt_phone = body.get("altPhone")
        pincode = body.get("pincode") or ""
        state_val = body.get("state") or ""
        city = body.get("city") or ""
        house_no = body.get("houseNo") or body.get("addressLine") or ""
        road_area = body.get("roadArea") or body.get("locality") or ""
        landmark = body.get("landmark")
        address_type = "office" if body.get("addressType") in ("office", "work") else "home"
        is_default = bool(body.get("isDefault", False))

        if is_default:
            Address.objects.filter(user_id=effective_uid).update(is_default=False)

        addr = Address.objects.create(
            user_id=effective_uid,
            full_name=full_name,
            phone=phone,
            alt_phone=alt_phone,
            pincode=pincode,
            state=state_val,
            city=city,
            house_no=house_no,
            road_area=road_area,
            address_line1=", ".join(filter(None, [house_no, road_area])) or house_no or "",
            landmark=landmark,
            address_type=address_type,
            is_default=is_default,
            country="India"
        )

        return Response({
            "success": True,
            "message": "Address saved successfully",
            "data": format_address(addr)
        }, status=status.HTTP_201_CREATED)

class AddressDetailView(APIView):
    permission_classes = [AllowAny]

    def put(self, request, pk):
        addr = Address.objects.filter(id=pk).first()
        if not addr:
            return Response({"success": False, "message": "Address not found."}, status=status.HTTP_404_NOT_FOUND)

        req_uid = str(request.user.id) if request.user else str((request.data or {}).get("userId", ""))
        is_admin = getattr(request.user, "is_admin_flag", False) if request.user else False
        if not is_admin and req_uid and str(addr.user_id) != req_uid:
            return Response({"success": False, "message": "Forbidden: Cannot modify another user's address."}, status=status.HTTP_403_FORBIDDEN)
        if not request.user and not req_uid:
            return Response({"success": False, "message": "Authentication or userId is required."}, status=status.HTTP_401_UNAUTHORIZED)

        body = request.data or {}
        if "isDefault" in body and body["isDefault"]:
            Address.objects.filter(user_id=addr.user_id).update(is_default=False)
            addr.is_default = True

        for k in ("fullName", "phone", "altPhone", "pincode", "state", "city", "landmark"):
            if k in body:
                db_col = {"fullName": "full_name", "altPhone": "alt_phone"}.get(k, k)
                setattr(addr, db_col, body[k])

        house_no = body.get("houseNo") or body.get("addressLine")
        if house_no is not None:
            addr.house_no = house_no
            addr.address_line1 = house_no

        road_area = body.get("roadArea") or body.get("locality")
        if road_area is not None:
            addr.road_area = road_area

        if "addressType" in body:
            addr.address_type = "office" if body["addressType"] in ("office", "work") else "home"

        addr.save()
        return Response({
            "success": True,
            "message": "Address updated successfully",
            "data": format_address(addr)
        }, status=status.HTTP_200_OK)

    def delete(self, request, pk):
        addr = Address.objects.filter(id=pk).first()
        if not addr:
            return Response({"success": False, "message": "Address not found."}, status=status.HTTP_404_NOT_FOUND)

        req_uid = str(request.user.id) if request.user else str((request.data or {}).get("userId", ""))
        is_admin = getattr(request.user, "is_admin_flag", False) if request.user else False
        if not is_admin and req_uid and str(addr.user_id) != req_uid:
            return Response({"success": False, "message": "Forbidden: Cannot delete another user's address."}, status=status.HTTP_403_FORBIDDEN)
        if not request.user and not req_uid:
            return Response({"success": False, "message": "Authentication or userId is required."}, status=status.HTTP_401_UNAUTHORIZED)

        addr.delete()
        return Response({"success": True, "message": "Address deleted successfully"}, status=status.HTTP_200_OK)

    def patch(self, request, pk):
        # Default toggling
        addr = Address.objects.filter(id=pk).first()
        if not addr:
            return Response({"success": False, "message": "Address not found."}, status=status.HTTP_404_NOT_FOUND)

        req_uid = str(request.user.id) if request.user else str((request.data or {}).get("userId", ""))
        is_admin = getattr(request.user, "is_admin_flag", False) if request.user else False
        if not is_admin and req_uid and str(addr.user_id) != req_uid:
            return Response({"success": False, "message": "Forbidden: Cannot modify another user's address."}, status=status.HTTP_403_FORBIDDEN)
        if not request.user and not req_uid:
            return Response({"success": False, "message": "Authentication or userId is required."}, status=status.HTTP_401_UNAUTHORIZED)

        Address.objects.filter(user_id=addr.user_id).update(is_default=False)
        addr.is_default = True
        addr.save()

        return Response({
            "success": True,
            "message": "Default address updated",
            "data": format_address(addr)
        }, status=status.HTTP_200_OK)

class AddressDispatchView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, identifier=None):
        return AddressListView().get(request, user_id=identifier)

    def put(self, request, identifier=None):
        return AddressDetailView().put(request, pk=identifier)

    def delete(self, request, identifier=None):
        return AddressDetailView().delete(request, pk=identifier)

    def patch(self, request, identifier=None):
        return AddressDetailView().patch(request, pk=identifier)

