"""RBAC permission classes. Deny by default: every view declares one of these."""
import time

from django.conf import settings
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import BasePermission


class Roles:
    CUSTOMER = "CUSTOMER"
    ADMIN = "ADMIN"
    SUPER_ADMIN = "SUPER_ADMIN"
    STAFF = {ADMIN, SUPER_ADMIN}


def _active(user) -> bool:
    return bool(user and user.is_authenticated and user.is_active)


class IsCustomer(BasePermission):
    message = "Se requiere una cuenta de clienta."

    def has_permission(self, request, view):
        return _active(request.user) and request.user.role == Roles.CUSTOMER


class IsStaffRoleMfaPending(BasePermission):
    """Staff user, MFA not necessarily enrolled yet (only for MFA enrolment endpoints)."""

    def has_permission(self, request, view):
        return _active(request.user) and request.user.role in Roles.STAFF


class IsStaffRole(BasePermission):
    """ADMIN or SUPER_ADMIN with MFA enrolled (MFA is mandatory for administrators)."""

    message = "Se requiere acceso de administrador con MFA."

    def has_permission(self, request, view):
        user = request.user
        if not (_active(user) and user.role in Roles.STAFF):
            return False
        if not user.mfa_enabled:
            raise PermissionDenied(detail="Los administradores deben activar MFA.", code="mfa_enrollment_required")
        return True


class IsSuperAdmin(IsStaffRole):
    message = "Se requiere acceso de super administrador."

    def has_permission(self, request, view):
        return super().has_permission(request, view) and request.user.role == Roles.SUPER_ADMIN


def require_recent_auth(request):
    """Sensitive operations need a password/MFA confirmation within the last few minutes."""
    window = settings.AUTH_SESSION_POLICY["recent_auth_seconds"]
    auth_time = request.session.get("auth_time", 0)
    if time.time() - auth_time > window:
        raise PermissionDenied(detail="Confirma tu identidad para continuar.", code="reauth_required")
