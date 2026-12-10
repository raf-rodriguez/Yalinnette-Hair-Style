import re

from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

from apps.common.images import process_image

from .models import Address, AdminProfile, CustomerProfile, User, UserSession

PHONE_RE = re.compile(r"^\+?1?[\s\-.]?\(?\d{3}\)?[\s\-.]?\d{3}[\s\-.]?\d{4}$")
ZIP_RE = re.compile(r"^\d{5}(-\d{4})?$")
PR_ZIP_PREFIXES = ("006", "007", "009")


def normalize_phone(value: str) -> str:
    if not value:
        return ""
    if not PHONE_RE.match(value.strip()):
        raise serializers.ValidationError("Escribe un teléfono +1 válido, por ejemplo 787-555-0123.")
    digits = re.sub(r"\D", "", value)[-10:]
    return f"+1 {digits[:3]}-{digits[3:6]}-{digits[6:]}"


class RegisterSerializer(serializers.Serializer):
    first_name = serializers.CharField(max_length=80)
    last_name = serializers.CharField(max_length=80)
    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(write_only=True, trim_whitespace=False)
    password_confirm = serializers.CharField(write_only=True, trim_whitespace=False)
    accept_terms = serializers.BooleanField()
    website = serializers.CharField(required=False, allow_blank=True)  # honeypot: must stay empty

    def validate_accept_terms(self, value):
        if not value:
            raise serializers.ValidationError("Debes aceptar los términos y la política de privacidad.")
        return value

    def validate(self, attrs):
        if attrs.get("website"):
            raise serializers.ValidationError({"non_field_errors": ["No se pudo completar el registro."]})
        if attrs["password"] != attrs["password_confirm"]:
            raise serializers.ValidationError({"password_confirm": ["Las contraseñas no coinciden."]})
        probe = User(email=attrs["email"], first_name=attrs["first_name"], last_name=attrs["last_name"])
        validate_password(attrs["password"], probe)
        attrs["email"] = attrs["email"].strip().lower()
        return attrs


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(trim_whitespace=False, max_length=256)
    remember_me = serializers.BooleanField(default=False)
    portal = serializers.ChoiceField(choices=["customer", "admin"], default="customer")


class PasswordResetSerializer(serializers.Serializer):
    token = serializers.CharField()
    password = serializers.CharField(trim_whitespace=False)
    password_confirm = serializers.CharField(trim_whitespace=False)

    def validate(self, attrs):
        if attrs["password"] != attrs["password_confirm"]:
            raise serializers.ValidationError({"password_confirm": ["Las contraseñas no coinciden."]})
        return attrs


class PasswordChangeSerializer(serializers.Serializer):
    current_password = serializers.CharField(trim_whitespace=False)
    new_password = serializers.CharField(trim_whitespace=False)
    new_password_confirm = serializers.CharField(trim_whitespace=False)

    def validate(self, attrs):
        user = self.context["request"].user
        if not user.check_password(attrs["current_password"]):
            raise serializers.ValidationError({"current_password": ["La contraseña actual es incorrecta."]})
        if attrs["new_password"] != attrs["new_password_confirm"]:
            raise serializers.ValidationError({"new_password_confirm": ["Las contraseñas no coinciden."]})
        validate_password(attrs["new_password"], user)
        return attrs


class MeSerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(source="public_id", read_only=True)
    mfa_enabled = serializers.BooleanField(read_only=True)
    avatar_url = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ["id", "email", "first_name", "last_name", "role", "email_verified", "mfa_enabled", "avatar_url", "created_at"]
        read_only_fields = fields

    def get_avatar_url(self, user):
        profile = getattr(user, "admin_profile", None) if user.is_staff_role else getattr(user, "customer_profile", None)
        if profile and profile.avatar:
            return profile.avatar.url
        return None


class ProfileSerializer(serializers.Serializer):
    """Customer or admin self-service profile. Explicit fields only (no mass assignment of role/flags)."""

    first_name = serializers.CharField(max_length=80)
    last_name = serializers.CharField(max_length=80)
    email = serializers.EmailField(read_only=True)
    phone_primary = serializers.CharField(max_length=20, required=False, allow_blank=True)
    phone_secondary = serializers.CharField(max_length=20, required=False, allow_blank=True)

    def validate_phone_primary(self, v):
        return normalize_phone(v)

    def validate_phone_secondary(self, v):
        return normalize_phone(v)

    def to_representation(self, user):
        if user.is_staff_role:
            profile, _ = AdminProfile.objects.get_or_create(user=user)
            phone_primary, phone_secondary = profile.phone, ""
        else:
            profile, _ = CustomerProfile.objects.get_or_create(user=user)
            phone_primary, phone_secondary = profile.phone_primary, profile.phone_secondary
        return {
            "first_name": user.first_name,
            "last_name": user.last_name,
            "email": user.email,
            "phone_primary": phone_primary,
            "phone_secondary": phone_secondary,
            "avatar_url": profile.avatar.url if profile.avatar else None,
        }

    def update(self, user, data):
        user.first_name = data.get("first_name", user.first_name)
        user.last_name = data.get("last_name", user.last_name)
        user.save(update_fields=["first_name", "last_name", "updated_at"])
        if user.is_staff_role:
            profile, _ = AdminProfile.objects.get_or_create(user=user)
            if "phone_primary" in data:
                profile.phone = data["phone_primary"]
        else:
            profile, _ = CustomerProfile.objects.get_or_create(user=user)
            for f in ("phone_primary", "phone_secondary"):
                if f in data:
                    setattr(profile, f, data[f])
        profile.save()
        return user


class AvatarSerializer(serializers.Serializer):
    avatar = serializers.ImageField()

    def validate_avatar(self, f):
        return process_image(f, max_side=512)


class AddressSerializer(serializers.ModelSerializer):
    class Meta:
        model = Address
        fields = [
            "id", "kind", "label", "recipient_name", "line1", "line2", "urbanization",
            "city", "state", "postal_code", "country", "phone", "is_default",
        ]

    def validate_phone(self, v):
        return normalize_phone(v)

    def validate(self, attrs):
        country = attrs.get("country", getattr(self.instance, "country", "US")).upper()
        state = attrs.get("state", getattr(self.instance, "state", "PR")).upper()
        postal = attrs.get("postal_code", getattr(self.instance, "postal_code", ""))
        if country != "US":
            raise serializers.ValidationError({"country": ["Por ahora solo enviamos dentro de Estados Unidos y Puerto Rico."]})
        if not ZIP_RE.match(postal):
            raise serializers.ValidationError({"postal_code": ["Escribe un zip code de 5 dígitos."]})
        if state == "PR" and not postal.startswith(PR_ZIP_PREFIXES):
            raise serializers.ValidationError({"postal_code": ["Los zip codes de Puerto Rico comienzan con 006, 007 o 009."]})
        attrs["country"], attrs["state"] = country, state
        return attrs


class UserSessionSerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(source="public_id")
    current = serializers.SerializerMethodField()

    class Meta:
        model = UserSession
        fields = ["id", "ip_address", "user_agent", "auth_method", "created_at", "last_seen_at", "expires_at", "current"]

    def get_current(self, obj):
        return obj.session_key == self.context["request"].session.session_key


class EmailChangeSerializer(serializers.Serializer):
    new_email = serializers.EmailField()
    password = serializers.CharField(trim_whitespace=False)
