"""Report catalogue. Every report returns {title, columns, rows, totals, kpis} built from live data."""
from datetime import datetime
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db.models import Count, Q, Sum

from apps.accounts.models import User
from apps.catalog.models import Product
from apps.common.money import ZERO, q
from apps.common.ordering import alphabetical
from apps.common.permissions import Roles
from apps.expenses.models import Expense
from apps.inventory.models import InventoryMovement
from apps.orders.models import Order
from apps.payments.models import Payment, Refund
from apps.product_requests.models import ProductRequest

from . import metrics

TZ = ZoneInfo(settings.BUSINESS_TIME_ZONE)
REPORTS = {}


def report(key, title, filters=()):
    def wrap(fn):
        REPORTS[key] = {"key": key, "title": title, "filters": list(filters), "fn": fn}
        return fn
    return wrap


def col(key, label, kind="text"):
    return {"key": key, "label": label, "type": kind}


def local(dt):
    return dt.astimezone(TZ).strftime("%Y-%m-%d %H:%M") if isinstance(dt, datetime) else (dt.isoformat() if dt else "")


def total_of(rows, *keys):
    out = {}
    for k in keys:
        values = [r[k] for r in rows]
        out[k] = sum(values) if all(isinstance(v, int) for v in values) else q(sum(values, ZERO))
    return out


PERIOD = ("period",)
PRODUCT_FILTERS = ("period", "category", "product", "sku")


def _product_rows(p, f, *, reverse):
    sales = {r["product_id"]: r for r in metrics.product_sales(p, category=f.get("category"), product=f.get("product"), sku=f.get("sku"))}
    products = Product.objects.exclude(status=Product.Status.ARCHIVED).select_related("category")
    if f.get("category"):
        products = products.filter(category_id=f["category"])
    if f.get("product"):
        products = products.filter(public_id=f["product"])
    if f.get("sku"):
        products = products.filter(sku__iexact=f["sku"])
    rows = []
    for prod in products:
        s = sales.get(prod.pk, {})
        sales_amt, cost = q(s.get("sales") or ZERO), q(s.get("cost") or ZERO)
        rows.append({"sku": prod.sku, "name": prod.name, "category": prod.category.name, "units": s.get("units") or 0,
                     "sales": sales_amt, "cogs": cost, "gross_profit": q(sales_amt - cost)})
    rows.sort(key=lambda r: (r["units"], r["name"]) if not reverse else (-r["units"], r["name"]))
    return rows


PRODUCT_COLS = [col("sku", "SKU"), col("name", "Producto"), col("category", "Categoría"), col("units", "Unidades", "int"),
                col("sales", "Ventas", "money"), col("cogs", "COGS", "money"), col("gross_profit", "Ganancia bruta", "money")]


@report("sales", "Ventas", ("period", "category", "status"))
def r_sales(p, f):
    qs = metrics.captured_orders(p).order_by("paid_at")
    if f.get("status"):
        qs = qs.filter(fulfillment_status=f["status"])
    if f.get("category"):
        qs = qs.filter(items__product__category_id=f["category"]).distinct()
    rows = [{"number": o.number, "paid_at": local(o.paid_at), "customer": o.customer_name, "subtotal": o.subtotal,
             "discount": o.discount_total, "shipping": o.shipping_total, "tax": o.tax_total, "total": o.total,
             "refunded": o.refunded_total, "status": o.display_status} for o in qs]
    cols = [col("number", "Orden"), col("paid_at", "Pagada el", "datetime"), col("customer", "Clienta"), col("subtotal", "Subtotal", "money"),
            col("discount", "Descuentos", "money"), col("shipping", "Envío", "money"), col("tax", "IVU", "money"),
            col("total", "Total", "money"), col("refunded", "Reembolsada", "money"), col("status", "Estado")]
    return cols, rows, total_of(rows, "subtotal", "discount", "shipping", "tax", "total", "refunded"), metrics.financial_summary(p)


