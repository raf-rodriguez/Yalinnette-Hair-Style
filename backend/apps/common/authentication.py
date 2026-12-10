from rest_framework.authentication import SessionAuthentication


class CsrfSessionAuthentication(SessionAuthentication):
    """Session cookie auth with CSRF enforced for unsafe methods (DRF default behaviour, made explicit)."""

    def authenticate_header(self, request):
        # Return 401 (not 403) for unauthenticated requests so the SPA can redirect to login.
        return 'Session realm="api"'


class AnonymousCsrfEnforcement(SessionAuthentication):
    """DRF only checks CSRF for authenticated sessions. This enforces it for anonymous unsafe requests too
    (login, registration, password reset), preventing login-CSRF. It never authenticates anyone."""

    def authenticate(self, request):
        if request.method not in ("GET", "HEAD", "OPTIONS", "TRACE"):
            self.enforce_csrf(request)
        return None
