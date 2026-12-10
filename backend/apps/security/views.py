"""MFA management: TOTP, recovery codes, WebAuthn / passkeys / FIDO2 security keys."""
import secrets

from django.utils import timezone
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit.services import audit
from apps.common.permissions import require_recent_auth
from apps.notifications.services import send_email

from . import services
from .models import WebAuthnCredential


def _alert(user, event: str):
    send_email("security_alert", user.email, {"first_name": user.first_name, "event": event, "when": timezone.now().isoformat()}, user=user)


def _credential(c: WebAuthnCredential) -> dict:
    return {
        "id": str(c.public_id),
        "name": c.name,
        "device_type": c.device_type,
        "backed_up": c.backed_up,
        "transports": c.transports,
        "created_at": c.created_at,
        "last_used_at": c.last_used_at,
    }


class MfaStatusView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        return Response({
            "mfa_enabled": user.mfa_enabled,
            "mfa_required": user.is_staff_role,
            "totp_enabled": services.has_totp(user),
            "recovery_codes_remaining": services.remaining_recovery_codes(user),
            "webauthn_credentials": [_credential(c) for c in user.webauthn_credentials.filter(revoked_at__isnull=True)],
        })


class TotpSetupView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        if request.user.mfa_enabled:
            require_recent_auth(request)
        return Response(services.totp_begin(request.user))


class TotpConfirmView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_scope = "mfa"

    def post(self, request):
        user = request.user
        first_factor = not user.mfa_enabled
        if not services.totp_confirm(user, str(request.data.get("code", ""))):
            return Response({"detail": "Código incorrecto. Verifica la hora de tu equipo e inténtalo de nuevo.", "code": "invalid_mfa_code"}, status=400)
        codes = services.generate_recovery_codes(user) if first_factor or not services.remaining_recovery_codes(user) else None
        audit("security.mfa_enabled", request=request, resource=user, changes={"method": "totp"})
        _alert(user, "Se activó el MFA con app de autenticación")
        return Response({"detail": "App de autenticación activada.", "recovery_codes": codes})


class TotpDisableView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        user = request.user
        require_recent_auth(request)
        if not services.totp_verify(user, str(request.data.get("code", ""))):
            return Response({"detail": "Código incorrecto.", "code": "invalid_mfa_code"}, status=400)
        if user.is_staff_role and not user.webauthn_credentials.filter(revoked_at__isnull=True).exists():
            return Response({"detail": "Los administradores deben mantener al menos un método de MFA.", "code": "mfa_required"}, status=400)
        user.totp_devices.all().delete()
        if not user.mfa_enabled:
            user.recovery_codes.all().delete()
        audit("security.mfa_disabled", request=request, resource=user, changes={"method": "totp"})
        _alert(user, "Se desactivó el MFA con app de autenticación")
        return Response({"detail": "App de autenticación eliminada."})


class RecoveryCodesView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        user = request.user
        require_recent_auth(request)
        if not user.mfa_enabled:
            return Response({"detail": "Primero activa MFA.", "code": "mfa_not_enabled"}, status=400)
        codes = services.generate_recovery_codes(user)
        audit("security.recovery_codes_regenerated", request=request, resource=user)
        _alert(user, "Se generaron nuevos códigos de recuperación")
        return Response({"recovery_codes": codes})


class WebAuthnRegisterBeginView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        if request.user.mfa_enabled:
            require_recent_auth(request)
        ref = secrets.token_urlsafe(16)
        request.session["webauthn_reg_ref"] = ref
        return Response(services.registration_begin(request.user, ref))


class WebAuthnRegisterCompleteView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_scope = "mfa"

    def post(self, request):
        user = request.user
        first_factor = not user.mfa_enabled
        try:
            cred = services.registration_complete(
                user, request.session.pop("webauthn_reg_ref", ""), request.data.get("credential") or {}, request.data.get("name", "")
            )
        except Exception:
            audit("security.webauthn_register_failed", request=request, resource=user, result="failure")
            return Response({"detail": "No se pudo registrar la llave de seguridad.", "code": "webauthn_failed"}, status=400)
        codes = services.generate_recovery_codes(user) if first_factor else None
        audit("security.webauthn_registered", request=request, resource=user, changes={"credential": str(cred.public_id), "name": cred.name})
        _alert(user, f"Se añadió una llave de acceso ({cred.name})")
        return Response({"credential": _credential(cred), "recovery_codes": codes}, status=201)


class WebAuthnCredentialView(APIView):
    permission_classes = [IsAuthenticated]

    def _get(self, request, public_id):
        return WebAuthnCredential.objects.filter(user=request.user, public_id=public_id, revoked_at__isnull=True).first()

    def patch(self, request, public_id):
        cred = self._get(request, public_id)
        if not cred:
            return Response(status=404)
        cred.name = str(request.data.get("name", cred.name))[:60]
        cred.save(update_fields=["name", "updated_at"])
        return Response(_credential(cred))

    def delete(self, request, public_id):
        user = request.user
        require_recent_auth(request)
        cred = self._get(request, public_id)
        if not cred:
            return Response(status=404)
        remaining = user.webauthn_credentials.filter(revoked_at__isnull=True).exclude(pk=cred.pk).exists()
        if user.is_staff_role and not remaining and not services.has_totp(user):
            return Response({"detail": "Los administradores deben mantener al menos un método de MFA.", "code": "mfa_required"}, status=400)
        cred.revoked_at = timezone.now()
        cred.save(update_fields=["revoked_at", "updated_at"])
        audit("security.webauthn_removed", request=request, resource=user, changes={"credential": str(cred.public_id)})
        _alert(user, f"Se eliminó una llave de acceso ({cred.name})")
        return Response(status=204)
