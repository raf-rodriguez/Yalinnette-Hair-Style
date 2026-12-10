"""Authentication and self-service account endpoints (Customer and Administration portals)."""
import secrets

from django.contrib.auth import authenticate
from django.contrib.auth.hashers import make_password
from django.db import IntegrityError, transaction
from django.middleware.csrf import get_token
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import ensure_csrf_cookie
from rest_framework import generics, status
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit.models import AuditLog
from apps.audit.services import audit
from apps.notifications.services import send_email
from apps.security import services as mfa

from . import services
from .models import Address, AdminProfile, CustomerProfile, OneTimeToken, User, UserSession
from .serializers import (
    AddressSerializer,
    AvatarSerializer,
    EmailChangeSerializer,
    LoginSerializer,
    MeSerializer,
    PasswordChangeSerializer,
    PasswordResetSerializer,
    ProfileSerializer,
    RegisterSerializer,
    UserSessionSerializer,
)

GENERIC_LOGIN_ERROR = "Correo o contraseña incorrectos."
GENERIC_EMAIL_SENT = "Si la información es válida, te enviamos un correo con los próximos pasos."
_DUMMY_HASH = make_password(secrets.token_urlsafe(16))  # equalises timing for unknown emails


def _frontend_link(path: str, token: str) -> str:
    from django.conf import settings

    return f"{settings.FRONTEND_URL}{path}?token={token}"


def _mfa_methods(user) -> list[str]:
    methods = []
    if mfa.has_totp(user):
        methods.append("totp")
    if user.webauthn_credentials.filter(revoked_at__isnull=True).exists():
        methods.append("webauthn")
    if mfa.remaining_recovery_codes(user):
        methods.append("recovery_code")
    return methods


class CsrfView(APIView):
    permission_classes = [AllowAny]

    @method_decorator(ensure_csrf_cookie)
    def get(self, request):
        return Response({"csrfToken": get_token(request)})


class RegisterView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "register"

    def post(self, request):
        s = RegisterSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        data = s.validated_data
        existing = User.objects.filter(email__iexact=data["email"]).first()
        if existing:
            # Same response as a new registration: no account enumeration.
            send_email("register_existing", existing.email, {"first_name": existing.first_name}, user=existing)
            audit("auth.register_existing_email", request=request, resource=existing, result="failure")
            return Response({"detail": GENERIC_EMAIL_SENT}, status=status.HTTP_201_CREATED)
        try:
            with transaction.atomic():
                user = User.objects.create_user(
                    email=data["email"],
                    password=data["password"],
                    first_name=data["first_name"].strip(),
                    last_name=data["last_name"].strip(),
                    terms_accepted_at=timezone.now(),
                    password_changed_at=timezone.now(),
                )
                CustomerProfile.objects.create(user=user)
        except IntegrityError:
            return Response({"detail": GENERIC_EMAIL_SENT}, status=status.HTTP_201_CREATED)
        token = OneTimeToken.issue(user, "verify_email")
        send_email("verify_email", user.email, {"first_name": user.first_name, "link": _frontend_link("/verify-email", token)}, user=user)
        audit("auth.register", request=request, actor=user, resource=user)
        return Response({"detail": GENERIC_EMAIL_SENT}, status=status.HTTP_201_CREATED)


class VerifyEmailView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "email_verify"

    def post(self, request):
        token = OneTimeToken.consume(request.data.get("token", ""), "verify_email")
        if not token:
            raise ValidationError({"token": ["El enlace de verificación no es válido o ya venció."]})
        user = token.user
        if not user.email_verified:
            user.email_verified = True
            user.save(update_fields=["email_verified", "updated_at"])
            send_email("welcome", user.email, {"first_name": user.first_name}, user=user, dedupe_key=f"welcome:{user.pk}")
        audit("auth.email_verified", request=request, actor=user, resource=user)
        return Response({"detail": "Tu correo está verificado. Ya puedes iniciar sesión."})


