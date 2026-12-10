import threading
from decimal import Decimal

import pytest
from django.db import connection
from django.utils import timezone
from rest_framework.test import APIClient

from apps.commerce.models import StoreSettings
from apps.inventory.models import Inventory, InventoryMovement, InventoryReservation
from apps.inventory.services import record_manual_movement
from apps.orders.models import Order
from apps.payments.models import Payment, PaymentEvent

from .conftest import login_as, make_product, make_user, pi_event, signed_webhook

pytestmark = pytest.mark.django_db


def add(client, product, qty=1):
    return client.post("/api/cart/items/", {"product_id": str(product.public_id), "quantity": qty}, format="json")


def checkout(client, method="pickup", **kw):
    return client.post("/api/checkout/", {"delivery_method": method, **kw}, format="json")


def inv(product):
    return Inventory.objects.get(product=product)


class TestCart:
    def test_add_update_remove(self, customer_client, product):
        r = add(customer_client, product, 2)
        assert r.status_code == 201 and r.data["item_count"] == 2
        assert r.data["summary"]["subtotal"] == "40.00" and r.data["summary"]["total"] == "40.00"
        item_id = r.data["items"][0]["id"]
        assert customer_client.patch(f"/api/cart/items/{item_id}/", {"quantity": 3}, format="json").data["summary"]["subtotal"] == "60.00"
        assert customer_client.delete(f"/api/cart/items/{item_id}/").data["item_count"] == 0

    def test_cannot_exceed_stock(self, customer_client, product):
        assert add(customer_client, product, 11).status_code == 409

    def test_out_of_stock_and_blocked_rejected(self, customer_client, category):
        out = make_product(category, "Out", "O1", stock=0)
        blocked = make_product(category, "Blocked", "B1", status="blocked")
        archived = make_product(category, "Arch", "R1", status="archived")
        assert add(customer_client, out).status_code == 409
        assert add(customer_client, blocked).status_code == 409
        assert add(customer_client, archived).status_code == 404

    def test_client_cannot_set_price(self, customer_client, product):
        r = customer_client.post("/api/cart/items/", {"product_id": str(product.public_id), "quantity": 1, "price": "0.01",
                                                      "unit_price": "0.01"}, format="json")
        assert r.data["summary"]["total"] == "20.00"

    def test_cart_isolated_per_customer(self, customer_client, other_customer, product):
        item_id = add(customer_client, product).data["items"][0]["id"]
        other = login_as(APIClient(), other_customer)
        assert other.get("/api/cart/").data["item_count"] == 0
        assert other.delete(f"/api/cart/items/{item_id}/").status_code == 404

    def test_tax_and_shipping_server_side(self, customer_client, product, customer):
        s = StoreSettings.load()
        s.tax_enabled, s.tax_rate_percent, s.shipping_flat_fee = True, Decimal("11.5"), Decimal("8.00")
        s.save()
        add(customer_client, product, 1)
        summary = customer_client.get("/api/cart/?delivery_method=shipping").data["summary"]
        assert summary == {**summary, "subtotal": "20.00", "shipping_total": "8.00", "tax_total": "2.30", "total": "30.30"}


