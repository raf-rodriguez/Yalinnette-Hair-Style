"""Administration portal: customer directory and administrative users (RBAC)."""
from django.db import transaction
from django.db.models import Count, Max, Q, Sum
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit.services import audit
from apps.common.exceptions import DomainError
from apps.common.pagination import StandardPagination
from apps.common.permissions import IsStaffRole, IsSuperAdmin, Roles, require_recent_auth
from apps.notifications.services import send_email

from . import services
from .models import AdminProfile, OneTimeToken, User

PAID = ["paid", "partially_refunded", "refunded"]


def _customer_row(u) -> dict:
    """Never includes passwords, hashes, TOTP secrets, recovery codes, session tokens or card data."""
    profile = getattr(u, "customer_profile", None)
    postal = next((a for a in u.addresses.all() if a.kind == "postal"), None) or next(iter(u.addresses.all()), None)
    return {
        "id": str(u.public_id), "first_name": u.first_name, "last_name": u.last_name, "email": u.email,
        "phone_primary": getattr(profile, "phone_primary", ""), "phone_secondary": getattr(profile, "phone_secondary", ""),
        "postal_address": ({"line1": postal.line1, "line2": postal.line2, "urbanization": postal.urbanization, "city": postal.city,
                            "state": postal.state, "postal_code": postal.postal_code} if postal else None),
        "created_at": u.created_at, "status": "blocked" if u.blocked_at else ("active" if u.is_active else "inactive"),
        "email_verified": u.email_verified, "mfa_enabled": u.mfa_enabled,
        "last_login": u.last_login, "order_count": u.order_count, "total_spent": str(u.total_spent or "0.00"),
    }


def customers_queryset(params):
    qs = (
        User.objects.filter(role=Roles.CUSTOMER).select_related("customer_profile").prefetch_related("addresses")
        .annotate(
            order_count=Count("orders", filter=Q(orders__payment_status__in=PAID), distinct=True),
            total_spent=Sum("orders__total", filter=Q(orders__payment_status__in=PAID)),
            last_order=Max("orders__created_at"),
        )
    )
    if params.get("search"):
        t = params["search"].strip()[:100]
        qs = qs.filter(Q(first_name__icontains=t) | Q(last_name__icontains=t) | Q(email__icontains=t)
                       | Q(customer_profile__phone_primary__icontains=t))
    status = params.get("status")
    if status == "blocked":
        qs = qs.filter(blocked_at__isnull=False)
    elif status == "active":
        qs = qs.filter(blocked_at__isnull=True, is_active=True)
    if params.get("verified") in ("0", "1"):
        qs = qs.filter(email_verified=params["verified"] == "1")
    return qs.order_by("-created_at")


class CustomerDirectoryView(APIView):
    permission_classes = [IsStaffRole]

    def get(self, request):
        paginator = StandardPagination()
        page = paginator.paginate_queryset(customers_queryset(request.query_params), request, view=self)
        return paginator.get_paginated_response([_customer_row(u) for u in page])


class CustomerDetailView(APIView):
    permission_classes = [IsStaffRole]

    def get(self, request, public_id):
        user = get_object_or_404(customers_queryset({}), public_id=public_id)
        from apps.orders.serializers import AdminOrderListSerializer
        from apps.product_requests.views import RequestSerializer

        data = _customer_row(user)
        data["addresses"] = [{"kind": a.kind, "line1": a.line1, "line2": a.line2, "urbanization": a.urbanization, "city": a.city,
                              "state": a.state, "postal_code": a.postal_code, "country": a.country, "is_default": a.is_default}
                             for a in user.addresses.all()]
        data["orders"] = AdminOrderListSerializer(user.orders.prefetch_related("items")[:50], many=True).data
        data["product_requests"] = RequestSerializer(user.product_requests.select_related("product__inventory", "product__category")[:50], many=True).data
        data["active_sessions"] = user.sessions.filter(revoked_at__isnull=True, expires_at__gt=timezone.now()).count()
        audit("customer.viewed", request=request, resource=user)
        return Response(data)