class ResendVerificationView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "email_verify"

    def post(self, request):
        email = (request.data.get("email") or "").strip().lower()
        user = User.objects.filter(email__iexact=email, email_verified=False, is_active=True).first()
        if user:
            token = OneTimeToken.issue(user, "verify_email")
            send_email("verify_email", user.email, {"first_name": user.first_name, "link": _frontend_link("/verify-email", token)}, user=user)
        return Response({"detail": GENERIC_EMAIL_SENT})


class LoginView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "login"

    def post(self, request):
        s = LoginSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        email, password = s.validated_data["email"].strip().lower(), s.validated_data["password"]
        portal, remember = s.validated_data["portal"], s.validated_data["remember_me"]

        if services.is_locked(email):
            audit("auth.login_locked", request=request, resource_type="accounts.user", resource_id=email, result="denied")
            return Response({"detail": GENERIC_LOGIN_ERROR, "code": "invalid_credentials"}, status=401)

        user = authenticate(request, email=email, password=password)
        if user is None:
            if not User.objects.filter(email__iexact=email).exists():
                from django.contrib.auth.hashers import check_password

                check_password(password, _DUMMY_HASH)
            services.register_failure(email)
            audit("auth.login_failed", request=request, resource_type="accounts.user", resource_id=email, result="failure")
            return Response({"detail": GENERIC_LOGIN_ERROR, "code": "invalid_credentials"}, status=401)

        wrong_portal = (portal == "admin") != user.is_staff_role
        if wrong_portal or user.blocked_at:
            services.register_failure(email)
            audit("auth.login_denied", request=request, actor=user, resource=user, result="denied",
                  changes={"reason": "portal" if wrong_portal else "blocked"})
            return Response({"detail": GENERIC_LOGIN_ERROR, "code": "invalid_credentials"}, status=401)

        if not user.email_verified:
            return Response({"detail": "Verifica tu correo antes de iniciar sesión.", "code": "email_not_verified"}, status=403)

        methods = _mfa_methods(user)
        if user.mfa_enabled and methods:
            services.start_mfa_challenge(request, user, remember)
            return Response({"mfa_required": True, "methods": methods})

        services.complete_login(request, user, method="password", remember=remember)
        return Response({"mfa_required": False, "user": MeSerializer(user).data,
                         "mfa_enrollment_required": user.is_staff_role and not user.mfa_enabled})


class MfaVerifyView(APIView):
    """Second login step: TOTP or recovery code for the pending user."""

    permission_classes = [AllowAny]
    throttle_scope = "mfa"

    def post(self, request):
        user, remember = services.pending_mfa_user(request)
        if not user:
            return Response({"detail": "El intento de acceso venció. Inicia sesión de nuevo.", "code": "mfa_expired"}, status=401)
        method = request.data.get("method")
        code = str(request.data.get("code", ""))
        ok = False
        if method == "totp":
            ok = mfa.totp_verify(user, code)
        elif method == "recovery_code":
            ok = mfa.use_recovery_code(user, code)
            if ok:
                send_email("security_alert", user.email, {"first_name": user.first_name, "event": "Se usó un código de recuperación para iniciar sesión", "when": timezone.now().isoformat()}, user=user)
        if not ok:
            services.register_failure(user.email)
            audit("auth.mfa_failed", request=request, actor=user, resource=user, result="failure", changes={"method": method})
            return Response({"detail": "Código de verificación incorrecto.", "code": "invalid_mfa_code"}, status=401)
        services.complete_login(request, user, method=f"password+{method}", remember=remember)
        return Response({"user": MeSerializer(user).data})


class MfaWebAuthnBeginView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "mfa"

    def post(self, request):
        user, _ = services.pending_mfa_user(request)
        if not user:
            return Response({"detail": "El intento de acceso venció. Inicia sesión de nuevo.", "code": "mfa_expired"}, status=401)
        ref = secrets.token_urlsafe(16)
        request.session["webauthn_ref"] = ref
        return Response(mfa.authentication_begin(ref, user=user))


