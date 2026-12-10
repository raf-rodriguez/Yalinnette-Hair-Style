from django.conf import settings
from rest_framework import serializers
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit.services import audit, diff
from apps.common.permissions import IsStaffRole, IsSuperAdmin, require_recent_auth
from apps.payments import gateway

from .models import StoreSettings


class StoreSettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = StoreSettings
        exclude = ["id", "singleton", "created_at"]
        read_only_fields = ["updated_at"]


class PublicStoreInfoView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        s = StoreSettings.load()
        return Response({
            "store_name": s.store_name, "support_email": s.support_email, "support_phone": s.support_phone,
            "pickup_enabled": s.pickup_enabled, "pickup_instructions": s.pickup_instructions,
            "shipping_enabled": s.shipping_enabled, "shipping_flat_fee": str(s.shipping_flat_fee),
            "free_shipping_threshold": str(s.free_shipping_threshold) if s.free_shipping_threshold is not None else None,
            "tax_enabled": s.tax_enabled, "tax_label": s.tax_label, "tax_rate_percent": str(s.tax_rate_percent),
            "currency": settings.CURRENCY, "slogan": settings.BRAND["slogan"],
        })


class StoreSettingsView(APIView):
    """ADMIN can read; only SUPER_ADMIN (with recent re-auth) can change critical commercial settings."""

    def get_permissions(self):
        return [IsStaffRole()] if self.request.method == "GET" else [IsSuperAdmin()]

    def get(self, request):
        data = StoreSettingsSerializer(StoreSettings.load()).data
        data["stripe"] = {  # status only — secrets are never returned
            "mode": gateway.mode(),
            "publishable_key_configured": bool(settings.STRIPE_PUBLISHABLE_KEY),
            "webhook_secret_configured": bool(settings.STRIPE_WEBHOOK_SECRET),
            "live_mode_authorized": settings.STRIPE_ALLOW_LIVE_MODE,
        }
        return Response(data)

    def patch(self, request):
        require_recent_auth(request)
        obj = StoreSettings.load()
        s = StoreSettingsSerializer(obj, data=request.data, partial=True)
        s.is_valid(raise_exception=True)
        changes = diff(obj, s.validated_data, list(s.validated_data))
        s.save()
        audit("settings.updated", request=request, resource=obj, changes=changes)
        return self.get(request)
