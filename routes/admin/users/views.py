import math
import bcrypt
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from middlewares.require_admin import IsAdminUserStrict
from db.models import Profile, AdminUser, UserDetail, Address, Order

class AdminUserListView(APIView):
    permission_classes = [IsAdminUserStrict]

    def get(self, request):
        from django.db.models import Q

        page = max(1, int(request.query_params.get("page", 1)))
        limit = min(100, max(1, int(request.query_params.get("limit", 20))))
        search = (request.query_params.get("search") or request.query_params.get("q") or "").strip()
        role_filter = (request.query_params.get("role") or "").strip().lower()
        status_filter = (request.query_params.get("status") or "").strip().lower()
        sort = (request.query_params.get("sort") or "newest").strip()

        qs = Profile.objects.all()

        if search:
            if search.isdigit():
                qs = qs.filter(
                    Q(id=int(search)) |
                    Q(full_name__icontains=search) |
                    Q(email__icontains=search) |
                    Q(phone__icontains=search)
                )
            else:
                qs = qs.filter(
                    Q(full_name__icontains=search) |
                    Q(email__icontains=search) |
                    Q(phone__icontains=search)
                )

        if role_filter:
            qs = qs.filter(role__iexact=role_filter)

        if status_filter:
            qs = qs.filter(status__iexact=status_filter)

        if sort == "oldest":
            qs = qs.order_by("created_at")
        elif sort == "name":
            qs = qs.order_by("full_name")
        else:
            qs = qs.order_by("-created_at")

        total = qs.count()
        start = (page - 1) * limit
        profiles = list(qs[start:start+limit])
        p_ids = [p.id for p in profiles]

        details_map = {d.user_id: d for d in UserDetail.objects.filter(user_id__in=p_ids)}
        admin_uids = set(AdminUser.objects.filter(user_id__in=p_ids).values_list("user_id", flat=True))

        user_orders = list(Order.objects.filter(user_id__in=p_ids))
        orders_by_user = {}
        for o in user_orders:
            orders_by_user.setdefault(o.user_id, []).append(o)

        data = []
        for p in profiles:
            d = details_map.get(p.id)
            ords = orders_by_user.get(p.id, [])
            total_orders = len(ords)
            paid_orders = 0
            lifetime_val = 0.0

            for o in ords:
                amt = float(o.total_amount or 0)
                p_status = (o.payment_status or "").lower()
                is_paid = p_status in ("completed", "paid", "success")
                if is_paid:
                    paid_orders += 1
                    lifetime_val += amt

            data.append({
                "id": p.id,
                "name": p.full_name,
                "fullName": p.full_name,
                "email": p.email,
                "phone": p.phone or "—",
                "emailVerified": bool(p.email_verified),
                "status": p.status or "active",
                "role": p.role or "customer",
                "orders": total_orders,
                "totalOrders": total_orders,
                "paidOrders": paid_orders,
                "lifetimeValue": lifetime_val,
                "lastLoginAt": p.last_login_at.isoformat() if p.last_login_at else None,
                "gender": d.gender if d else None,
                "dob": d.dob.isoformat() if (d and d.dob) else None,
                "profileImageUrl": d.profile_image_url if d else None,
                "joined": p.created_at.strftime("%d %b %Y") if p.created_at else "—",
                "createdAt": p.created_at.isoformat() if hasattr(p.created_at, "isoformat") else str(p.created_at),
                "isAdmin": p.id in admin_uids,
            })

        if sort == "orders":
            data.sort(key=lambda x: x["orders"], reverse=True)
        elif sort == "spent":
            data.sort(key=lambda x: x["lifetimeValue"], reverse=True)

        return Response({
            "success": True,
            "data": data,
            "meta": {
                "page": page,
                "limit": limit,
                "total": total,
                "totalPages": math.ceil(total / limit) if limit else 1,
            }
        }, status=status.HTTP_200_OK)

    def post(self, request):
        body = request.data or {}
        hashed = bcrypt.hashpw(body.get("password", "TempPass@123").encode("utf-8"), bcrypt.gensalt(10)).decode("utf-8")
        u = Profile.objects.create(
            full_name=body.get("fullName", ""),
            email=body.get("email", "").strip().lower(),
            password_hash=hashed,
            phone=body.get("phone", ""),
            role=body.get("role", "customer"),
            status=body.get("status", "active"),
            email_verified=True
        )
        if body.get("role") in ("admin", "super_admin"):
            AdminUser.objects.create(user=u, is_super_admin=body.get("role") == "super_admin")

        return Response({"success": True, "data": {"id": u.id, "email": u.email}}, status=status.HTTP_201_CREATED)

