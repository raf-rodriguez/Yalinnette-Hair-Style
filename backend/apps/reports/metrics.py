"""Financial and operational metrics computed from real backend data.

Definitions (also documented in docs/FINANCIAL_VALIDATION.md):
  gross_sales       Σ product subtotals of orders whose payment was captured, by paid_at
  discounts         Σ discounts of those orders
  refunds           Σ succeeded refunds in the period, excluding their pro-rata tax share
  net_sales         gross_sales − discounts − refunds
  shipping          Σ shipping charged on captured orders
  revenue           net_sales + shipping            (tax collected is a liability, never revenue)
  tax_collected     Σ tax of captured orders − tax share of refunds
  cogs              Σ unit_cost × qty of SALE_OUT movements − Σ unit_cost × qty of order RETURN_IN movements
  gross_profit      net_sales − cogs
  processing_fees   Σ Stripe fees of payments succeeded in the period
  operating_expenses Σ non-voided expenses excluding merchandise purchases (those reach P&L via COGS)
  operating_result  gross_profit + shipping − processing_fees − operating_expenses
"""
from datetime import datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db.models import Count, DecimalField, ExpressionWrapper, F, Sum
from django.db.models.functions import Coalesce, TruncDay, TruncHour, TruncMonth
from django.utils import timezone

from apps.accounts.models import User
from apps.catalog.models import Product
from apps.common.exceptions import DomainError
from apps.common.money import ZERO, q
from apps.common.ordering import alphabetical
from apps.common.permissions import Roles
from apps.expenses.models import Expense
from apps.inventory.models import InventoryMovement
from apps.orders.models import Order, OrderItem
from apps.payments.models import Payment, Refund
from apps.product_requests.models import ProductRequest

CAPTURED = ["paid", "partially_refunded", "refunded"]
TZ = ZoneInfo(settings.BUSINESS_TIME_ZONE)
MONEY = DecimalField(max_digits=14, decimal_places=2)


class Period:
    def __init__(self, start: datetime, end: datetime, granularity: str, label: str):
        self.start, self.end, self.granularity, self.label = start, end, granularity, label

    @property
    def start_date(self):
        return self.start.astimezone(TZ).date()

    @property
    def end_date(self):
        return (self.end - timedelta(microseconds=1)).astimezone(TZ).date()


def parse_period(params) -> Period:
    kind = params.get("period", "month")
    today = timezone.now().astimezone(TZ).date()
    if kind == "custom":
        try:
            d1 = datetime.strptime(params.get("date_from", ""), "%Y-%m-%d").date()
            d2 = datetime.strptime(params.get("date_to", ""), "%Y-%m-%d").date()
        except ValueError:
            raise DomainError("Indica las fechas de inicio y fin en formato AAAA-MM-DD.", code="invalid_period") from None
        if d2 < d1 or (d2 - d1).days > 366 * 3:
            raise DomainError("Rango de fechas no válido (máximo 3 años).", code="invalid_period")
    else:
        days = {"day": 1, "week": 7, "month": 30, "year": 365}.get(kind)
        if days is None:
            raise DomainError("Período desconocido.", code="invalid_period")
        d1, d2 = today - timedelta(days=days - 1), today
    span = (d2 - d1).days + 1
    gran = "hour" if span <= 1 else "day" if span <= 62 else "month"
    start = datetime.combine(d1, time.min, TZ)
    end = datetime.combine(d2 + timedelta(days=1), time.min, TZ)
    return Period(start, end, gran, f"{d1.isoformat()} → {d2.isoformat()}")


def _sum(qs, expr):
    return q(qs.aggregate(v=Coalesce(Sum(expr, output_field=MONEY), ZERO, output_field=MONEY))["v"])


def captured_orders(p: Period):
    return Order.objects.filter(payment_status__in=CAPTURED, paid_at__gte=p.start, paid_at__lt=p.end)


def refunds_in(p: Period):
    return Refund.objects.select_related("order").filter(status=Refund.Status.SUCCEEDED, succeeded_at__gte=p.start, succeeded_at__lt=p.end)


def _refund_split(refunds):
    """Split each refund pro-rata into (tax share, revenue share)."""
    tax = rev = ZERO
    for r in refunds:
        share = (r.order.tax_total / r.order.total) if r.order.total else ZERO
        t = q(r.amount * share)
        tax += t
        rev += r.amount - t
    return q(tax), q(rev)


def cogs_between(start, end) -> Decimal:
    cost = ExpressionWrapper(F("unit_cost") * F("quantity"), output_field=MONEY)
    sold = _sum(InventoryMovement.objects.filter(type="sale_out", created_at__gte=start, created_at__lt=end), cost)  # quantity < 0
    returned = _sum(InventoryMovement.objects.filter(type="return_in", order__isnull=False, created_at__gte=start, created_at__lt=end), cost)
    return q(-sold - returned)


