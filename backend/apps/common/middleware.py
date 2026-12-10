import re
import uuid

from django.conf import settings
from django.http import Http404

from .context import correlation_id_var

_SAFE_ID = re.compile(r"^[A-Za-z0-9\-]{8,64}$")


class CorrelationIdMiddleware:
    """Assigns every request an id (X-Request-ID) used in logs and audit entries."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        incoming = request.META.get("HTTP_X_REQUEST_ID", "")
        cid = incoming if _SAFE_ID.match(incoming) else uuid.uuid4().hex
        request.correlation_id = cid
        token = correlation_id_var.set(cid)
        try:
            response = self.get_response(request)
        finally:
            correlation_id_var.reset(token)
        response["X-Request-ID"] = cid
        return response


class SecurityHeadersMiddleware:
    """Strict CSP and permissions policy for API responses (the API never serves HTML to browsers)."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        admin_path = "/" + settings.DJANGO_ADMIN_PATH.lstrip("/")
        if not request.path.startswith(admin_path) and not request.path.startswith("/api/docs"):
            response.setdefault("Content-Security-Policy", settings.API_CONTENT_SECURITY_POLICY)
        response.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=(), payment=(self)")
        response.setdefault("Cross-Origin-Resource-Policy", "same-site")
        if request.path.startswith("/api/"):
            response.setdefault("Cache-Control", "no-store")
        return response


class DjangoAdminGuardMiddleware:
    """Hide Django's built-in admin unless explicitly enabled; only superusers may see it."""

    def __init__(self, get_response):
        self.get_response = get_response
        self.prefix = "/" + settings.DJANGO_ADMIN_PATH.lstrip("/")

    def __call__(self, request):
        if request.path.startswith(self.prefix):
            if not settings.DJANGO_ADMIN_ENABLED:
                raise Http404
            user = getattr(request, "user", None)
            on_login_page = request.path.rstrip("/").endswith("/login")
            if not on_login_page and not (user and user.is_authenticated and user.is_superuser):
                raise Http404
        return self.get_response(request)