class TestCheckoutAndStripe:
    def _paid(self, client, api, product, qty=2, event_id="evt_1"):
        add(client, product, qty)
        r = checkout(client)
        assert r.status_code == 201, r.data
        order = Order.objects.get(public_id=r.data["order"]["id"])
        payment = order.payments.get()
        resp = signed_webhook(api, pi_event(event_id, "payment_intent.succeeded", payment.stripe_payment_intent_id, 4000))
        assert resp.status_code == 200
        order.refresh_from_db()
        return order

    def test_checkout_reserves_inventory_and_creates_intent(self, customer_client, product, stripe_mock):
        add(customer_client, product, 3)
        r = checkout(customer_client)
        assert r.status_code == 201 and r.data["client_secret"].startswith("pi_")
        order = Order.objects.get(public_id=r.data["order"]["id"])
        assert order.payment_status == "pending" and order.total == Decimal("60.00")
        assert stripe_mock["pi"] == [(order.number, 6000)]  # amount from server, in cents
        i = inv(product)
        assert (i.on_hand, i.reserved, i.available) == (10, 3, 7)
        item = order.items.get()
        assert (item.product_name, item.sku, item.unit_cost, item.unit_price) == ("Argan Shampoo", "YB-001", Decimal("8.00"), Decimal("20.00"))

    def test_success_page_alone_never_marks_paid(self, customer_client, product, stripe_mock):
        add(customer_client, product)
        oid = checkout(customer_client).data["order"]["id"]
        assert customer_client.get(f"/api/orders/{oid}/").data["payment_status"] == "pending"
        assert customer_client.post(f"/api/orders/{oid}/", {"payment_status": "paid"}).status_code == 405

    def test_webhook_success_consumes_reservation(self, customer_client, api, product, stripe_mock):
        order = self._paid(customer_client, api, product)
        assert order.payment_status == "paid" and order.fulfillment_status == "processing" and order.paid_at
        i = inv(product)
        assert (i.on_hand, i.reserved) == (8, 0)
        sale = InventoryMovement.objects.get(order=order, type="sale_out")
        assert (sale.quantity, sale.on_hand_before, sale.on_hand_after, sale.unit_cost) == (-2, 10, 8, Decimal("8.00"))
        p = order.payments.get()
        assert (p.status, p.card_brand, p.card_last4, p.fee) == ("succeeded", "visa", "4242", Decimal("0.88"))
        assert customer_client.get("/api/cart/").data["item_count"] == 0  # purchased lines removed
        assert customer_client.get(f"/api/orders/{order.public_id}/receipt/")["Content-Type"] == "application/pdf"

    def test_duplicate_webhook_is_idempotent(self, customer_client, api, product, stripe_mock):
        order = self._paid(customer_client, api, product)
        pi = order.payments.get().stripe_payment_intent_id
        assert signed_webhook(api, pi_event("evt_1", "payment_intent.succeeded", pi, 4000)).status_code == 200
        assert signed_webhook(api, pi_event("evt_2", "payment_intent.succeeded", pi, 4000)).status_code == 200
        assert InventoryMovement.objects.filter(order=order, type="sale_out").count() == 1
        assert inv(product).on_hand == 8
        assert PaymentEvent.objects.count() == 2

    def test_invalid_signature_rejected(self, customer_client, api, product, stripe_mock):
        add(customer_client, product)
        checkout(customer_client)
        pi = Payment.objects.get().stripe_payment_intent_id
        assert signed_webhook(api, pi_event("evt_x", "payment_intent.succeeded", pi, 2000), tamper=True).status_code == 400
        assert signed_webhook(api, pi_event("evt_y", "payment_intent.succeeded", pi, 2000), secret="whsec_attacker").status_code == 400
        assert Order.objects.get().payment_status == "pending"

    def test_amount_mismatch_not_marked_paid(self, customer_client, api, product, stripe_mock):
        add(customer_client, product)
        checkout(customer_client)
        pi = Payment.objects.get().stripe_payment_intent_id
        signed_webhook(api, pi_event("evt_m", "payment_intent.succeeded", pi, 1))
        o = Order.objects.get()
        assert o.payment_status == "pending" and o.requires_attention

    def test_failed_then_late_success_out_of_order(self, customer_client, api, product, stripe_mock):
        order = self._paid(customer_client, api, product)
        pi = order.payments.get().stripe_payment_intent_id
        signed_webhook(api, pi_event("evt_f", "payment_intent.payment_failed", pi, 0, last_payment_error={"message": "declined"}))
        order.refresh_from_db()
        assert order.payment_status == "paid"  # a stale failure never downgrades a paid order

    def test_payment_failed_keeps_reservation_for_retry(self, customer_client, api, product, stripe_mock):
        add(customer_client, product)
        checkout(customer_client)
        pi = Payment.objects.get().stripe_payment_intent_id
        signed_webhook(api, pi_event("evt_f", "payment_intent.payment_failed", pi, 0, last_payment_error={"message": "Card declined"}))
        o = Order.objects.get()
        assert o.payment_status == "failed" and inv(product).reserved == 1
        assert Payment.objects.get().failure_message == "Card declined"

    def test_reservation_expiry_releases_stock(self, customer_client, product, stripe_mock):
        add(customer_client, product, 4)
        checkout(customer_client)
        InventoryReservation.objects.update(expires_at=timezone.now() - timezone.timedelta(minutes=1))
        from apps.orders.services import expire_due_orders

        assert expire_due_orders() == 1
        o = Order.objects.get()
        assert o.payment_status == "cancelled" and inv(product).reserved == 0
        assert InventoryMovement.objects.filter(type="reservation_release").count() == 1
        assert stripe_mock["cancel"]

    def test_late_payment_after_expiry_sells_if_stock_remains(self, customer_client, api, product, stripe_mock, monkeypatch):
        from apps.payments import gateway

        add(customer_client, product, 1)
        checkout(customer_client)
        pi = Payment.objects.get().stripe_payment_intent_id
        monkeypatch.setattr(gateway, "cancel_payment_intent", lambda pi_id: (_ for _ in ()).throw(RuntimeError("already succeeded")))
        InventoryReservation.objects.update(expires_at=timezone.now() - timezone.timedelta(minutes=1))
        from apps.orders.services import expire_due_orders

        expire_due_orders()  # cancel fails → order kept for the webhook
        signed_webhook(api, pi_event("evt_late", "payment_intent.succeeded", pi, 2000))
        assert Order.objects.get().payment_status == "paid" and inv(product).on_hand == 9

    def test_paid_after_stock_gone_is_auto_refunded(self, customer_client, api, category, stripe_mock):
        p = make_product(category, "Last one", "L1", stock=1)
        add(customer_client, p, 1)
        checkout(customer_client)
        payment = Payment.objects.get()
        from apps.inventory.services import release_reservations

        order = payment.order
        release_reservations(order, "test")
        record_manual_movement(p, "loss_out", 1, user=None, reason="broken")
        signed_webhook(api, pi_event("evt_z", "payment_intent.succeeded", payment.stripe_payment_intent_id, 2000))
        order.refresh_from_db()
        assert order.requires_attention and order.payment_status == "refunded"
        assert stripe_mock["refund"] and inv(p).on_hand == 0

    def test_checkout_rejects_cart_with_out_of_stock(self, customer_client, product, stripe_mock):
        add(customer_client, product, 2)
        record_manual_movement(product, "damage_out", 9, user=None, reason="flood")
        r = checkout(customer_client)
        assert r.status_code == 409 and not Order.objects.exists()

    def test_shipping_requires_own_address(self, customer_client, other_customer, product, stripe_mock):
        from apps.accounts.models import Address

        foreign = Address.objects.create(user=other_customer, kind="shipping", line1="1 Calle", city="Caguas", postal_code="00725")
        add(customer_client, product)
        assert checkout(customer_client, "shipping", address_id=foreign.pk).status_code == 400

    def test_refund_partial_then_full_with_restock(self, customer_client, admin_client, api, product, stripe_mock):
        order = self._paid(customer_client, api, product)
        url = f"/api/admin/orders/{order.public_id}/refund/"
        item = order.items.get()
        r = admin_client.post(url, {"amount": "20.00", "reason": "Damaged", "restock_items": [{"order_item_id": item.pk, "quantity": 1}]}, format="json")
        assert r.status_code == 201 and r.data["payment_status"] == "partially_refunded"
        assert inv(product).on_hand == 9
        assert admin_client.post(url, {"amount": "25.00", "reason": "x"}, format="json").status_code == 400  # > remaining
        r = admin_client.post(url, {"amount": "20.00", "reason": "Rest"}, format="json")
        assert r.data["payment_status"] == "refunded" and Decimal(r.data["refunded_total"]) == Decimal("40.00")
        assert order.history.filter(field="fulfillment_status", to_value="cancelled").exists()

    def test_refund_requires_recent_auth(self, customer_client, api, admin_user, product, stripe_mock):
        order = self._paid(customer_client, api, product)
        stale = login_as(APIClient(), admin_user, recent=False)
        r = stale.post(f"/api/admin/orders/{order.public_id}/refund/", {"amount": "1.00", "reason": "x"}, format="json")
        assert r.status_code == 403 and r.data["code"] == "reauth_required"

    def test_fulfillment_flow(self, customer_client, admin_client, api, product, stripe_mock):
        order = self._paid(customer_client, api, product)
        url = f"/api/admin/orders/{order.public_id}/fulfillment/"
        assert admin_client.post(url, {"status": "shipped"}).status_code == 409  # pickup order
        assert admin_client.post(url, {"status": "ready_for_pickup"}).data["fulfillment_status"] == "ready_for_pickup"
        assert admin_client.post(url, {"status": "delivered"}).data["display_status"] == "delivered"


