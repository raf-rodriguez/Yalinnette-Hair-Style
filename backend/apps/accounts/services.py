"""Authentication flows: login (with MFA step-up), lockout, sessions."""
import time
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import login, logout
from django.contrib.sessions.models import Session
from django.core.cache import cache
from django.utils import timezone

from apps.audit.services import audit
from apps.common.request import client_ip, user_agent

from .models import UserSession

POLICY = settings.AUTH_SESSION_POLICY


def _lock_key(email: str) -> str:
    return f"auth:fail:{email.lower()}"


def is_locked(email: str) -> bool:
    return cache.get(_lock_key(email), 0) >= POLICY["lockout_threshold"]


def register_failure(email: str):
    key = _lock_key(email)
    cache.add(key, 0, POLICY["lockout_window_seconds"])
    try:
        cache.incr(key)
    except ValueError:
        cache.set(key, 1, POLICY["lockout_window_seconds"])


def clear_failures(email: str):
    cache.delete(_lock_key(email))


def start_mfa_challenge(request, user, remember: bool):
    # A new sign-in over an open session ends that session first. Otherwise the rotated key has no registry
    # entry, UserSessionMiddleware logs it out on the next request and the pending MFA step is lost.
    if request.user.is_authenticated:
        UserSession.objects.filter(session_key=request.session.session_key, revoked_at__isnull=True).update(revoked_at=timezone.now())
        logout(request)
    request.session.cycle_key()
    request.session["mfa_pending"] = {"user_id": user.pk, "remember": remember, "at": time.time()}


def pending_mfa_user(request):
    from .models import User

    data = request.session.get("mfa_pending")
    if not data or time.time() - data["at"] > POLICY["mfa_pending_seconds"]:
        request.session.pop("mfa_pending", None)
        return None, False
    return User.objects.filter(pk=data["user_id"], is_active=True, blocked_at__isnull=True).first(), data["remember"]


def complete_login(request, user, *, method: str, remember: bool = False):
    request.session.pop("mfa_pending", None)
    login(request, user, backend="django.contrib.auth.backends.ModelBackend")  # rotates session key
    if user.is_staff_role:
        seconds = POLICY["admin_max_seconds"]
    else:
        seconds = POLICY["customer_remember_seconds"] if remember else POLICY["customer_default_seconds"]
    request.session.set_expiry(seconds)
    request.session["auth_time"] = time.time()
    request.session["auth_method"] = method
    request.session.save()
    user.last_login_ip = client_ip(request)
    user.save(update_fields=["last_login_ip"])
    UserSession.objects.update_or_create(
        session_key=request.session.session_key,
        defaults={
            "user": user,
            "ip_address": client_ip(request),
            "user_agent": user_agent(request),
            "auth_method": method,
            "expires_at": timezone.now() + timedelta(seconds=seconds),
            "revoked_at": None,
        },
    )
    clear_failures(user.email)
    audit("auth.login", request=request, actor=user, resource=user, changes={"method": method})


def end_session(request):
    key = request.session.session_key
    user = request.user if request.user.is_authenticated else None
    if key:
        UserSession.objects.filter(session_key=key).update(revoked_at=timezone.now())
    logout(request)
    if user:
        audit("auth.logout", request=request, actor=user, resource=user)


def revoke_sessions(user, *, except_key: str | None = None) -> int:
    qs = UserSession.objects.filter(user=user, revoked_at__isnull=True)
    if except_key:
        qs = qs.exclude(session_key=except_key)
    keys = list(qs.values_list("session_key", flat=True))
    Session.objects.filter(session_key__in=keys).delete()
    return qs.update(revoked_at=timezone.now())


def mark_recent_auth(request):
    request.session["auth_time"] = time.time()