@report("top_products", "Productos más vendidos", PRODUCT_FILTERS)
def r_top(p, f):
    rows = [r for r in _product_rows(p, f, reverse=True) if r["units"] > 0]
    return PRODUCT_COLS, rows, total_of(rows, "units", "sales", "cogs", "gross_profit"), {}


@report("bottom_products", "Productos menos vendidos", PRODUCT_FILTERS)
def r_bottom(p, f):
    rows = _product_rows(p, f, reverse=False)
    return PRODUCT_COLS, rows, total_of(rows, "units", "sales", "cogs", "gross_profit"), {}


@report("popular_products", "Productos más populares", PERIOD)
def r_popular(p, f):
    from apps.catalog.views import popular

    rows = [{"sku": x.sku, "name": x.name, "views": x.v, "requests": x.r, "units": x.s, "score": x.score}
            for x in popular(Product.objects.filter(status=Product.Status.PUBLISHED), p.start, limit=100)]
    cols = [col("sku", "SKU"), col("name", "Producto"), col("views", "Vistas", "int"), col("requests", "Solicitudes", "int"),
            col("units", "Unidades vendidas", "int"), col("score", "Puntuación", "int")]
    return cols, rows, {}, {"formula": "vistas + 3 × solicitudes + 5 × unidades vendidas"}


@report("revenue", "Ingresos por período", PERIOD)
def r_revenue(p, f):
    rows = [{"bucket": s["bucket"], "orders": s["orders"], "sales": s["sales"], "shipping": s["shipping"],
             "cogs": s["cogs"], "gross_profit": s["gross_profit"]} for s in metrics.timeseries(p)]
    cols = [col("bucket", "Período"), col("orders", "Órdenes", "int"), col("sales", "Ventas brutas", "money"),
            col("shipping", "Envío", "money"), col("cogs", "COGS", "money"), col("gross_profit", "Ganancia bruta", "money")]
    return cols, rows, total_of(rows, "orders", "sales", "shipping", "cogs", "gross_profit"), metrics.financial_summary(p)


@report("expenses", "Gastos operacionales", ("period", "expense_category"))
def r_expenses(p, f):
    qs = Expense.objects.filter(voided_at__isnull=True, date__gte=p.start_date, date__lte=p.end_date).select_related("created_by")
    if f.get("expense_category"):
        qs = qs.filter(category=f["expense_category"])
    rows = [{"date": e.date.isoformat(), "concept": e.concept, "category": e.get_category_display(), "reference": e.reference,
             "amount": e.amount, "operating": "No (costo de ventas)" if e.category in Expense.NON_OPERATING else "Sí",
             "created_by": e.created_by.email} for e in qs.order_by("date")]
    cols = [col("date", "Fecha", "date"), col("concept", "Concepto"), col("category", "Categoría"), col("reference", "Referencia"),
            col("amount", "Cantidad", "money"), col("operating", "Operacional"), col("created_by", "Registrado por")]
    return cols, rows, total_of(rows, "amount"), {}


def _movement_report(p, f, types):
    qs = InventoryMovement.objects.filter(type__in=types, created_at__gte=p.start, created_at__lt=p.end).select_related("product", "created_by", "order")
    if f.get("movement_type") in types:
        qs = qs.filter(type=f["movement_type"])
    if f.get("product"):
        qs = qs.filter(product__public_id=f["product"])
    if f.get("sku"):
        qs = qs.filter(product__sku__iexact=f["sku"])
    if f.get("category"):
        qs = qs.filter(product__category_id=f["category"])
    rows = [{"created_at": local(m.created_at), "sku": m.product.sku, "product": m.product.name, "type": m.get_type_display(),
             "quantity": abs(m.quantity), "before": m.on_hand_before, "after": m.on_hand_after,
             "unit_cost": m.unit_cost or ZERO, "value": q((m.unit_cost or ZERO) * abs(m.quantity)),
             "reference": m.order.number if m.order else m.reference, "reason": m.reason,
             "user": m.created_by.email if m.created_by else "system"} for m in qs.order_by("created_at")]
    cols = [col("created_at", "Fecha", "datetime"), col("sku", "SKU"), col("product", "Producto"), col("type", "Tipo"),
            col("quantity", "Cant.", "int"), col("before", "Antes", "int"), col("after", "Después", "int"),
            col("unit_cost", "Costo unitario", "money"), col("value", "Valor", "money"), col("reference", "Referencia"),
            col("reason", "Motivo"), col("user", "Usuario")]
    return cols, rows, total_of(rows, "quantity", "value"), {}


