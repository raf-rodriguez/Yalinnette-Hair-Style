"""Reports (financial correctness, PDF/XLSX), expenses, product requests, customers, settings."""
import io
from datetime import date
from decimal import Decimal

import pytest
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from openpyxl import load_workbook
from rest_framework.test import APIClient

from apps.audit.models import AuditLog
from apps.expenses.models import Expense
from apps.orders.models import Order

from .conftest import login_as, make_product, pi_event, signed_webhook

pytestmark = pytest.mark.django_db


def buy(client, api, product, qty, evt):
    client.post("/api/cart/items/", {"product_id": str(product.public_id), "quantity": qty}, format="json")
    r = client.post("/api/checkout/", {"delivery_method": "pickup"}, format="json")
    order = Order.objects.get(public_id=r.data["order"]["id"])
    from apps.common.money import to_cents

    signed_webhook(api, pi_event(evt, "payment_intent.succeeded", order.payments.get().stripe_payment_intent_id, to_cents(order.total)))
    order.refresh_from_db()
    return order


@pytest.fixture
def sales(customer_client, api, category, stripe_mock, admin_user):
    a = make_product(category, "Shampoo", "SH1", price="20.00", cost="8.00", stock=10)
    b = make_product(category, "Serum", "SE1", price="50.00", cost="20.00", stock=5)
    make_product(category, "Comb", "CO1", price="5.00", cost="1.00", stock=5)
    o1 = buy(customer_client, api, a, 3, "e1")   # 60 sales, 24 cogs
    o2 = buy(customer_client, api, b, 1, "e2")   # 50 sales, 20 cogs
    Expense.objects.create(concept="Instagram ads", category="advertising", amount=Decimal("30.00"), date=date.today(), created_by=admin_user)
    Expense.objects.create(concept="Stock purchase", category="merchandise", amount=Decimal("500.00"), date=date.today(), created_by=admin_user)
    return a, b, o1, o2


class TestFinancials:
    def test_dashboard_kpis_are_correct(self, admin_client, sales):
        k = admin_client.get("/api/admin/dashboard/?period=month").data["kpis"]
        assert k["gross_sales"] == Decimal("110.00") and k["net_sales"] == Decimal("110.00")
        assert k["cogs"] == Decimal("44.00") and k["gross_profit"] == Decimal("66.00")
        assert k["processing_fees"] == Decimal("1.76")  # 2 × $0.88 from Stripe balance transactions
        assert k["operating_expenses"] == Decimal("30.00")  # merchandise excluded (already in COGS)
        assert k["operating_result"] == Decimal("66.00") - Decimal("1.76") - Decimal("30.00")
        assert k["orders"] == 2 and k["units_sold"] == 4 and k["customers_total"] == 1

    def test_tax_is_not_revenue(self, admin_client, customer_client, api, category, stripe_mock):
        from apps.commerce.models import StoreSettings

        s = StoreSettings.load()
        s.tax_enabled, s.tax_rate_percent = True, Decimal("10")
        s.save()
        p = make_product(category, "Taxed", "TX1", price="100.00", cost="40.00")
        buy(customer_client, api, p, 1, "et")
        k = admin_client.get("/api/admin/dashboard/?period=day").data["kpis"]
        assert k["gross_sales"] == Decimal("100.00") and k["revenue"] == Decimal("100.00") and k["tax_collected"] == Decimal("10.00")

    def test_refund_reduces_net_sales_and_cogs_on_restock(self, admin_client, sales):
        _, _, o1, _ = sales
        item = o1.items.get()
        admin_client.post(f"/api/admin/orders/{o1.public_id}/refund/",
                          {"amount": "20.00", "reason": "return", "restock_items": [{"order_item_id": item.pk, "quantity": 1}]}, format="json")
        k = admin_client.get("/api/admin/dashboard/?period=week").data["kpis"]
        assert k["refunds"] == Decimal("20.00") and k["net_sales"] == Decimal("90.00") and k["cogs"] == Decimal("36.00")

    def test_historical_snapshot_survives_catalog_edits(self, admin_client, sales):
        a, _, o1, _ = sales
        admin_client.patch(f"/api/admin/products/{a.public_id}/", {"name": "Renamed", "price": "99.00", "unit_cost": "50.00"}, format="json")
        rows = admin_client.get("/api/admin/reports/top_products/?period=month").data["rows"]
        item = Order.objects.get(pk=o1.pk).items.get()
        assert (item.product_name, item.unit_price, item.unit_cost) == ("Shampoo", Decimal("20.00"), Decimal("8.00"))
        assert admin_client.get("/api/admin/dashboard/?period=month").data["kpis"]["cogs"] == Decimal("44.00")
        assert rows[0]["sales"] == Decimal("60.00")

    def test_periods_and_custom_range(self, admin_client, sales):
        for period in ("day", "week", "month", "year"):
            r = admin_client.get(f"/api/admin/dashboard/?period={period}")
            assert r.status_code == 200 and r.data["series"]
        today = date.today().isoformat()
        assert admin_client.get(f"/api/admin/dashboard/?period=custom&date_from={today}&date_to={today}").data["period"]["granularity"] == "hour"
        assert admin_client.get("/api/admin/dashboard/?period=custom&date_from=2026-02-01&date_to=2026-01-01").status_code == 400
        assert admin_client.get("/api/admin/dashboard/?period=custom&date_from=2020-01-01&date_to=2020-12-31").data["kpis"]["orders"] == 0


