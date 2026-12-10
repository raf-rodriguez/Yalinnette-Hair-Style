import hashlib
import secrets
import uuid

from django.conf import settings
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models
from django.db.models.functions import Lower
from django.utils import timezone

from apps.common.models import TimeStampedModel
from apps.common.permissions import Roles


class UserManager(BaseUserManager):
    use_in_migrations = True

    def _create(self, email, password, **extra):
        if not email:
            raise ValueError("El correo es obligatorio")
        email = self.normalize_email(email).lower()
        user = self.model(email=email, **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra):
        extra.setdefault("role", Roles.CUSTOMER)
        extra["is_staff"] = False
        extra["is_superuser"] = False
        return self._create(email, password, **extra)

    def create_superuser(self, email, password=None, **extra):
        extra.update(role=Roles.SUPER_ADMIN, is_staff=True, is_superuser=True, email_verified=True)
        return self._create(email, password, **extra)


class User(AbstractBaseUser, PermissionsMixin, TimeStampedModel):
    ROLE_CHOICES = [(Roles.CUSTOMER, "Clienta"), (Roles.ADMIN, "Admin"), (Roles.SUPER_ADMIN, "Super admin")]

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    email = models.EmailField(max_length=254, unique=True)  # stored lower-cased; CI constraint below
    first_name = models.CharField(max_length=80)
    last_name = models.CharField(max_length=80)
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default=Roles.CUSTOMER, db_index=True)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)  # Django admin site access only
    email_verified = models.BooleanField(default=False)
    blocked_at = models.DateTimeField(null=True, blank=True)
    blocked_reason = models.CharField(max_length=255, blank=True)
    terms_accepted_at = models.DateTimeField(null=True, blank=True)
    password_changed_at = models.DateTimeField(null=True, blank=True)
    last_login_ip = models.GenericIPAddressField(null=True, blank=True)

    objects = UserManager()

    USERNAME_FIELD = "email"
    EMAIL_FIELD = "email"
    REQUIRED_FIELDS = ["first_name", "last_name"]

    class Meta:
        constraints = [
            models.UniqueConstraint(Lower("email"), name="user_email_ci_unique"),
            models.CheckConstraint(
                condition=models.Q(role__in=[Roles.CUSTOMER, Roles.ADMIN, Roles.SUPER_ADMIN]), name="user_role_valid"
            ),
        ]

    def __str__(self):
        return self.email

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}".strip()

    @property
    def is_staff_role(self) -> bool:
        return self.role in Roles.STAFF

    @property
    def mfa_enabled(self) -> bool:
        return self.totp_devices.filter(confirmed=True).exists() or self.webauthn_credentials.filter(revoked_at__isnull=True).exists()


def avatar_upload_to(instance, filename):
    return f"avatars/{uuid.uuid4().hex}.webp"


class CustomerProfile(TimeStampedModel):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="customer_profile")
    phone_primary = models.CharField(max_length=20, blank=True)
    phone_secondary = models.CharField(max_length=20, blank=True)
    avatar = models.ImageField(upload_to=avatar_upload_to, blank=True)
    stripe_customer_id = models.CharField(max_length=64, blank=True, db_index=True)
    default_payment_method_id = models.CharField(max_length=64, blank=True)
    marketing_opt_in = models.BooleanField(default=False)


class AdminProfile(TimeStampedModel):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="admin_profile")
    phone = models.CharField(max_length=20, blank=True)
    avatar = models.ImageField(upload_to=avatar_upload_to, blank=True)
    title = models.CharField(max_length=80, blank=True)


class Address(TimeStampedModel):
    KIND_CHOICES = [("postal", "Postal"), ("physical", "Física"), ("shipping", "Envío")]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="addresses")
    kind = models.CharField(max_length=12, choices=KIND_CHOICES)
    label = models.CharField(max_length=60, blank=True)
    recipient_name = models.CharField(max_length=160, blank=True)
    line1 = models.CharField(max_length=160)
    line2 = models.CharField(max_length=160, blank=True)
    urbanization = models.CharField(max_length=120, blank=True)  # Puerto Rico "URB"
    city = models.CharField(max_length=80)
    state = models.CharField(max_length=40, default="PR")
    postal_code = models.CharField(max_length=10)
    country = models.CharField(max_length=2, default="US")
    phone = models.CharField(max_length=20, blank=True)
    is_default = models.BooleanField(default=False)

    class Meta:
        ordering = ["-is_default", "-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "kind"], condition=models.Q(is_default=True), name="one_default_address_per_kind"
            )
        ]


class OneTimeToken(models.Model):
    """Single-use, expiring token (email verification, password reset, email change, admin invite).
    Only a SHA-256 hash is stored."""

    PURPOSES = [(p, p) for p in ("verify_email", "password_reset", "email_change", "admin_invite")]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="one_time_tokens")
    purpose = models.CharField(max_length=20, choices=PURPOSES)
    token_hash = models.CharField(max_length=64, unique=True)
    payload = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [models.Index(fields=["user", "purpose"])]

    @staticmethod
    def hash(raw: str) -> str:
        return hashlib.sha256(raw.encode()).hexdigest()

    @classmethod
    def issue(cls, user, purpose: str, payload=None) -> str:
        cls.objects.filter(user=user, purpose=purpose, used_at__isnull=True).update(used_at=timezone.now())
        raw = secrets.token_urlsafe(32)
        cls.objects.create(
            user=user,
            purpose=purpose,
            token_hash=cls.hash(raw),
            payload=payload or {},
            expires_at=timezone.now() + settings.ONE_TIME_TOKEN_TTL[purpose],
        )
        return raw

    @classmethod
    def consume(cls, raw: str, purpose: str):
        """Atomically mark a valid token as used and return it, or None."""
        now = timezone.now()
        token = cls.objects.select_related("user").filter(token_hash=cls.hash(raw or ""), purpose=purpose).first()
        if not token or token.used_at or token.expires_at <= now:
            return None
        updated = cls.objects.filter(pk=token.pk, used_at__isnull=True).update(used_at=now)
        return token if updated else None


class UserSession(models.Model):
    """Server-side registry of a user's active sessions (for listing and remote revocation)."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="sessions")
    session_key = models.CharField(max_length=40, unique=True)
    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=400, blank=True)
    auth_method = models.CharField(max_length=30, default="password")
    created_at = models.DateTimeField(auto_now_add=True)
    last_seen_at = models.DateTimeField(default=timezone.now)
    expires_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-last_seen_at"]