MOVE_FILTERS = ("period", "movement_type", "product", "sku", "category")


@report("inventory_in", "Entradas de inventario", MOVE_FILTERS)
def r_inv_in(p, f):
    return _movement_report(p, f, ["purchase_in", "return_in", "adjustment"])


@report("inventory_out", "Salidas de inventario", MOVE_FILTERS)
def r_inv_out(p, f):
    return _movement_report(p, f, ["sale_out", "sale_in_person", "damage_out", "loss_out"])


def _stock_rows(f, predicate=None):
    qs = Product.objects.exclude(status=Product.Status.ARCHIVED).select_related("category", "inventory").order_by(alphabetical())
    if f.get("category"):
        qs = qs.filter(category_id=f["category"])
    if f.get("sku"):
        qs = qs.filter(sku__iexact=f["sku"])
    rows = []
    for x in qs:
        inv = x.inventory
        if predicate and not predicate(x, inv):
            continue
        rows.append({"sku": x.sku, "name": x.name, "category": x.category.name, "status": x.status, "on_hand": inv.on_hand,
                     "reserved": inv.reserved, "available": inv.available, "min_stock": inv.min_stock, "unit_cost": x.unit_cost,
                     "price": x.price, "cost_value": q(x.unit_cost * inv.on_hand), "retail_value": q(x.price * inv.on_hand)})
    return rows


STOCK_COLS = [col("sku", "SKU"), col("name", "Producto"), col("category", "Categoría"), col("status", "Estado"),
              col("on_hand", "En existencia", "int"), col("reserved", "Reservado", "int"), col("available", "Disponible", "int"),
              col("min_stock", "Mín.", "int")]
VALUE_COLS = [col("unit_cost", "Costo unitario", "money"), col("price", "Precio", "money"), col("cost_value", "Valor al costo", "money"),
              col("retail_value", "Valor de venta", "money")]


@report("inventory_general", "Inventario general", ("category", "sku"))
def r_inv_general(p, f):
    rows = _stock_rows(f)
    return STOCK_COLS, rows, total_of(rows, "on_hand", "reserved", "available"), {}


@report("inventory_valued", "Valor del inventario", ("category", "sku"))
def r_inv_valued(p, f):
    rows = _stock_rows(f)
    return STOCK_COLS + VALUE_COLS, rows, total_of(rows, "on_hand", "cost_value", "retail_value"), {}


@report("low_stock", "Quedan pocos", ("category",))
def r_low(p, f):
    rows = _stock_rows(f, lambda x, inv: 0 < inv.available <= inv.min_stock)
    return STOCK_COLS, rows, total_of(rows, "available"), {}


@report("out_of_stock", "Agotados", ("category",))
def r_out(p, f):
    rows = _stock_rows(f, lambda x, inv: inv.available <= 0 and x.status == Product.Status.PUBLISHED)
    active_requests = dict(ProductRequest.objects.filter(status__in=ProductRequest.ACTIVE).values_list("product__sku").annotate(n=Count("id")))
    for r in rows:
        r["requests"] = active_requests.get(r["sku"], 0)
    return STOCK_COLS + [col("requests", "Solicitudes activas", "int")], rows, total_of(rows, "requests"), {}


