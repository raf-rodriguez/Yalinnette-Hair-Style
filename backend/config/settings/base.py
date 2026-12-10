"""
Yalinnette Beauty Commerce — base settings shared by every environment.

Secrets and environment-specific values come from environment variables
(.env in development, AWS Secrets Manager / task env in production).
"""
from datetime import timedelta
from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent.parent

env = environ.Env()
environ.Env.read_env(BASE_DIR / ".env", overwrite=False)

# ─── Core ────────────────────────────────────────────────────────────────────
SECRET_KEY = env("DJANGO_SECRET_KEY")
DEBUG = False
ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS", default=[])

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "drf_spectacular",
    "storages",
    "apps.common",
    "apps.accounts",
    "apps.security",
    "apps.audit",
    "apps.commerce",
    "apps.catalog",
    "apps.inventory",
    "apps.cart",
    "apps.orders",
    "apps.payments",
    "apps.product_requests",
    "apps.expenses",
    "apps.reports",
    "apps.notifications",
]

MIDDLEWARE = [
    "apps.common.middleware.CorrelationIdMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "apps.common.middleware.SecurityHeadersMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "apps.accounts.middleware.UserSessionMiddleware",
    "apps.common.middleware.DjangoAdminGuardMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

# ─── Database (PostgreSQL only) ──────────────────────────────────────────────
DATABASES = {"default": env.db("DATABASE_URL")}
DATABASES["default"]["ATOMIC_REQUESTS"] = False
DATABASES["default"]["CONN_MAX_AGE"] = env.int("DB_CONN_MAX_AGE", default=60)
if not DATABASES["default"]["ENGINE"].endswith("postgresql"):
    raise RuntimeError("Yalinnette Beauty requires PostgreSQL (DATABASE_URL=postgres://...)")

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
AUTH_USER_MODEL = "accounts.User"

# ─── Passwords ───────────────────────────────────────────────────────────────
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",  # Argon2id
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
]
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "apps.accounts.validators.LengthValidator", "OPTIONS": {"min_length": 12, "max_length": 256}},
    {"NAME": "apps.accounts.validators.ComplexityValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "apps.accounts.validators.CommonPatternValidator"},
    {"NAME": "apps.accounts.validators.BreachedPasswordValidator"},
]
# k-anonymity lookup against Have I Been Pwned (only a 5-char SHA-1 prefix leaves the server).
PASSWORD_BREACH_CHECK_ENABLED = env.bool("PASSWORD_BREACH_CHECK_ENABLED", default=True)

# ─── Sessions & cookies (no auth tokens in browser storage) ─────────────────
SESSION_ENGINE = "django.contrib.sessions.backends.db"
SESSION_COOKIE_NAME = "yb_session"
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_SECURE = True
SESSION_COOKIE_AGE = 60 * 60 * 24 * 30  # upper bound for "Remember me"
SESSION_SAVE_EVERY_REQUEST = False
CSRF_COOKIE_NAME = "yb_csrftoken"
CSRF_COOKIE_HTTPONLY = False  # read by the SPA and echoed in X-CSRFToken
CSRF_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SECURE = True
CSRF_TRUSTED_ORIGINS = env.list("CSRF_TRUSTED_ORIGINS", default=[])

AUTH_SESSION_POLICY = {
    "customer_default_seconds": 60 * 60 * 12,
    "customer_remember_seconds": 60 * 60 * 24 * 30,
    "admin_max_seconds": 60 * 60 * 8,
    "recent_auth_seconds": 60 * 10,
    "mfa_pending_seconds": 60 * 5,
    "lockout_threshold": 10,
    "lockout_window_seconds": 60 * 15,
}

# ─── Security headers ────────────────────────────────────────────────────────
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"
SECURE_CROSS_ORIGIN_OPENER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"
API_CONTENT_SECURITY_POLICY = "default-src 'none'; frame-ancestors 'none'; base-uri 'none'"

# Django's own admin is off by default and, when enabled, only reachable by
# superusers on an unguessable path (see DjangoAdminGuardMiddleware).
DJANGO_ADMIN_ENABLED = env.bool("DJANGO_ADMIN_ENABLED", default=False)
DJANGO_ADMIN_PATH = env("DJANGO_ADMIN_PATH", default="internal-django-admin/")

# ─── i18n / time ─────────────────────────────────────────────────────────────
LANGUAGE_CODE = "es-pr"  # Spanish (Puerto Rico): framework and validation messages
# Business calendar = Puerto Rico. With USE_TZ the database still stores every timestamp in UTC;
# TIME_ZONE only decides what "today" means (timezone.localdate(), order numbers, daily stats, date.today()).
TIME_ZONE = "America/Puerto_Rico"
USE_I18N = True
USE_TZ = True
BUSINESS_TIME_ZONE = TIME_ZONE  # display / reporting
CURRENCY = "USD"