class TestReports:
    def test_all_reports_run(self, admin_client, sales):
        keys = [r["key"] for r in admin_client.get("/api/admin/reports/").data]
        assert len(keys) == 19
        for key in keys:
            r = admin_client.get(f"/api/admin/reports/{key}/?period=month")
            assert r.status_code == 200, key

    def test_filters_apply(self, admin_client, sales):
        rows = admin_client.get("/api/admin/reports/top_products/?period=month&sku=SE1").data["rows"]
        assert [r["sku"] for r in rows] == ["SE1"]
        assert admin_client.get("/api/admin/reports/low_stock/").data["rows"] == []  # serum 4, comb 5, shampoo 7 (min 2)
        _, serum, _, _ = sales
        admin_client.post("/api/admin/inventory/movements/", {"product_id": str(serum.public_id), "type": "damage_out", "quantity": 3, "reason": "x"})
        assert {r["sku"] for r in admin_client.get("/api/admin/reports/low_stock/").data["rows"]} == {"SE1"}
        assert admin_client.get("/api/admin/reports/expenses/?period=month&expense_category=advertising").data["totals"]["amount"] == Decimal("30.00")

    def test_pdf_export(self, admin_client, sales):
        r = admin_client.get("/api/admin/reports/sales/export/?period=month&format=pdf")
        assert r.status_code == 200 and r["Content-Type"] == "application/pdf" and r.content[:4] == b"%PDF"
        assert AuditLog.objects.filter(action="report.exported").exists()

    def test_xlsx_export_has_formats_filters_totals(self, admin_client, sales):
        r = admin_client.get("/api/admin/reports/sales/export/?period=month&format=xlsx")
        wb = load_workbook(io.BytesIO(r.content))
        ws = wb["Reporte"]
        assert ws["A1"].value.startswith("Yalinnette Beauty") and ws.auto_filter.ref.startswith("A6")
        assert ws.cell(row=7, column=4).number_format == '"$"#,##0.00'
        assert str(ws.cell(row=9, column=4).value).startswith("=SUM(")
        assert "Resumen" in wb.sheetnames

    def test_inventory_export_respects_filters(self, admin_client, sales):
        r = admin_client.get("/api/admin/inventory/export/?format=xlsx&search=Comb")
        ws = load_workbook(io.BytesIO(r.content))["Reporte"]
        assert ws.cell(row=7, column=1).value == "CO1" and ws.cell(row=8, column=1).value in (None, "Total")


