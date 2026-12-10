"""MFA primitives built on maintained libraries (pyotp, py_webauthn, argon2). No custom cryptography."""
import base64
import io
import json
import secrets

import pyotp
import qrcode
import qrcode.image.svg
from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from django.core.cache import cache
from django.db import transaction
from django.utils import timezone
from webauthn import (
    generate_authentication_options,
    generate_registration_options,
    options_to_json,
    verify_authentication_response,
    verify_registration_response,
)
from webauthn.helpers import base64url_to_bytes, bytes_to_base64url
from webauthn.helpers.structs import (
    AuthenticatorSelectionCriteria,
    PublicKeyCredentialDescriptor,
    ResidentKeyRequirement,
    UserVerificationRequirement,
)

from apps.common import crypto

from .models import MFACredential, RecoveryCode, WebAuthnCredential, WebAuthnUserHandle

# ─── TOTP ────────────────────────────────────────────────────────────────────


def totp_begin(user) -> dict:
    MFACredential.objects.filter(user=user, confirmed=False).delete()
    secret = pyotp.random_base32()
    MFACredential.objects.create(user=user, secret_encrypted=crypto.encrypt(secret))
    uri = pyotp.TOTP(secret).provisioning_uri(name=user.email, issuer_name=settings.TOTP_ISSUER)
    img = qrcode.make(uri, image_factory=qrcode.image.svg.SvgPathImage, box_size=8)
    buf = io.BytesIO()
    img.save(buf)
    return {
        "secret": secret,
        "otpauth_uri": uri,
        "qr_svg_data_uri": "data:image/svg+xml;base64," + base64.b64encode(buf.getvalue()).decode(),
    }