def financial_summary(p: Period) -> dict:
    orders = captured_orders(p)
    gross = _sum(orders, "subtotal")
    discounts = _sum(orders, "discount_total")
    shipping = _sum(orders, "shipping_total")
    tax = _sum(orders, "tax_total")
    refunds = list(refunds_in(p))
    refund_tax, refund_rev = _refund_split(refunds)
    net = q(gross - discounts - refund_rev)
    cogs = cogs_between(p.start, p.end)
    fees = _sum(Payment.objects.filter(status="succeeded", succeeded_at__gte=p.start, succeeded_at__lt=p.end), "fee")
    opex = _sum(Expense.objects.filter(voided_at__isnull=True, date__gte=p.start_date, date__lte=p.end_date)
                .exclude(category__in=Expense.NON_OPERATING), "amount")
    gross_profit = q(net - cogs)
    return {
        "gross_sales": gross, "discounts": discounts, "refunds": refund_rev, "refunds_total": q(sum((r.amount for r in refunds), ZERO)),
        "refund_count": len(refunds), "net_sales": net, "shipping": shipping, "revenue": q(net + shipping),
        "tax_collected": q(tax - refund_tax), "cogs": cogs, "gross_profit": gross_profit,
        "gross_margin_percent": round(float(gross_profit / net * 100), 1) if net else None,
        "processing_fees": fees, "operating_expenses": opex,
        "operating_result": q(gross_profit + shipping - fees - opex),
        "orders": orders.count(),
        "units_sold": OrderItem.objects.filter(order__in=orders).aggregate(u=Coalesce(Sum("quantity"), 0))["u"],
        "average_order_value": q(gross / orders.count()) if orders.count() else ZERO,
    }


def operational_summary(p: Period) -> dict:
    customers = User.objects.filter(role=Roles.CUSTOMER)
    sellable = Product.objects.filter(status=Product.Status.PUBLISHED)
    avail = F("inventory__on_hand") - F("inventory__reserved")
    return {
        "customers_total": customers.count(),
        "customers_new": customers.filter(created_at__gte=p.start, created_at__lt=p.end).count(),
        "products_active": sellable.count(),
        "products_out_of_stock": sellable.annotate(av=avail).filter(av__lte=0).count(),
        "products_low_stock": sellable.annotate(av=avail).filter(av__gt=0, av__lte=F("inventory__min_stock")).count(),
        "requests_pending": ProductRequest.objects.filter(status__in=ProductRequest.ACTIVE).count(),
        "orders_needing_attention": Order.objects.filter(requires_attention=True).count(),
    }


def _trunc(p: Period, field: str):
    fn = {"hour": TruncHour, "day": TruncDay, "month": TruncMonth}[p.granularity]
    return fn(field, tzinfo=TZ)


def _buckets(p: Period) -> list[datetime]:
    out, cur = [], p.start
    while cur < p.end:
        out.append(cur)
        if p.granularity == "hour":
            cur += timedelta(hours=1)
        elif p.granularity == "day":
            cur = datetime.combine(cur.date() + timedelta(days=1), time.min, TZ)
        else:
            cur = datetime(cur.year + (cur.month == 12), cur.month % 12 + 1, 1, tzinfo=TZ)
    if p.granularity == "month":
        out = sorted({datetime(b.year, b.month, 1, tzinfo=TZ) for b in out})
    return out


def _key(dt: datetime, gran: str) -> str:
    dt = dt.astimezone(TZ)
    return dt.strftime({"hour": "%Y-%m-%d %H:00", "day": "%Y-%m-%d", "month": "%Y-%m"}[gran])


def _series(qs, p: Period, field: str, **aggs) -> dict:
    rows = qs.annotate(bucket=_trunc(p, field)).values("bucket").annotate(**aggs)
    return {_key(r["bucket"], p.granularity): r for r in rows}


def timeseries(p: Period) -> list[dict]:
    orders = _series(captured_orders(p), p, "paid_at", sales=Sum("subtotal"), shipping=Sum("shipping_total"), n=Count("id"))
    exp = {}  # expenses are bucketed by their business date
    for e in Expense.objects.filter(voided_at__isnull=True, date__gte=p.start_date, date__lte=p.end_date).exclude(category__in=Expense.NON_OPERATING):
        k = _key(datetime.combine(e.date, time.min, TZ), "day" if p.granularity == "hour" else p.granularity)
        exp[k] = exp.get(k, ZERO) + e.amount
    cost = ExpressionWrapper(F("unit_cost") * F("quantity"), output_field=MONEY)
    cogs = _series(InventoryMovement.objects.filter(type__in=["sale_out", "return_in"], created_at__gte=p.start, created_at__lt=p.end)
                   .exclude(type="return_in", order__isnull=True), p, "created_at", c=Sum(cost))
    customers = _series(User.objects.filter(role=Roles.CUSTOMER, created_at__gte=p.start, created_at__lt=p.end), p, "created_at", n=Count("id"))
    base_customers = User.objects.filter(role=Roles.CUSTOMER, created_at__lt=p.start).count()
    out, running = [], base_customers
    for b in _buckets(p):
        k = _key(b, p.granularity)
        o = orders.get(k, {})
        sales = q(o.get("sales") or ZERO)
        c = q(-(cogs.get(k, {}).get("c") or ZERO))
        new_c = customers.get(k, {}).get("n", 0)
        running += new_c
        ek = k if p.granularity != "hour" else None
        out.append({
            "bucket": k, "sales": sales, "shipping": q(o.get("shipping") or ZERO), "orders": o.get("n", 0),
            "cogs": c, "gross_profit": q(sales - c), "expenses": q(exp.get(ek, ZERO)) if ek else ZERO,
            "new_customers": new_c, "customers_total": running,
        })
    return out


