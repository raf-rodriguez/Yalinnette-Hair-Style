import uuid

from django.conf import settings
from django.db import models

from apps.common.models import TimeStampedModel


class MFACredential(TimeStampedModel):
    """TOTP authenticator (Microsoft/Google Authenticator, etc.). The secret is encrypted at rest."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="totp_devices")
    name = models.CharField(max_length=60, default="App de autenticación")
    secret_encrypted = models.TextField()
    confirmed = models.BooleanField(default=False)
    last_used_step = models.BigIntegerField(default=0)  # replay protection

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user"], condition=models.Q(confirmed=True), name="one_confirmed_totp_per_user")
        ]


class RecoveryCode(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="recovery_codes")
    code_hash = models.CharField(max_length=255)  # Argon2 hash; plaintext shown once
    created_at = models.DateTimeField(auto_now_add=True)
    used_at = models.DateTimeField(null=True, blank=True)


class WebAuthnCredential(TimeStampedModel):
    """Passkey / FIDO2 security key / platform authenticator."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="webauthn_credentials")
    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    name = models.CharField(max_length=60)
    credential_id = models.CharField(max_length=512, unique=True)  # base64url
    public_key = models.BinaryField()
    sign_count = models.BigIntegerField(default=0)
    transports = models.JSONField(default=list, blank=True)
    aaguid = models.CharField(max_length=40, blank=True)
    device_type = models.CharField(max_length=20, blank=True)  # single_device / multi_device
    backed_up = models.BooleanField(default=False)
    last_used_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)


class WebAuthnUserHandle(models.Model):
    """Opaque, random user handle (never the email or DB id) sent to authenticators."""

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="webauthn_handle")
    handle = models.CharField(max_length=128, unique=True)