# ─── Static / media ──────────────────────────────────────────────────────────
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "var" / "media"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}
FILE_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024
DATA_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024
UPLOAD_LIMITS = {
    "image_max_bytes": 5 * 1024 * 1024,
    "image_max_pixels": 40_000_000,
    "document_max_bytes": 10 * 1024 * 1024,
}

# ─── Cache (rate limits, lockouts, WebAuthn challenges) ─────────────────────
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.db.DatabaseCache",
        "LOCATION": "yb_cache",
    }
}

# ─── DRF ─────────────────────────────────────────────────────────────────────
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "apps.common.authentication.CsrfSessionAuthentication",
        "apps.common.authentication.AnonymousCsrfEnforcement",
    ],
    "URL_FORMAT_OVERRIDE": None,  # '?format=' is used by report exports, not for renderer negotiation
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],  # deny by default
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": [
        "rest_framework.parsers.JSONParser",
        "rest_framework.parsers.MultiPartParser",
    ],
    "DEFAULT_PAGINATION_CLASS": "apps.common.pagination.StandardPagination",
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
        "rest_framework.throttling.ScopedRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "anon": "120/min",
        "user": "600/min",
        "login": "10/min",
        "register": "5/hour",
        "password_reset": "5/hour",  # nosec B105 - throttle scope
        "mfa": "10/min",
        "email_verify": "10/hour",
        "product_request": "30/hour",
        "export": "30/hour",
    },
    "EXCEPTION_HANDLER": "apps.common.exceptions.exception_handler",
    "NUM_PROXIES": env.int("NUM_PROXIES", default=0),
}

SPECTACULAR_SETTINGS = {
    "TITLE": "Yalinnette Beauty Commerce API",
    "DESCRIPTION": "Your Beauty. Your Essence. — REST API for the Customer and Administration portals.",
    "VERSION": "2.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "SERVE_PERMISSIONS": ["apps.common.permissions.IsStaffRole"],
}

# ─── Commerce / brand ────────────────────────────────────────────────────────
BRAND = {
    "name": "Yalinnette Beauty",
    "admin_name": "Yalinnette Beauty Admin",
    "slogan": "Your Beauty. Your Essence.",
    "domain": "yalinnettebeauty.com",
    "colors": {
        "champagne": "#F5E9E4",
        "nude": "#D8B4A6",
        "gold": "#A47E65",
        "brown": "#65483E",
        "dark": "#49342B",
        "cream": "#FAF7F4",
    },
}
FRONTEND_URL = env("FRONTEND_URL", default="http://localhost:3000")
RESERVATION_TTL_MINUTES = env.int("RESERVATION_TTL_MINUTES", default=30)
ONE_TIME_TOKEN_TTL = {
    "verify_email": timedelta(hours=24),
    "password_reset": timedelta(minutes=30),
    "email_change": timedelta(hours=24),
    "admin_invite": timedelta(hours=48),
}

# ─── Stripe ──────────────────────────────────────────────────────────────────
STRIPE_SECRET_KEY = env("STRIPE_SECRET_KEY", default="")
STRIPE_PUBLISHABLE_KEY = env("STRIPE_PUBLISHABLE_KEY", default="")
STRIPE_WEBHOOK_SECRET = env("STRIPE_WEBHOOK_SECRET", default="")
STRIPE_ALLOW_LIVE_MODE = env.bool("STRIPE_ALLOW_LIVE_MODE", default=False)

# ─── WebAuthn ────────────────────────────────────────────────────────────────
WEBAUTHN_RP_ID = env("WEBAUTHN_RP_ID", default="localhost")
WEBAUTHN_RP_NAME = "Yalinnette Beauty"
WEBAUTHN_ORIGINS = env.list("WEBAUTHN_ORIGINS", default=["http://localhost:3000"])
WEBAUTHN_CHALLENGE_TTL_SECONDS = 300
TOTP_ISSUER = "Yalinnette Beauty"

# ─── Email ───────────────────────────────────────────────────────────────────
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", default="Yalinnette Beauty <no-reply@yalinnettebeauty.com>")
EMAIL_MAX_ATTEMPTS = 3

# ─── Logging (no secrets, correlation ids) ───────────────────────────────────
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "filters": {"correlation": {"()": "apps.common.logging.CorrelationIdFilter"}},
    "formatters": {
        "plain": {"format": "%(asctime)s %(levelname)s [%(correlation_id)s] %(name)s: %(message)s"},
    },
    "handlers": {
        "console": {"class": "logging.StreamHandler", "formatter": "plain", "filters": ["correlation"]},
    },
    "root": {"handlers": ["console"], "level": "INFO"},
    "loggers": {"django.security": {"level": "WARNING"}},
}

# Fernet key (urlsafe base64, 32 bytes) for encrypting TOTP secrets at rest.
FIELD_ENCRYPTION_KEY = env("FIELD_ENCRYPTION_KEY")