class MfaWebAuthnCompleteView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "mfa"

    def post(self, request):
        user, remember = services.pending_mfa_user(request)
        if not user:
            return Response({"detail": "El intento de acceso venció. Inicia sesión de nuevo.", "code": "mfa_expired"}, status=401)
        try:
            mfa.authentication_complete(request.session.pop("webauthn_ref", ""), request.data.get("credential") or {}, user=user)
        except Exception:
            audit("auth.webauthn_failed", request=request, actor=user, resource=user, result="failure")
            return Response({"detail": "La verificación con la llave de seguridad falló.", "code": "webauthn_failed"}, status=401)
        services.complete_login(request, user, method="password+webauthn", remember=remember)
        return Response({"user": MeSerializer(user).data})


class PasskeyBeginView(APIView):
    """Passwordless sign-in with a discoverable passkey."""

    permission_classes = [AllowAny]
    throttle_scope = "login"

    def post(self, request):
        ref = secrets.token_urlsafe(16)
        request.session["webauthn_ref"] = ref
        return Response(mfa.authentication_begin(ref))


class PasskeyCompleteView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "login"

    def post(self, request):
        portal = request.data.get("portal", "customer")
        try:
            cred = mfa.authentication_complete(request.session.pop("webauthn_ref", ""), request.data.get("credential") or {}, require_uv=True)
        except Exception:
            audit("auth.passkey_failed", request=request, result="failure")
            return Response({"detail": "El acceso con llave falló.", "code": "webauthn_failed"}, status=401)
        user = cred.user
        if not user.is_active or user.blocked_at or (portal == "admin") != user.is_staff_role or not user.email_verified:
            return Response({"detail": "El acceso con llave falló.", "code": "webauthn_failed"}, status=401)
        services.complete_login(request, user, method="passkey", remember=bool(request.data.get("remember_me")))
        return Response({"user": MeSerializer(user).data})


class LogoutView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        if request.user.is_authenticated:
            services.end_session(request)
        return Response(status=204)


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response({**MeSerializer(request.user).data,
                         "mfa_enrollment_required": request.user.is_staff_role and not request.user.mfa_enabled})


class ForgotPasswordView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "password_reset"

    def post(self, request):
        email = (request.data.get("email") or "").strip().lower()
        user = User.objects.filter(email__iexact=email, is_active=True, blocked_at__isnull=True).first()
        if user:
            token = OneTimeToken.issue(user, "password_reset")
            path = "/admin/reset-password" if user.is_staff_role else "/reset-password"
            send_email("password_reset", user.email, {"first_name": user.first_name, "link": _frontend_link(path, token)}, user=user)
            audit("auth.password_reset_requested", request=request, actor=user, resource=user)
        return Response({"detail": GENERIC_EMAIL_SENT})


class ResetPasswordView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "password_reset"

    def post(self, request):
        s = PasswordResetSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        from django.contrib.auth.password_validation import validate_password

        raw = s.validated_data["token"]
        pending = OneTimeToken.objects.select_related("user").filter(token_hash=OneTimeToken.hash(raw), purpose="password_reset").first()
        if pending:
            validate_password(s.validated_data["password"], pending.user)  # validate before burning the token
        token = OneTimeToken.consume(raw, "password_reset")
        if not token:
            raise ValidationError({"token": ["El enlace para cambiar la contraseña no es válido o ya venció."]})
        user = token.user
        user.set_password(s.validated_data["password"])
        user.password_changed_at = timezone.now()
        user.save(update_fields=["password", "password_changed_at", "updated_at"])
        services.revoke_sessions(user)  # policy: a reset signs out every device
        services.clear_failures(user.email)
        # NOTE: MFA stays enabled — a password reset never bypasses the second factor.
        send_email("password_changed", user.email, {"first_name": user.first_name, "when": timezone.now().isoformat()}, user=user)
        audit("auth.password_reset", request=request, actor=user, resource=user)
        return Response({"detail": "Tu contraseña se cambió. Inicia sesión."})