class TestExpenses:
    def test_create_correct_and_attachment(self, admin_client):
        pdf = SimpleUploadedFile("r.pdf", b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF", content_type="application/pdf")
        r = admin_client.post("/api/admin/expenses/", {"concept": "Boxes", "category": "packaging", "amount": "45.10", "date": "2026-12-01",
                                                       "attachment": pdf}, format="multipart")
        assert r.status_code == 201 and r.data["has_attachment"]
        eid = r.data["id"]
        assert admin_client.patch(f"/api/admin/expenses/{eid}/", {"amount": "1"}).status_code == 405  # never edited in place
        r = admin_client.post(f"/api/admin/expenses/{eid}/correct/", {"reason": "Wrong amount", "replacement": {
            "concept": "Boxes", "category": "packaging", "amount": "54.10", "date": "2026-12-01"}}, format="json")
        assert r.status_code == 200 and r.data["replacement"]["corrects_id"] == eid
        assert admin_client.get("/api/admin/expenses/").data["total_amount"] == "54.10"
        assert admin_client.get(f"/api/admin/expenses/{eid}/attachment/").status_code == 200

    def test_malicious_attachment_rejected(self, admin_client):
        for f in (SimpleUploadedFile("x.exe", b"MZ\x90\x00", content_type="application/pdf"),
                  SimpleUploadedFile("x.pdf", b"%PDF-1.4 /JavaScript (app.alert(1))", content_type="application/pdf")):
            r = admin_client.post("/api/admin/expenses/", {"concept": "x", "category": "other", "amount": "1", "date": "2026-12-01",
                                                           "attachment": f}, format="multipart")
            assert r.status_code == 400

    def test_amount_must_be_positive(self, admin_client):
        r = admin_client.post("/api/admin/expenses/", {"concept": "x", "category": "other", "amount": "-5", "date": "2026-12-01"})
        assert r.status_code == 400


class TestProductRequests:
    def test_request_flow_no_order_no_charge(self, customer_client, admin_client, category, stripe_mock):
        p = make_product(category, "Rare Oil", "RO1", stock=0)
        r = customer_client.post("/api/product-requests/", {"product_id": str(p.public_id), "quantity": 2, "note": "for a gift"})
        assert r.status_code == 201 and r.data["status"] == "pending"
        assert customer_client.post("/api/product-requests/", {"product_id": str(p.public_id)}).status_code == 409  # duplicate active
        assert not Order.objects.exists() and not stripe_mock["pi"] and p.inventory.on_hand == 0
        rows = admin_client.get("/api/admin/requests/").data["results"]
        assert rows[0]["customer_email"] == "ana@example.com" and rows[0]["product_request_total"] == 1
        assert admin_client.post(f"/api/admin/requests/notify/{p.public_id}/").status_code == 409  # still out of stock
        admin_client.post("/api/admin/inventory/movements/", {"product_id": str(p.public_id), "type": "purchase_in", "quantity": 4, "reason": "PO"})
        assert admin_client.post(f"/api/admin/requests/notify/{p.public_id}/").data["notified"] == 1
        assert "Ya está disponible" in mail.outbox[-1].subject
        assert p.requests.get().status == "notified"

    def test_request_only_for_out_of_stock(self, customer_client, product):
        assert customer_client.post("/api/product-requests/", {"product_id": str(product.public_id)}).status_code == 409


class TestCustomers:
    def test_directory_block_reactivate(self, admin_client, customer, sales):
        rows = admin_client.get("/api/admin/customers/?search=ana").data["results"]
        assert rows[0]["order_count"] == 2 and rows[0]["total_spent"] == "110.00"
        victim = login_as(APIClient(), customer)
        assert admin_client.post(f"/api/admin/customers/{customer.public_id}/block/", {}).status_code == 400  # reason required
        assert admin_client.post(f"/api/admin/customers/{customer.public_id}/block/", {"reason": "fraud"}).data["status"] == "blocked"
        assert victim.get("/api/auth/me/").status_code in (401, 403)
        assert admin_client.post(f"/api/admin/customers/{customer.public_id}/reactivate/").data["status"] == "active"


class TestSettings:
    def test_admin_reads_super_admin_writes(self, admin_client, super_client):
        data = admin_client.get("/api/admin/settings/").data
        assert data["stripe"]["mode"] == "test" and "sk_" not in str(data)
        assert admin_client.patch("/api/admin/settings/", {"tax_enabled": True}, format="json").status_code == 403
        r = super_client.patch("/api/admin/settings/", {"tax_enabled": True, "tax_rate_percent": "11.500"}, format="json")
        assert r.status_code == 200 and r.data["tax_enabled"] is True
        assert AuditLog.objects.filter(action="settings.updated").exists()

    def test_live_stripe_key_blocked_without_authorization(self, settings, customer_client, product):
        settings.STRIPE_SECRET_KEY = "sk_live_" + "x" * 24
        customer_client.post("/api/cart/items/", {"product_id": str(product.public_id), "quantity": 1}, format="json")
        r = customer_client.post("/api/checkout/", {"delivery_method": "pickup"}, format="json")
        assert r.status_code == 503 and r.data["code"] == "live_mode_blocked"
        assert product.inventory.reserved == 0  # reservation rolled back


def test_business_day_is_puerto_rico_not_utc(settings):
    """Regression: after 8 PM in Puerto Rico the UTC date is already the next day; 'today' must stay the PR date."""
    from datetime import datetime
    from unittest import mock
    from zoneinfo import ZoneInfo

    from django.utils import timezone

    from apps.reports.metrics import parse_period

    late_evening_pr = datetime(2026, 12, 8, 21, 30, tzinfo=ZoneInfo("America/Puerto_Rico"))  # = 2026-12-09 01:30 UTC
    with mock.patch("django.utils.timezone.now", return_value=late_evening_pr.astimezone(ZoneInfo("UTC"))):
        assert timezone.localdate().isoformat() == "2026-12-08"
        assert parse_period({"period": "day"}).end_date.isoformat() == "2026-12-08"


@pytest.mark.django_db
def test_in_person_sale_lowers_stock_without_counting_as_online_sale(admin_client, product):
    url = "/api/admin/inventory/movements/"
    body = {"product_id": str(product.public_id), "type": "sale_in_person", "quantity": 3, "reason": "Venta en persona"}
    assert admin_client.post(url, body).status_code == 201
    product.inventory.refresh_from_db()
    assert product.inventory.on_hand == 7
    movement = product.movements.get(type="sale_in_person")
    assert movement.quantity == -3 and movement.order is None
    assert admin_client.post(url, {**body, "quantity": 8}).status_code == 409  # never below zero