class TestInventory:
    def test_movements_and_no_negative(self, admin_client, product):
        url = "/api/admin/inventory/movements/"
        pid = str(product.public_id)
        assert admin_client.post(url, {"product_id": pid, "type": "purchase_in", "quantity": 5, "reason": "PO-1", "unit_cost": "7.50"}).status_code == 201
        product.refresh_from_db()
        assert inv(product).on_hand == 15 and product.unit_cost == Decimal("7.50")
        assert admin_client.post(url, {"product_id": pid, "type": "damage_out", "quantity": 2, "reason": "Broken"}).status_code == 201
        assert admin_client.post(url, {"product_id": pid, "type": "adjustment", "quantity": -3, "reason": "Count"}).status_code == 201
        assert admin_client.post(url, {"product_id": pid, "type": "loss_out", "quantity": 99, "reason": "x"}).status_code == 409
        assert admin_client.post(url, {"product_id": pid, "type": "sale_out", "quantity": 1, "reason": "x"}).status_code == 400  # not manual
        assert admin_client.post(url, {"product_id": pid, "type": "purchase_in", "quantity": 1, "reason": ""}).status_code == 400
        assert inv(product).on_hand == 10
        moves = admin_client.get(f"{url}?product={pid}").data["results"]
        assert moves[0]["type"] == "adjustment" and moves[0]["on_hand_before"] == 13 and moves[0]["on_hand_after"] == 10

    def test_inventory_view_is_read_only(self, admin_client, product):
        assert admin_client.get("/api/admin/inventory/").status_code == 200
        assert admin_client.post("/api/admin/inventory/", {"on_hand": 1}).status_code == 405
        assert admin_client.patch("/api/admin/inventory/", {"on_hand": 1}).status_code == 405

    def test_ledger_is_immutable_in_database(self, product):
        from django.db import DatabaseError, transaction

        m = InventoryMovement.objects.first()
        with pytest.raises(PermissionError):
            m.save()
        with pytest.raises(DatabaseError), transaction.atomic():
            InventoryMovement.objects.filter(pk=m.pk).update(quantity=999)
        with pytest.raises(DatabaseError), transaction.atomic():
            InventoryMovement.objects.filter(pk=m.pk).delete()

    def test_db_constraint_blocks_negative_stock(self, product):
        from django.db import IntegrityError, transaction

        with pytest.raises(IntegrityError), transaction.atomic():
            Inventory.objects.filter(product=product).update(on_hand=-1)

    def test_restock_marks_requests_available(self, admin_client, customer_client, category):
        p = make_product(category, "Soon", "SN1", stock=0)
        assert customer_client.post("/api/product-requests/", {"product_id": str(p.public_id), "quantity": 2}).status_code == 201
        admin_client.post("/api/admin/inventory/movements/", {"product_id": str(p.public_id), "type": "purchase_in", "quantity": 3, "reason": "PO"})
        assert p.requests.get().status == "available"


@pytest.mark.django_db(transaction=True)
@pytest.mark.concurrency
def test_concurrent_checkouts_never_oversell(category, stripe_mock):
    """10 customers race for 3 units. Row locks must allow exactly 3 reservations."""
    product = make_product(category, "Limited", "LIM1", stock=3)
    clients = []
    for i in range(10):
        u = make_user(f"racer{i}@example.com")
        c = login_as(APIClient(), u)
        add(c, product, 1)
        clients.append(c)
    results = []
    barrier = threading.Barrier(len(clients))

    def run(c):
        try:
            barrier.wait()
            results.append(checkout(c).status_code)
        finally:
            connection.close()

    threads = [threading.Thread(target=run, args=(c,)) for c in clients]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    i = inv(product)
    assert results.count(201) == 3 and results.count(409) == 7
    assert (i.on_hand, i.reserved) == (3, 3)
    assert Order.objects.filter(payment_status="pending").count() == 3