class CustomerActionView(APIView):
    """block | reactivate | revoke-sessions"""

    permission_classes = [IsStaffRole]

    def post(self, request, public_id, action):
        user = get_object_or_404(User, public_id=public_id, role=Roles.CUSTOMER)
        if action == "block":
            reason = str(request.data.get("reason", "")).strip()
            if not reason:
                raise DomainError("Se requiere un motivo.", code="reason_required")
            user.blocked_at, user.blocked_reason = timezone.now(), reason[:255]
            user.save(update_fields=["blocked_at", "blocked_reason", "updated_at"])
            services.revoke_sessions(user)
            audit("customer.blocked", request=request, resource=user, changes={"reason": reason})
        elif action == "reactivate":
            user.blocked_at, user.blocked_reason, user.is_active = None, "", True
            user.save(update_fields=["blocked_at", "blocked_reason", "is_active", "updated_at"])
            audit("customer.reactivated", request=request, resource=user)
        elif action == "revoke-sessions":
            require_recent_auth(request)
            n = services.revoke_sessions(user)
            audit("customer.sessions_revoked", request=request, resource=user, changes={"count": n})
        else:
            return Response(status=404)
        return Response(_customer_row(customers_queryset({}).get(pk=user.pk)))


# ─── Administrative users (SUPER_ADMIN) ──────────────────────────────────────


class AdminUserSerializer(serializers.Serializer):
    first_name = serializers.CharField(max_length=80)
    last_name = serializers.CharField(max_length=80)
    email = serializers.EmailField()
    role = serializers.ChoiceField(choices=[Roles.ADMIN, Roles.SUPER_ADMIN])


def _admin_row(u) -> dict:
    return {"id": str(u.public_id), "first_name": u.first_name, "last_name": u.last_name, "email": u.email, "role": u.role,
            "is_active": u.is_active and not u.blocked_at, "mfa_enabled": u.mfa_enabled, "last_login": u.last_login,
            "created_at": u.created_at}


class AdminUserListCreateView(APIView):
    permission_classes = [IsSuperAdmin]

    def get(self, request):
        return Response([_admin_row(u) for u in User.objects.filter(role__in=Roles.STAFF).order_by("first_name")])

    def post(self, request):
        require_recent_auth(request)
        s = AdminUserSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        d = s.validated_data
        if User.objects.filter(email__iexact=d["email"]).exists():
            raise DomainError("Ya existe una cuenta con este correo.", code="email_in_use", status_code=409)
        with transaction.atomic():
            user = User.objects.create_user(email=d["email"], password=None, first_name=d["first_name"], last_name=d["last_name"])
            user.role = d["role"]
            user.set_unusable_password()
            user.save()
            AdminProfile.objects.create(user=user)
        from django.conf import settings

        token = OneTimeToken.issue(user, "admin_invite")
        send_email("admin_invite", user.email, {"first_name": user.first_name,
                   "link": f"{settings.FRONTEND_URL}/admin/accept-invite?token={token}"}, user=user)
        audit("admin.user_invited", request=request, resource=user, changes={"role": user.role})
        return Response(_admin_row(user), status=201)


class AdminUserDetailView(APIView):
    permission_classes = [IsSuperAdmin]

    def patch(self, request, public_id):
        require_recent_auth(request)
        target = get_object_or_404(User, public_id=public_id, role__in=Roles.STAFF)
        role = request.data.get("role")
        active = request.data.get("is_active")
        changes = {}
        with transaction.atomic():
            super_admins = User.objects.select_for_update().filter(role=Roles.SUPER_ADMIN, is_active=True, blocked_at__isnull=True)
            losing_super = target.role == Roles.SUPER_ADMIN and (role == Roles.ADMIN or active is False)
            if losing_super and super_admins.count() <= 1:
                raise DomainError("Debe quedar al menos un super administrador activo.", code="last_super_admin", status_code=409)
            if target.pk == request.user.pk and (role or active is False):
                raise DomainError("No puedes cambiar tu propio rol ni desactivarte.", code="self_change", status_code=409)
            if role in (Roles.ADMIN, Roles.SUPER_ADMIN) and role != target.role:
                changes["role"] = {"from": target.role, "to": role}
                target.role = role
            if active is not None:
                changes["is_active"] = {"from": target.is_active, "to": bool(active)}
                target.is_active = bool(active)
                target.blocked_at = None if active else timezone.now()
            target.save()
        if active is False:
            services.revoke_sessions(target)
        audit("admin.user_updated", request=request, resource=target, changes=changes)
        return Response(_admin_row(target))