class ChangePasswordView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        s = PasswordChangeSerializer(data=request.data, context={"request": request})
        s.is_valid(raise_exception=True)
        user = request.user
        user.set_password(s.validated_data["new_password"])
        user.password_changed_at = timezone.now()
        user.save(update_fields=["password", "password_changed_at", "updated_at"])
        # keep this session (rotated), sign out the others
        old_key = request.session.session_key
        from django.contrib.auth import update_session_auth_hash

        update_session_auth_hash(request, user)
        UserSession.objects.filter(session_key=old_key).update(session_key=request.session.session_key)
        services.revoke_sessions(user, except_key=request.session.session_key)
        services.mark_recent_auth(request)
        send_email("password_changed", user.email, {"first_name": user.first_name, "when": timezone.now().isoformat()}, user=user)
        audit("auth.password_changed", request=request, resource=user)
        return Response({"detail": "Contraseña actualizada. Se cerraron las otras sesiones."})


class ReauthView(APIView):
    """Confirms identity for sensitive operations (password, TOTP or recovery code)."""

    permission_classes = [IsAuthenticated]
    throttle_scope = "mfa"

    def post(self, request):
        user = request.user
        ok = False
        if request.data.get("password"):
            ok = user.check_password(request.data["password"])
        elif request.data.get("totp"):
            ok = mfa.totp_verify(user, str(request.data["totp"]))
        if not ok:
            audit("auth.reauth_failed", request=request, resource=user, result="failure")
            return Response({"detail": "La verificación falló.", "code": "reauth_failed"}, status=400)
        services.mark_recent_auth(request)
        return Response({"detail": "Verificado."})


class AcceptInviteView(APIView):
    """Administrator invitation: set the initial password (MFA enrolment follows at first login)."""

    permission_classes = [AllowAny]
    throttle_scope = "password_reset"

    def post(self, request):
        s = PasswordResetSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        from django.contrib.auth.password_validation import validate_password

        raw = s.validated_data["token"]
        pending = OneTimeToken.objects.select_related("user").filter(token_hash=OneTimeToken.hash(raw), purpose="admin_invite").first()
        if pending:
            validate_password(s.validated_data["password"], pending.user)
        token = OneTimeToken.consume(raw, "admin_invite")
        if not token:
            raise ValidationError({"token": ["La invitación no es válida o ya venció."]})
        user = token.user
        user.set_password(s.validated_data["password"])
        user.email_verified = True
        user.password_changed_at = timezone.now()
        user.save(update_fields=["password", "email_verified", "password_changed_at", "updated_at"])
        audit("admin.invite_accepted", request=request, actor=user, resource=user)
        return Response({"detail": "Contraseña creada. Inicia sesión para terminar de configurar MFA."})


# ─── Self-service profile ────────────────────────────────────────────────────


class ProfileView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(ProfileSerializer(request.user).data)

    def patch(self, request):
        s = ProfileSerializer(request.user, data=request.data, partial=True)
        s.is_valid(raise_exception=True)
        s.save()
        audit("account.profile_updated", request=request, resource=request.user, changes={"fields": sorted(s.validated_data)})
        return Response(ProfileSerializer(request.user).data)


class AvatarView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        s = AvatarSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        model = AdminProfile if request.user.is_staff_role else CustomerProfile
        profile, _ = model.objects.get_or_create(user=request.user)
        if profile.avatar:
            profile.avatar.delete(save=False)
        profile.avatar.save(s.validated_data["avatar"].name, s.validated_data["avatar"], save=True)
        return Response({"avatar_url": profile.avatar.url})

    def delete(self, request):
        model = AdminProfile if request.user.is_staff_role else CustomerProfile
        profile, _ = model.objects.get_or_create(user=request.user)
        if profile.avatar:
            profile.avatar.delete(save=True)
        return Response(status=204)


