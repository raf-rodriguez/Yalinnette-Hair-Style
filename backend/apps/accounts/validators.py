import hashlib
import logging
import re
import urllib.request

from django.conf import settings
from django.core.exceptions import ValidationError

logger = logging.getLogger(__name__)


class LengthValidator:
    def __init__(self, min_length=12, max_length=256):
        self.min_length, self.max_length = min_length, max_length

    def validate(self, password, user=None):
        if len(password) < self.min_length:
            raise ValidationError(f"La contraseña debe tener al menos {self.min_length} caracteres.", code="password_too_short")
        if len(password) > self.max_length:  # explicit error, never silent truncation
            raise ValidationError(f"La contraseña debe tener un máximo de {self.max_length} caracteres.", code="password_too_long")

    def get_help_text(self):
        return f"Al menos {self.min_length} caracteres."


class ComplexityValidator:
    RULES = [
        (r"[A-Z]", "una letra mayúscula"),
        (r"[a-z]", "una letra minúscula"),
        (r"\d", "un número"),
        (r"[^A-Za-z0-9]", "un carácter especial"),
    ]

    def validate(self, password, user=None):
        missing = [label for pattern, label in self.RULES if not re.search(pattern, password)]
        if missing:
            raise ValidationError("La contraseña debe incluir " + ", ".join(missing) + ".", code="password_complexity")

    def get_help_text(self):
        return "Usa mayúsculas, minúsculas, un número y un carácter especial."


class BreachedPasswordValidator:
    """Rejects passwords present in known breaches via HIBP k-anonymity (only 5 hex chars of the SHA-1 leave the server)."""

    URL = "https://api.pwnedpasswords.com/range/"

    def validate(self, password, user=None):
        if not settings.PASSWORD_BREACH_CHECK_ENABLED:
            return
        digest = hashlib.sha1(password.encode(), usedforsecurity=False).hexdigest().upper()
        prefix, suffix = digest[:5], digest[5:]
        try:
            req = urllib.request.Request(self.URL + prefix, headers={"Add-Padding": "true", "User-Agent": "yalinnette-beauty"})  # noqa: S310 - fixed https URL
            with urllib.request.urlopen(req, timeout=3) as resp:  # noqa: S310  # nosec B310 - fixed https URL
                body = resp.read().decode()
        except Exception:
            logger.warning("breached-password check unavailable; continuing with local validators")
            return
        for line in body.splitlines():
            h, _, count = line.partition(":")
            if h == suffix and int(count or 0) > 0:
                raise ValidationError("Esta contraseña apareció en una filtración de datos. Elige otra.", code="password_breached")

    def get_help_text(self):
        return "No puede aparecer en filtraciones de datos conocidas."


class CommonPatternValidator:
    """Rejects predictable variants of common passwords, e.g. 'Password123!' or 'Qwerty2024!',
    by checking the alphabetic stem against Django's list of 20,000 common passwords."""

    def __init__(self):
        from django.contrib.auth.password_validation import CommonPasswordValidator

        self.common = CommonPasswordValidator().passwords

    def validate(self, password, user=None):
        stem = re.sub(r"[^a-z]", "", password.lower())
        if len(stem) >= 4 and stem in self.common:
            raise ValidationError("Esta contraseña es muy predecible. Evita palabras comunes con números o símbolos añadidos.", code="password_common_pattern")

    def get_help_text(self):
        return "No puede ser una contraseña común con números o símbolos añadidos."