@report("profitability", "Rentabilidad", ("period", "category"))
def r_profit(p, f):
    s = metrics.financial_summary(p)
    lines = [("Ventas brutas", s["gross_sales"]), ("Descuentos", -s["discounts"]), ("Reembolsos (sin IVU)", -s["refunds"]),
             ("Ventas netas", s["net_sales"]), ("Costo de mercancía vendida", -s["cogs"]), ("Ganancia bruta", s["gross_profit"]),
             ("Envío cobrado", s["shipping"]), ("Comisiones de Stripe", -s["processing_fees"]),
             ("Gastos operacionales", -s["operating_expenses"]), ("Resultado operacional (estimado)", s["operating_result"]),
             ("IVU cobrado (por pagar, no es ingreso)", s["tax_collected"])]
    rows = [{"line": a, "amount": q(b)} for a, b in lines]
    by_cat = [{"line": f"  Categoría: {c['category']}", "amount": c["sales"]} for c in metrics.sales_by_category(p)
              if not f.get("category")]
    return [col("line", "Línea"), col("amount", "Cantidad", "money")], rows + by_cat, {}, s


@report("orders", "Órdenes", ("period", "status"))
def r_orders(p, f):
    qs = Order.objects.filter(created_at__gte=p.start, created_at__lt=p.end).prefetch_related("items")
    if f.get("status"):
        qs = qs.filter(Q(payment_status=f["status"]) | Q(fulfillment_status=f["status"]))
    rows = [{"number": o.number, "created_at": local(o.created_at), "customer": o.customer_name, "email": o.customer_email,
             "items": sum(i.quantity for i in o.items.all()), "total": o.total, "payment": o.get_payment_status_display(),
             "fulfillment": o.get_fulfillment_status_display(), "delivery": o.get_delivery_method_display()} for o in qs.order_by("created_at")]
    cols = [col("number", "Orden"), col("created_at", "Creada", "datetime"), col("customer", "Clienta"), col("email", "Correo"),
            col("items", "Unidades", "int"), col("total", "Total", "money"), col("payment", "Pago"), col("fulfillment", "Entrega"),
            col("delivery", "Entrega")]
    return cols, rows, total_of(rows, "items", "total"), {}


@report("transactions", "Transacciones de pago", ("period", "status"))
def r_tx(p, f):
    qs = Payment.objects.filter(created_at__gte=p.start, created_at__lt=p.end).select_related("order")
    if f.get("status"):
        qs = qs.filter(status=f["status"])
    rows = [{"created_at": local(x.created_at), "order": x.order.number, "payment_intent": x.stripe_payment_intent_id,
             "status": x.status, "amount": x.amount, "fee": x.fee or ZERO, "net": q(x.amount - (x.fee or ZERO)),
             "card": f"{x.card_brand} {x.card_last4}".strip(), "mode": "live" if x.livemode else "test"} for x in qs.order_by("created_at")]
    cols = [col("created_at", "Fecha", "datetime"), col("order", "Orden"), col("payment_intent", "Stripe PaymentIntent"),
            col("status", "Estado"), col("amount", "Cantidad", "money"), col("fee", "Comisión", "money"), col("net", "Neto", "money"),
            col("card", "Tarjeta"), col("mode", "Modo")]
    return cols, rows, total_of(rows, "amount", "fee", "net"), {}


@report("stripe_fees", "Comisiones de Stripe", PERIOD)
def r_fees(p, f):
    qs = Payment.objects.filter(status="succeeded", succeeded_at__gte=p.start, succeeded_at__lt=p.end).select_related("order")
    rows = [{"date": local(x.succeeded_at), "order": x.order.number, "amount": x.amount, "fee": x.fee or ZERO,
             "fee_percent": round(float((x.fee or 0) / x.amount * 100), 2) if x.amount else 0} for x in qs.order_by("succeeded_at")]
    cols = [col("date", "Fecha", "datetime"), col("order", "Orden"), col("amount", "Cobrado", "money"), col("fee", "Comisión", "money"),
            col("fee_percent", "Comisión %", "percent")]
    return cols, rows, total_of(rows, "amount", "fee"), {}