class EmailChangeRequestView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_scope = "email_verify"

    def post(self, request):
        s = EmailChangeSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        user = request.user
        if not user.check_password(s.validated_data["password"]):
            raise ValidationError({"password": ["La contraseña es incorrecta."]})
        new_email = s.validated_data["new_email"].strip().lower()
        if not User.objects.filter(email__iexact=new_email).exists():
            token = OneTimeToken.issue(user, "email_change", {"new_email": new_email})
            send_email("email_change", new_email, {"first_name": user.first_name, "link": _frontend_link("/verify-email", token) + "&type=email_change"}, user=user)
            send_email("security_alert", user.email, {"first_name": user.first_name, "event": "Se pidió un cambio de correo", "when": timezone.now().isoformat()}, user=user)
        audit("account.email_change_requested", request=request, resource=user)
        return Response({"detail": "Revisa el correo nuevo para confirmar el cambio."})


class EmailChangeConfirmView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "email_verify"

    def post(self, request):
        token = OneTimeToken.consume(request.data.get("token", ""), "email_change")
        if not token:
            raise ValidationError({"token": ["El enlace de confirmación no es válido o ya venció."]})
        user, new_email = token.user, token.payload.get("new_email", "")
        if User.objects.filter(email__iexact=new_email).exclude(pk=user.pk).exists():
            raise ValidationError({"token": ["Ese correo ya no está disponible."]})
        old = user.email
        user.email = new_email
        user.email_verified = True
        user.save(update_fields=["email", "email_verified", "updated_at"])
        send_email("security_alert", old, {"first_name": user.first_name, "event": f"El correo de tu cuenta se cambió a {new_email}", "when": timezone.now().isoformat()}, user=user)
        audit("account.email_changed", request=request, actor=user, resource=user)
        return Response({"detail": "Tu correo electrónico se actualizó."})


class AddressListCreateView(generics.ListCreateAPIView):
    serializer_class = AddressSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = None

    def get_queryset(self):
        return Address.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        with transaction.atomic():
            if serializer.validated_data.get("is_default"):
                Address.objects.filter(user=self.request.user, kind=serializer.validated_data["kind"]).update(is_default=False)
            serializer.save(user=self.request.user)


class AddressDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = AddressSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Address.objects.filter(user=self.request.user)  # ownership enforced (no IDOR)

    def perform_update(self, serializer):
        with transaction.atomic():
            if serializer.validated_data.get("is_default"):
                kind = serializer.validated_data.get("kind", serializer.instance.kind)
                Address.objects.filter(user=self.request.user, kind=kind).exclude(pk=serializer.instance.pk).update(is_default=False)
            serializer.save()


class SessionListView(generics.ListAPIView):
    serializer_class = UserSessionSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = None

    def get_queryset(self):
        return UserSession.objects.filter(user=self.request.user, revoked_at__isnull=True, expires_at__gt=timezone.now())


class SessionRevokeView(APIView):
    permission_classes = [IsAuthenticated]

    def delete(self, request, public_id):
        record = UserSession.objects.filter(user=request.user, public_id=public_id, revoked_at__isnull=True).first()
        if not record:
            return Response(status=404)
        from django.contrib.sessions.models import Session

        Session.objects.filter(session_key=record.session_key).delete()
        record.revoked_at = timezone.now()
        record.save(update_fields=["revoked_at"])
        audit("auth.session_revoked", request=request, resource=request.user, changes={"session": str(public_id)})
        return Response(status=204)


class SessionRevokeOthersView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        n = services.revoke_sessions(request.user, except_key=request.session.session_key)
        audit("auth.sessions_revoked", request=request, resource=request.user, changes={"count": n})
        return Response({"revoked": n})


class SecurityHistoryView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        rows = AuditLog.objects.filter(actor=request.user, action__regex=r"^(auth|security|account)\.").values(
            "timestamp", "action", "result", "ip_address", "user_agent"
        )[:50]
        return Response(list(rows))