class AdminUserDetailView(APIView):
    permission_classes = [IsAdminUserStrict]

    def get(self, request, pk):
        u = Profile.objects.filter(id=pk).first()
        if not u: return Response({"success": False, "message": "User not found."}, status=status.HTTP_404_NOT_FOUND)
        details = UserDetail.objects.filter(user=u).first()
        admin_entry = AdminUser.objects.filter(user_id=u.id).first()

        # Addresses
        raw_addresses = list(Address.objects.filter(user=u).order_by("-is_default"))
        addresses = []
        for a in raw_addresses:
            addr_line = [a.house_no, a.road_area, a.landmark, a.address_line1]
            addr_str = ", ".join([p for p in addr_line if p]) or "—"
            addresses.append({
                "id": a.id,
                "fullName": a.full_name or u.full_name,
                "phone": a.phone or u.phone,
                "altPhone": a.alt_phone or None,
                "pincode": a.pincode,
                "state": a.state,
                "city": a.city,
                "houseNo": a.house_no or "",
                "roadArea": a.road_area or "",
                "landmark": a.landmark or "",
                "addressLine": addr_str,
                "addressType": a.address_type or "home",
                "label": "Office / Work" if a.address_type == "office" else "Home",
                "country": a.country or "India",
                "isDefault": bool(a.is_default),
                "createdAt": a.created_at.isoformat() if hasattr(a.created_at, "isoformat") else str(a.created_at),
            })
        default_address = next((a for a in addresses if a["isDefault"]), addresses[0] if addresses else None)

        # Orders
        raw_orders = list(Order.objects.filter(user=u).order_by("-created_at")[:20])
        total_spent = 0.0
        lifetime_value = 0.0
        paid_orders_count = 0
        orders = []
        for o in raw_orders:
            amt = float(o.total_amount or 0)
            total_spent += amt
            p_status = (o.payment_status or "").lower()
            is_paid = p_status in ("completed", "paid", "success")
            if is_paid:
                paid_orders_count += 1
                lifetime_value += amt
            orders.append({
                "id": o.id,
                "orderNumber": f"#{str(o.id)[-8:].upper()}",
                "totalAmount": amt,
                "paymentStatus": o.payment_status or "Pending",
                "orderStatus": o.order_status or "Pending",
                "paymentMethod": o.payment_method or "COD",
                "createdAt": o.created_at.isoformat() if hasattr(o.created_at, "isoformat") else str(o.created_at),
                "placedAt": o.created_at.isoformat() if hasattr(o.created_at, "isoformat") else str(o.created_at),
            })

        data = {
            "id": u.id,
            "name": u.full_name,
            "fullName": u.full_name,
            "email": u.email,
            "phone": u.phone or "—",
            "emailVerified": bool(u.email_verified),
            "status": u.status or "active",
            "role": u.role or "customer",
            "isAdmin": bool(admin_entry),
            "isSuperAdmin": bool(admin_entry and admin_entry.is_super_admin),
            "lastLoginAt": u.last_login_at.isoformat() if u.last_login_at else None,
            "gender": details.gender if details else None,
            "dob": details.dob.isoformat() if (details and details.dob) else None,
            "profileImageUrl": details.profile_image_url if details else None,
            "addresses": addresses,
            "defaultAddress": default_address,
            "orders": orders,
            "totalOrders": len(orders),
            "paidOrders": paid_orders_count,
            "totalSpent": total_spent,
            "lifetimeValue": lifetime_value,
            "joined": u.created_at.strftime("%d %b %Y") if u.created_at else "—",
            "createdAt": u.created_at.isoformat() if hasattr(u.created_at, "isoformat") else str(u.created_at),
        }
        return Response({"success": True, "data": data}, status=status.HTTP_200_OK)

    def patch(self, request, pk):
        u = Profile.objects.filter(id=pk).first()
        if not u: return Response({"success": False, "message": "User not found."}, status=status.HTTP_404_NOT_FOUND)

        body = request.data or {}
        if "status" in body:
            u.status = body["status"]
            u.save()
            return Response({"success": True, "message": f"User status updated to {u.status}."}, status=status.HTTP_200_OK)
        if "role" in body:
            if not getattr(request.admin, "is_super_admin", False):
                return Response({"success": False, "message": "Super admin required to change user role."}, status=status.HTTP_403_FORBIDDEN)
            u.role = body["role"]
            u.save()
            if u.role in ("admin", "super_admin"):
                AdminUser.objects.update_or_create(user_id=u.id, defaults={"is_super_admin": u.role == "super_admin"})
            else:
                AdminUser.objects.filter(user_id=u.id).delete()
            return Response({"success": True, "message": f"User role updated to {u.role}."}, status=status.HTTP_200_OK)

        return Response({"success": True, "data": {"id": u.id}}, status=status.HTTP_200_OK)

    def delete(self, request, pk):
        if not getattr(request.admin, "is_super_admin", False):
            return Response({"success": False, "message": "Super admin required to delete users."}, status=status.HTTP_403_FORBIDDEN)
        Profile.objects.filter(id=pk).delete()
        return Response({"success": True, "message": "User deleted."}, status=status.HTTP_200_OK)

