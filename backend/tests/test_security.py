"""Authorization (RBAC, IDOR/BOLA), CSRF, XSS, headers, audit immutability, secrets."""
import re
import subprocess
from pathlib import Path

import pytest
from django.urls import get_resolver
from rest_framework.test import APIClient

from apps.audit.models import AuditLog
from apps.orders.models import Order

from .conftest import STRONG, login_as

pytestmark = pytest.mark.django_db

ADMIN_ENDPOINTS = [
    ("get", "/api/admin/dashboard/"), ("get", "/api/admin/products/"), ("post", "/api/admin/products/"),
    ("get", "/api/admin/categories/"), ("get", "/api/admin/inventory/"), ("get", "/api/admin/inventory/movements/"),
    ("get", "/api/admin/orders/"), ("get", "/api/admin/requests/"), ("get", "/api/admin/expenses/"),
    ("get", "/api/admin/reports/"), ("get", "/api/admin/reports/sales/"), ("get", "/api/admin/customers/"),
    ("get", "/api/admin/settings/"), ("get", "/api/admin/users/"), ("get", "/api/admin/audit/"),
    ("get", "/api/admin/reports/sales/export/?format=xlsx"), ("get", "/api/schema/"),
]
SUPER_ONLY = ["/api/admin/users/", "/api/admin/audit/"]


@pytest.mark.parametrize("method,url", ADMIN_ENDPOINTS)
def test_anonymous_denied_everywhere(api, method, url):
    assert getattr(api, method)(url).status_code in (401, 403)


@pytest.mark.parametrize("method,url", ADMIN_ENDPOINTS)
def test_customer_cannot_reach_admin_api(customer_client, method, url):
    assert getattr(customer_client, method)(url).status_code == 403


@pytest.mark.parametrize("url", SUPER_ONLY)
def test_admin_cannot_reach_super_admin_api(admin_client, super_client, url):
    assert admin_client.get(url).status_code == 403
    assert super_client.get(url).status_code == 200


def test_admin_cannot_use_customer_commerce(admin_client, product):
    assert admin_client.get("/api/cart/").status_code == 403
    assert admin_client.post("/api/checkout/", {"delivery_method": "pickup"}).status_code == 403


def test_every_url_declares_authorization():
    """Guard against forgetting permission classes: every API view must set them explicitly or be the webhook/schema."""
    from rest_framework.views import APIView

    missing = []
    for p in get_resolver().url_patterns[0].url_patterns:
        view = getattr(p.callback, "cls", None) or getattr(p.callback, "view_class", None)
        if view and issubclass(view, APIView) and "permission_classes" not in view.__dict__ and "get_permissions" not in view.__dict__:
            if view.__module__.startswith("apps."):
                missing.append(view.__name__)
    assert not missing, missing


class TestIdor:
    def test_customer_cannot_read_other_orders(self, customer, other_customer, product, stripe_mock):
        owner = login_as(APIClient(), customer)
        owner.post("/api/cart/items/", {"product_id": str(product.public_id), "quantity": 1}, format="json")
        oid = owner.post("/api/checkout/", {"delivery_method": "pickup"}, format="json").data["order"]["id"]
        intruder = login_as(APIClient(), other_customer)
        assert intruder.get(f"/api/orders/{oid}/").status_code == 404
        assert intruder.get(f"/api/orders/{oid}/receipt/").status_code == 404
        assert intruder.post(f"/api/orders/{oid}/cancel/").status_code == 404
        assert intruder.get("/api/orders/").data["count"] == 0
        assert Order.objects.get().payment_status == "pending"

    def test_addresses_are_private(self, customer, other_customer):
        a = login_as(APIClient(), customer)
        aid = a.post("/api/account/addresses/", {"kind": "shipping", "line1": "Calle 1", "urbanization": "Urb. Villa Blanca",
                                                 "city": "Caguas", "state": "PR", "postal_code": "00725"}).data["id"]
        b = login_as(APIClient(), other_customer)
        assert b.get(f"/api/account/addresses/{aid}/").status_code == 404
        assert b.delete(f"/api/account/addresses/{aid}/").status_code == 404

    def test_sessions_and_credentials_are_private(self, customer, other_customer):
        a = login_as(APIClient(), customer)
        sid = a.get("/api/account/sessions/").data[0]["id"]
        b = login_as(APIClient(), other_customer)
        assert b.delete(f"/api/account/sessions/{sid}/").status_code == 404


class TestPrivilegeEscalation:
    def test_profile_update_ignores_role(self, customer_client, customer):
        customer_client.patch("/api/account/profile/", {"first_name": "Ana", "role": "SUPER_ADMIN", "is_staff": True,
                                                         "email": "x@evil.com"}, format="json")
        customer.refresh_from_db()
        assert customer.role == "CUSTOMER" and not customer.is_staff and customer.email == "ana@example.com"

    def test_register_ignores_role(self, api):
        api.post("/api/auth/register/", {"first_name": "E", "last_name": "V", "email": "evil@example.com", "password": STRONG,
                                         "password_confirm": STRONG, "accept_terms": True, "role": "SUPER_ADMIN"}, format="json")
        from apps.accounts.models import User

        assert User.objects.get(email="evil@example.com").role == "CUSTOMER"

    def test_admin_cannot_create_admins(self, admin_client):
        assert admin_client.post("/api/admin/users/", {"first_name": "X", "last_name": "Y", "email": "x@y.com", "role": "SUPER_ADMIN"}).status_code == 403

    def test_super_admin_invites_and_last_super_protected(self, super_client, super_admin):
        r = super_client.post("/api/admin/users/", {"first_name": "Mia", "last_name": "Lopez", "email": "mia@yalinnettebeauty.com", "role": "ADMIN"})
        assert r.status_code == 201 and r.data["mfa_enabled"] is False
        r = super_client.patch(f"/api/admin/users/{super_admin.public_id}/", {"role": "ADMIN"}, format="json")
        assert r.status_code == 409

    def test_django_admin_hidden(self, api, admin_client):
        assert api.get("/internal-django-admin/").status_code == 404
        assert admin_client.get("/internal-django-admin/").status_code == 404


