import logging

from apps.common.context import correlation_id_var
from apps.common.request import client_ip, user_agent

from .models import AuditLog

logger = logging.getLogger("audit")

SENSITIVE_KEYS = {"password", "secret", "token", "code", "cvv", "card", "hash", "otp", "key"}


def _scrub(data):
    if isinstance(data, dict):
        return {k: ("[redacted]" if any(s in k.lower() for s in SENSITIVE_KEYS) else _scrub(v)) for k, v in data.items()}
    if isinstance(data, list):
        return [_scrub(v) for v in data]
    if hasattr(data, "isoformat"):
        return data.isoformat()
    if data is None or isinstance(data, (str, int, float, bool)):
        return data
    return str(data)


def audit(action, *, request=None, actor=None, resource=None, resource_type="", resource_id="", result="success", changes=None):
    if actor is None and request is not None and getattr(request, "user", None) and request.user.is_authenticated:
        actor = request.user
    if resource is not None:
        resource_type = resource_type or resource._meta.label_lower
        resource_id = resource_id or str(getattr(resource, "public_id", None) or resource.pk)
    entry = AuditLog.objects.create(
        actor=actor if (actor and actor.pk) else None,
        actor_email=getattr(actor, "email", "") or "",
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id or ""),
        result=result,
        ip_address=client_ip(request) if request else None,
        user_agent=user_agent(request) if request else "",
        correlation_id=getattr(request, "correlation_id", None) or correlation_id_var.get(),
        changes=_scrub(changes or {}),
    )
    logger.info("audit action=%s result=%s resource=%s:%s", action, result, resource_type, resource_id)
    return entry


def diff(instance, data: dict, fields) -> dict:
    """Old/new values for the given fields (for audit 'changes')."""
    out = {}
    for f in fields:
        if f in data:
            old = getattr(instance, f, None)
            new = data[f]
            if str(old) != str(new):
                out[f] = {"from": old, "to": new}
    return out
