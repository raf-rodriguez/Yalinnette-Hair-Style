from datetime import timedelta

from django.contrib.auth import logout
from django.utils import timezone

from .models import UserSession


class UserSessionMiddleware:
    """Ends sessions that were revoked remotely and tracks last activity."""

    TOUCH_EVERY = timedelta(minutes=5)

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        key = request.session.session_key if hasattr(request, "session") else None
        if user is not None and user.is_authenticated and key:
            record = UserSession.objects.filter(session_key=key).only("id", "revoked_at", "last_seen_at").first()
            if record is None or record.revoked_at or not user.is_active or user.blocked_at:
                logout(request)
            elif timezone.now() - record.last_seen_at > self.TOUCH_EVERY:
                UserSession.objects.filter(pk=record.pk).update(last_seen_at=timezone.now())
        return self.get_response(request)