def product_sales(p: Period, *, category=None, product=None, sku=None):
    qs = OrderItem.objects.filter(order__payment_status__in=CAPTURED, order__paid_at__gte=p.start, order__paid_at__lt=p.end)
    if category:
        qs = qs.filter(product__category_id=category)
    if product:
        qs = qs.filter(product__public_id=product)
    if sku:
        qs = qs.filter(sku__iexact=sku)
    return qs.values("product_id", "sku", "product_name", "category_name").annotate(
        units=Sum("quantity"), sales=Sum("line_subtotal"),
        cost=Sum(ExpressionWrapper(F("unit_cost") * F("quantity"), output_field=MONEY)),
    )


def sales_by_category(p: Period) -> list[dict]:
    rows = (OrderItem.objects.filter(order__payment_status__in=CAPTURED, order__paid_at__gte=p.start, order__paid_at__lt=p.end)
            .values("category_name").annotate(units=Sum("quantity"), sales=Sum("line_subtotal")).order_by("-sales"))
    return [{"category": r["category_name"], "units": r["units"], "sales": q(r["sales"])} for r in rows]


def orders_by_status(p: Period) -> list[dict]:
    rows = Order.objects.filter(created_at__gte=p.start, created_at__lt=p.end).values("payment_status").annotate(n=Count("id"))
    return [{"status": r["payment_status"], "count": r["n"]} for r in rows]


def inventory_evolution(p: Period) -> list[dict]:
    """Total units on hand at the end of each bucket, rebuilt backwards from today's stock using the movement ledger."""
    from apps.inventory.models import Inventory

    current = Inventory.objects.aggregate(t=Coalesce(Sum("on_hand"), 0))["t"]
    on_hand_types = ["purchase_in", "sale_out", "sale_in_person", "return_in", "damage_out", "loss_out", "adjustment"]
    after = InventoryMovement.objects.filter(type__in=on_hand_types, created_at__gte=p.end).aggregate(t=Coalesce(Sum("quantity"), 0))["t"]
    deltas = _series(InventoryMovement.objects.filter(type__in=on_hand_types, created_at__gte=p.start, created_at__lt=p.end),
                     p, "created_at", d=Sum("quantity"))
    level = current - after
    buckets = _buckets(p)
    out = []
    for b in reversed(buckets):
        k = _key(b, p.granularity)
        out.append({"bucket": k, "units_on_hand": level})
        level -= deltas.get(k, {}).get("d", 0) or 0
    return list(reversed(out))


def dashboard(params) -> dict:
    p = parse_period(params)
    from apps.catalog.views import popular

    sales = list(product_sales(p))
    top = sorted(sales, key=lambda r: (-r["units"], r["product_name"]))[:10]
    sold_ids = {r["product_id"]: r["units"] for r in sales}
    published = Product.objects.filter(status=Product.Status.PUBLISHED).order_by(alphabetical())
    bottom = sorted(({"product_name": x.name, "sku": x.sku, "units": sold_ids.get(x.pk, 0)} for x in published),
                    key=lambda r: (r["units"], r["product_name"]))[:10]
    pop = popular(Product.objects.filter(status=Product.Status.PUBLISHED), p.start, limit=10)
    return {
        "period": {"label": p.label, "start": p.start, "end": p.end, "granularity": p.granularity},
        "kpis": {**financial_summary(p), **operational_summary(p)},
        "series": timeseries(p),
        "sales_by_category": sales_by_category(p),
        "top_products": [{"name": r["product_name"], "sku": r["sku"], "units": r["units"], "sales": q(r["sales"])} for r in top],
        "bottom_products": [{"name": r["product_name"], "sku": r["sku"], "units": r["units"]} for r in bottom],
        "popular_products": [{"name": x.name, "sku": x.sku, "score": x.score, "views": x.v, "requests": x.r, "units": x.s} for x in pop],
        "orders_by_status": orders_by_status(p),
        "inventory_evolution": inventory_evolution(p),
        "definitions": __doc__,
    }


__all__ = ["dashboard", "financial_summary", "parse_period"]
