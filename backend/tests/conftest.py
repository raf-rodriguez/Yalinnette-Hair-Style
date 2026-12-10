import hashlib
import hmac
import io
import json
import time
from decimal import Decimal

import pyotp
import pytest
from django.utils import timezone
from PIL import Image
from rest_framework.test import APIClient

from apps.accounts.models import AdminProfile, CustomerProfile, User, UserSession
from apps.catalog.models import Category, Product, ProductImage
from apps.common import crypto
from apps.common.permissions import Roles
from apps.inventory.models import Inventory
from apps.inventory.services import record_manual_movement
from apps.security.models import MFACredential

STRONG = "Str0ng!Passw0rd#2026"


@pytest.fixture(autouse=True)
def _media(settings, tmp_path):
    settings.MEDIA_ROOT = str(tmp_path / "media")


@pytest.fixture(autouse=True)
def _throttle_and_cache(request, monkeypatch):
    """Rate limits are relaxed in tests unless a test is marked `throttle` (then production rates apply)."""
    from django.conf import settings as dj
    from django.core.cache import cache
    from rest_framework.throttling import SimpleRateThrottle

    cache.clear()
    prod = dj.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"]
    rates = dict(prod) if "throttle" in request.keywords else {k: "10000/min" for k in prod}
    monkeypatch.setattr(SimpleRateThrottle, "THROTTLE_RATES", rates)
    yield
    cache.clear()


@pytest.fixture
def api():
    return APIClient()


def make_user(email, role=Roles.CUSTOMER, verified=True, password=STRONG, **extra):
    u = User.objects.create_user(email=email, password=password, first_name=extra.pop("first_name", "Ana"),
                                 last_name=extra.pop("last_name", "Rivera"), email_verified=verified, **extra)
    if role != Roles.CUSTOMER:
        u.role = role
        u.save()
        AdminProfile.objects.create(user=u)
    else:
        CustomerProfile.objects.create(user=u)
    return u


def enable_totp(user) -> pyotp.TOTP:
    secret = pyotp.random_base32()
    MFACredential.objects.create(user=user, secret_encrypted=crypto.encrypt(secret), confirmed=True)
    return pyotp.TOTP(secret)


def login_as(client: APIClient, user, recent=True):
    client.force_login(user)
    s = client.session
    if recent:
        s["auth_time"] = time.time()
    s.save()
    UserSession.objects.create(user=user, session_key=s.session_key, expires_at=timezone.now() + timezone.timedelta(hours=8))
    return client


@pytest.fixture
def customer(db):
    return make_user("ana@example.com")


@pytest.fixture
def other_customer(db):
    return make_user("bea@example.com", first_name="Bea")


@pytest.fixture
def admin_user(db):
    u = make_user("admin@yalinnettebeauty.com", role=Roles.ADMIN)
    enable_totp(u)
    return u


@pytest.fixture
def super_admin(db):
    u = make_user("owner@yalinnettebeauty.com", role=Roles.SUPER_ADMIN)
    enable_totp(u)
    return u


@pytest.fixture
def customer_client(customer):
    return login_as(APIClient(), customer)


@pytest.fixture
def admin_client(admin_user):
    return login_as(APIClient(), admin_user)


@pytest.fixture
def super_client(super_admin):
    return login_as(APIClient(), super_admin)


def png_bytes(size=(64, 64), color="#D8B4A6") -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", size, color).save(buf, "PNG")
    return buf.getvalue()


@pytest.fixture
def category(db):
    return Category.objects.create(name="Hair Care")


def make_product(category, name="Argan Shampoo", sku="YB-001", price="20.00", cost="8.00", stock=10, status="published", brand="Lumiere"):
    from django.core.files.base import ContentFile

    p = Product.objects.create(sku=sku, name=name, brand=brand, category=category, price=Decimal(price), unit_cost=Decimal(cost),
                               status=status, published_at=timezone.now())
    Inventory.objects.create(product=p, min_stock=2)
    ProductImage.objects.create(product=p, image=ContentFile(png_bytes(), name="x.png"), is_primary=True)
    if stock:
        record_manual_movement(p, "purchase_in", stock, user=None, reason="initial stock", unit_cost=Decimal(cost))
    return p


@pytest.fixture
def product(category):
    return make_product(category)


@pytest.fixture
def stripe_mock(monkeypatch):
    """Replaces every Stripe network call. Records calls for assertions."""
    from apps.payments import gateway

    calls = {"pi": [], "refund": [], "cancel": []}

    def ensure_customer(user):
        p = user.customer_profile
        p.stripe_customer_id = p.stripe_customer_id or f"cus_{user.pk}"
        p.save()
        return p.stripe_customer_id

    def create_pi(order, customer_id):
        pi = {"id": f"pi_{order.public_id.hex[:12]}", "client_secret": f"pi_{order.public_id.hex[:12]}_secret_x", "livemode": False}
        calls["pi"].append((order.number, gateway.to_cents(order.total)))
        return pi

    def create_refund(pi_id, amount, key):
        calls["refund"].append((pi_id, amount, key))
        return {"id": f"re_{len(calls['refund'])}", "status": "succeeded"}

    def cancel(pi_id):
        calls["cancel"].append(pi_id)
        return {"id": pi_id, "status": "canceled"}

    monkeypatch.setattr(gateway, "ensure_customer", ensure_customer)
    monkeypatch.setattr(gateway, "create_payment_intent", create_pi)
    monkeypatch.setattr(gateway, "create_refund", create_refund)
    monkeypatch.setattr(gateway, "cancel_payment_intent", cancel)
    monkeypatch.setattr(gateway, "retrieve_payment_intent", lambda pi_id: {
        "latest_charge": {"payment_method_details": {"card": {"brand": "visa", "last4": "4242"}},
                          "balance_transaction": {"fee": 88}}})
    return calls


def signed_webhook(client, event: dict, secret="whsec_test_secret", tamper=False):
    payload = json.dumps(event).encode()
    ts = int(time.time())
    sig = hmac.new(secret.encode(), f"{ts}.".encode() + payload, hashlib.sha256).hexdigest()
    if tamper:
        sig = "0" * 64
    return client.post("/api/payments/stripe/webhook/", data=payload, content_type="application/json",
                       HTTP_STRIPE_SIGNATURE=f"t={ts},v1={sig}")


def pi_event(event_id, etype, pi_id, amount_cents, **extra):
    obj = {"id": pi_id, "object": "payment_intent", "amount_received": amount_cents, "currency": "usd", "livemode": False, **extra}
    return {"id": event_id, "object": "event", "type": etype, "created": int(time.time()), "livemode": False, "data": {"object": obj}}