@report("refunds", "Reembolsos", ("period", "status"))
def r_refunds(p, f):
    qs = Refund.objects.filter(created_at__gte=p.start, created_at__lt=p.end).select_related("order", "created_by")
    if f.get("status"):
        qs = qs.filter(status=f["status"])
    rows = [{"created_at": local(r.created_at), "order": r.order.number, "amount": r.amount, "status": r.status, "reason": r.reason,
             "restock": "Sí" if r.restock else "No", "by": r.created_by.email if r.created_by else "Stripe/sistema"} for r in qs.order_by("created_at")]
    cols = [col("created_at", "Fecha", "datetime"), col("order", "Orden"), col("amount", "Cantidad", "money"), col("status", "Estado"),
            col("reason", "Motivo"), col("restock", "Devuelto al inventario"), col("by", "Por")]
    return cols, rows, total_of(rows, "amount"), {}


@report("customers", "Clientas", ("period", "status"))
def r_customers(p, f):
    qs = User.objects.filter(role=Roles.CUSTOMER).annotate(
        n=Count("orders", filter=Q(orders__payment_status__in=metrics.CAPTURED), distinct=True),
        spent=Sum("orders__total", filter=Q(orders__payment_status__in=metrics.CAPTURED)),
    )
    if f.get("period_scope") != "all":
        qs = qs.filter(created_at__gte=p.start, created_at__lt=p.end)
    if f.get("status") == "blocked":
        qs = qs.filter(blocked_at__isnull=False)
    rows = [{"name": u.full_name, "email": u.email, "registered": local(u.created_at), "verified": "Sí" if u.email_verified else "No",
             "status": "Bloqueado" if u.blocked_at else "Activa", "orders": u.n, "spent": q(u.spent or ZERO)} for u in qs.order_by("created_at")]
    cols = [col("name", "Nombre"), col("email", "Correo"), col("registered", "Registro", "datetime"), col("verified", "Verified"),
            col("status", "Estado"), col("orders", "Órdenes", "int"), col("spent", "Total gastado", "money")]
    return cols, rows, total_of(rows, "orders", "spent"), {}


@report("product_requests", "Solicitudes de productos", ("period", "status", "product"))
def r_requests(p, f):
    qs = ProductRequest.objects.filter(created_at__gte=p.start, created_at__lt=p.end).select_related("customer", "product")
    if f.get("status"):
        qs = qs.filter(status=f["status"])
    if f.get("product"):
        qs = qs.filter(product__public_id=f["product"])
    rows = [{"created_at": local(r.created_at), "sku": r.product.sku, "product": r.product.name, "customer": r.customer.full_name,
             "email": r.customer.email, "quantity": r.quantity, "status": r.status, "notified_at": local(r.notified_at)}
            for r in qs.order_by("created_at")]
    cols = [col("created_at", "Fecha", "datetime"), col("sku", "SKU"), col("product", "Producto"), col("customer", "Clienta"),
            col("email", "Correo"), col("quantity", "Cant.", "int"), col("status", "Estado"), col("notified_at", "Notificada", "datetime")]
    return cols, rows, total_of(rows, "quantity"), {}


def run(key: str, params) -> dict:
    spec = REPORTS[key]
    p = metrics.parse_period(params)
    filters = {k: v for k, v in params.items() if k in {"category", "product", "sku", "status", "movement_type", "expense_category", "period_scope"} and v}
    for k in ("category",):
        if k in filters and not str(filters[k]).isdigit():
            filters.pop(k)
    columns, rows, totals, kpis = spec["fn"](p, filters)
    return {"key": key, "title": spec["title"], "period": p.label, "filters": filters, "columns": columns, "rows": rows,
            "totals": totals, "kpis": kpis, "row_count": len(rows)}