class TestCsrfAndCookies:
    def test_csrf_enforced_for_session_requests(self, customer):
        c = APIClient(enforce_csrf_checks=True)
        login_as(c, customer)
        r = c.patch("/api/account/profile/", {"first_name": "X"}, format="json")
        assert r.status_code == 403 and "CSRF" in str(r.data)
        token = c.get("/api/auth/csrf/").data["csrfToken"]
        r = c.patch("/api/account/profile/", {"first_name": "X"}, format="json", HTTP_X_CSRFTOKEN=token)
        assert r.status_code == 200

    def test_login_requires_csrf_token(self, customer):
        c = APIClient(enforce_csrf_checks=True)
        assert c.post("/api/auth/login/", {"email": customer.email, "password": STRONG}).status_code == 403

    def test_security_headers(self, api):
        r = api.get("/api/health/")
        assert r["Content-Security-Policy"].startswith("default-src 'none'")
        assert r["X-Content-Type-Options"] == "nosniff"
        assert r["X-Frame-Options"] == "DENY"
        assert r["Referrer-Policy"] == "strict-origin-when-cross-origin"
        assert r["Cache-Control"] == "no-store"
        assert re.fullmatch(r"[0-9a-f]{32}", r["X-Request-ID"])


class TestXssAndInjection:
    def test_stored_payloads_are_returned_as_inert_json(self, admin_client, category, api):
        payload = '<script>alert(1)</script><img src=x onerror=alert(2)>'
        r = admin_client.post("/api/admin/products/", {"sku": "XSS1", "name": payload, "category_id": category.pk,
                                                         "unit_cost": "1", "price": "2"}, format="json")
        assert r.status_code == 201
        assert r["Content-Type"] == "application/json"  # never rendered as HTML by the API

    def test_sql_injection_in_search_is_parameterised(self, api, product):
        r = api.get("/api/catalog/products/?search=' OR 1=1; DROP TABLE catalog_product; --")
        assert r.status_code == 200 and r.data["count"] == 0
        assert api.get("/api/catalog/products/").data["count"] == 1

    def test_xlsx_formula_injection_neutralised(self):
        from apps.common.xlsx import safe_cell

        for evil in ("=HYPERLINK(\"http://x\")", "+cmd|' /C calc'!A0", "-2+3", "@SUM(1)"):
            assert safe_cell(evil).startswith("'")
        assert safe_cell("Shampoo") == "Shampoo" and safe_cell(-5) == -5


class TestAudit:
    def test_audit_log_is_immutable(self, customer):
        from django.db import DatabaseError, transaction

        entry = AuditLog.objects.create(action="test.event")
        with pytest.raises(PermissionError):
            entry.save()
        with pytest.raises(DatabaseError), transaction.atomic():
            AuditLog.objects.filter(pk=entry.pk).update(action="tampered")
        with pytest.raises(DatabaseError), transaction.atomic():
            AuditLog.objects.filter(pk=entry.pk).delete()

    def test_audit_never_stores_secrets(self, api, customer):
        api.post("/api/auth/login/", {"email": customer.email, "password": STRONG})
        dump = str(list(AuditLog.objects.values()))
        assert STRONG not in dump and "argon2" not in dump

    def test_customer_directory_never_exposes_secrets(self, admin_client, customer):
        from .conftest import enable_totp

        enable_totp(customer)
        text = str(admin_client.get("/api/admin/customers/").data) + str(admin_client.get(f"/api/admin/customers/{customer.public_id}/").data)
        for forbidden in ("password", "argon2", "secret", "recovery", "session_key", "stripe_customer"):
            assert forbidden not in text.lower()


def test_no_secrets_committed_in_source():
    root = Path(__file__).resolve().parents[2]
    pattern = re.compile(r"(sk_live_[0-9A-Za-z]{10,}|sk_test_[0-9A-Za-z]{20,}|AKIA[0-9A-Z]{16}|whsec_[0-9A-Za-z]{20,}|-----BEGIN (RSA )?PRIVATE KEY)")
    hits = []
    for path in root.rglob("*"):
        if any(part in path.parts for part in ("node_modules", ".venv", ".next", "var", "legacy")) or not path.is_file():
            continue
        if path.name == ".env" or path.suffix in (".png", ".webp", ".jpg", ".pyc", ".sqlite3", ".ico"):
            continue
        try:
            if pattern.search(path.read_text(errors="ignore")):
                hits.append(str(path))
        except OSError:
            continue
    assert not hits, hits


def test_env_file_not_tracked_by_gitignore():
    root = Path(__file__).resolve().parents[2]
    ignore = (root / ".gitignore").read_text()
    assert ".env" in ignore
    _ = subprocess  # git may be absent; .gitignore check is the portable control