def _verify_device(device: MFACredential, code: str) -> bool:
    code = (code or "").replace(" ", "")
    if not code.isdigit() or len(code) != 6:
        return False
    totp = pyotp.TOTP(crypto.decrypt(device.secret_encrypted))
    now = timezone.now().timestamp()
    for offset in (-1, 0, 1):  # ±30 s clock drift
        step = int(now // 30) + offset
        if step <= device.last_used_step:
            continue  # replay protection: a code can be used once
        if secrets.compare_digest(totp.at(step * 30), code):
            updated = MFACredential.objects.filter(pk=device.pk, last_used_step__lt=step).update(last_used_step=step)
            return bool(updated)
    return False


def totp_confirm(user, code: str) -> bool:
    device = MFACredential.objects.filter(user=user, confirmed=False).order_by("-created_at").first()
    if not device or not _verify_device(device, code):
        return False
    with transaction.atomic():
        MFACredential.objects.filter(user=user, confirmed=True).delete()
        device.confirmed = True
        device.save(update_fields=["confirmed", "updated_at"])
    return True


def totp_verify(user, code: str) -> bool:
    device = MFACredential.objects.filter(user=user, confirmed=True).first()
    return bool(device and _verify_device(device, code))


def has_totp(user) -> bool:
    return MFACredential.objects.filter(user=user, confirmed=True).exists()


# ─── Recovery codes ──────────────────────────────────────────────────────────


def generate_recovery_codes(user, count: int = 10) -> list[str]:
    codes = ["-".join(secrets.token_hex(3) for _ in range(2)).upper() for _ in range(count)]
    with transaction.atomic():
        RecoveryCode.objects.filter(user=user).delete()
        RecoveryCode.objects.bulk_create([RecoveryCode(user=user, code_hash=make_password(c)) for c in codes])
    return codes


def use_recovery_code(user, code: str) -> bool:
    code = (code or "").strip().upper()
    for rc in RecoveryCode.objects.filter(user=user, used_at__isnull=True):
        if check_password(code, rc.code_hash):
            return bool(RecoveryCode.objects.filter(pk=rc.pk, used_at__isnull=True).update(used_at=timezone.now()))
    return False


def remaining_recovery_codes(user) -> int:
    return RecoveryCode.objects.filter(user=user, used_at__isnull=True).count()


# ─── WebAuthn / FIDO2 / passkeys ─────────────────────────────────────────────


def _challenge_key(kind: str, ref: str) -> str:
    return f"webauthn:{kind}:{ref}"


def _store_challenge(kind: str, ref: str, challenge: bytes):
    cache.set(_challenge_key(kind, ref), bytes_to_base64url(challenge), settings.WEBAUTHN_CHALLENGE_TTL_SECONDS)


def _pop_challenge(kind: str, ref: str) -> bytes | None:
    key = _challenge_key(kind, ref)
    value = cache.get(key)
    cache.delete(key)  # single use: prevents replay
    return base64url_to_bytes(value) if value else None


def _user_handle(user) -> bytes:
    obj, _ = WebAuthnUserHandle.objects.get_or_create(user=user, defaults={"handle": bytes_to_base64url(secrets.token_bytes(32))})
    return base64url_to_bytes(obj.handle)


def registration_begin(user, session_ref: str) -> dict:
    existing = [
        PublicKeyCredentialDescriptor(id=base64url_to_bytes(c.credential_id))
        for c in user.webauthn_credentials.filter(revoked_at__isnull=True)
    ]
    options = generate_registration_options(
        rp_id=settings.WEBAUTHN_RP_ID,
        rp_name=settings.WEBAUTHN_RP_NAME,
        user_id=_user_handle(user),
        user_name=user.email,
        user_display_name=user.full_name or user.email,
        exclude_credentials=existing,
        authenticator_selection=AuthenticatorSelectionCriteria(
            resident_key=ResidentKeyRequirement.PREFERRED,
            user_verification=UserVerificationRequirement.PREFERRED,
        ),
    )
    _store_challenge("reg", session_ref, options.challenge)
    return json.loads(options_to_json(options))


def registration_complete(user, session_ref: str, credential: dict, name: str) -> WebAuthnCredential:
    challenge = _pop_challenge("reg", session_ref)
    if not challenge:
        raise ValueError("El registro venció. Inténtalo de nuevo.")
    verified = verify_registration_response(
        credential=credential,
        expected_challenge=challenge,
        expected_rp_id=settings.WEBAUTHN_RP_ID,
        expected_origin=settings.WEBAUTHN_ORIGINS,
    )
    transports = (credential.get("response") or {}).get("transports") or []
    return WebAuthnCredential.objects.create(
        user=user,
        name=(name or "Llave de seguridad")[:60],
        credential_id=bytes_to_base64url(verified.credential_id),
        public_key=verified.credential_public_key,
        sign_count=verified.sign_count,
        transports=[t for t in transports if isinstance(t, str)][:6],
        aaguid=str(verified.aaguid),
        device_type=str(getattr(verified.credential_device_type, "value", verified.credential_device_type)),
        backed_up=bool(verified.credential_backed_up),
    )


def authentication_begin(session_ref: str, user=None) -> dict:
    allow = None
    if user is not None:
        allow = [
            PublicKeyCredentialDescriptor(id=base64url_to_bytes(c.credential_id))
            for c in user.webauthn_credentials.filter(revoked_at__isnull=True)
        ]
    options = generate_authentication_options(
        rp_id=settings.WEBAUTHN_RP_ID,
        allow_credentials=allow,
        user_verification=UserVerificationRequirement.PREFERRED,
    )
    _store_challenge("auth", session_ref, options.challenge)
    return json.loads(options_to_json(options))


def authentication_complete(session_ref: str, credential: dict, *, user=None, require_uv: bool = False):
    """Returns the matching active credential (and its user) or raises ValueError."""
    challenge = _pop_challenge("auth", session_ref)
    if not challenge:
        raise ValueError("La autenticación venció. Inténtalo de nuevo.")
    cred_id = credential.get("id") or credential.get("rawId") or ""
    stored = WebAuthnCredential.objects.select_related("user").filter(credential_id=cred_id, revoked_at__isnull=True).first()
    if not stored or (user is not None and stored.user_id != user.pk):
        raise ValueError("Llave desconocida.")
    verified = verify_authentication_response(
        credential=credential,
        expected_challenge=challenge,
        expected_rp_id=settings.WEBAUTHN_RP_ID,
        expected_origin=settings.WEBAUTHN_ORIGINS,
        credential_public_key=bytes(stored.public_key),
        credential_current_sign_count=stored.sign_count,
        require_user_verification=require_uv,
    )
    WebAuthnCredential.objects.filter(pk=stored.pk).update(sign_count=verified.new_sign_count, last_used_at=timezone.now())
    return stored
