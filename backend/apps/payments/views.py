"""Customer payment methods via Stripe Customer + SetupIntent. Only brand/last4/expiry are ever shown."""
from django.conf import settings
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import CustomerProfile
from apps.audit.services import audit
from apps.common.exceptions import DomainError
from apps.common.permissions import IsCustomer

from . import gateway


def _card(pm, default_id):
    card = pm.get("card") or {}
    return {"id": pm["id"], "brand": card.get("brand"), "last4": card.get("last4"), "exp_month": card.get("exp_month"),
            "exp_year": card.get("exp_year"), "wallet": (card.get("wallet") or {}).get("type"), "is_default": pm["id"] == default_id}


class PaymentConfigView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        return Response({"publishable_key": settings.STRIPE_PUBLISHABLE_KEY, "mode": gateway.mode()})


class PaymentMethodListView(APIView):
    permission_classes = [IsCustomer]

    def get(self, request):
        profile, _ = CustomerProfile.objects.get_or_create(user=request.user)
        if not profile.stripe_customer_id:
            return Response({"payment_methods": []})
        methods = gateway.list_payment_methods(profile.stripe_customer_id)
        return Response({"payment_methods": [_card(pm, profile.default_payment_method_id) for pm in methods["data"]]})


class SetupIntentView(APIView):
    permission_classes = [IsCustomer]

    def post(self, request):
        customer_id = gateway.ensure_customer(request.user)
        intent = gateway.create_setup_intent(customer_id)
        return Response({"client_secret": intent["client_secret"], "publishable_key": settings.STRIPE_PUBLISHABLE_KEY})


def _owned_pm(user, pm_id: str):
    profile, _ = CustomerProfile.objects.get_or_create(user=user)
    pm = gateway.retrieve_payment_method(pm_id) if profile.stripe_customer_id and pm_id.startswith("pm_") else None
    if not pm or pm.get("customer") != profile.stripe_customer_id:  # ownership check against Stripe
        raise DomainError("Método de pago no encontrado.", code="not_found", status_code=404)
    return profile, pm


class PaymentMethodDefaultView(APIView):
    permission_classes = [IsCustomer]

    def post(self, request, pm_id):
        profile, pm = _owned_pm(request.user, pm_id)
        gateway.set_default_payment_method(profile.stripe_customer_id, pm["id"])
        profile.default_payment_method_id = pm["id"]
        profile.save(update_fields=["default_payment_method_id", "updated_at"])
        audit("payment.method_default", request=request, resource=request.user)
        return Response({"detail": "Se actualizó tu método de pago preferido."})


class PaymentMethodDeleteView(APIView):
    permission_classes = [IsCustomer]

    def delete(self, request, pm_id):
        profile, pm = _owned_pm(request.user, pm_id)
        gateway.detach_payment_method(pm["id"])
        if profile.default_payment_method_id == pm["id"]:
            profile.default_payment_method_id = ""
            profile.save(update_fields=["default_payment_method_id", "updated_at"])
        audit("payment.method_removed", request=request, resource=request.user)
        return Response(status=204)
