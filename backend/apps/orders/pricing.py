"""Server-authoritative pricing. The browser never sends prices, taxes or totals."""
from dataclasses import dataclass, field
from decimal import Decimal

from apps.catalog.serializers import availability_of
from apps.commerce.models import StoreSettings
from apps.common.money import ZERO, q


@dataclass
class Line:
    product: object
    quantity: int
    unit_price: Decimal
    line_subtotal: Decimal
    line_tax: Decimal = ZERO
    problem: str | None = None


@dataclass
class Quote:
    lines: list[Line]
    delivery_method: str
    subtotal: Decimal = ZERO
    discount_total: Decimal = ZERO
    shipping_total: Decimal = ZERO
    tax_total: Decimal = ZERO
    tax_rate_percent: Decimal = ZERO
    total: Decimal = ZERO
    problems: list[str] = field(default_factory=list)


def build_quote(items, delivery_method: str = "pickup") -> Quote:
    """items: iterable of (product, quantity) with product.inventory and category loaded."""
    settings_ = StoreSettings.load()
    lines: list[Line] = []
    for product, qty in items:
        price = q(product.price)
        line = Line(product=product, quantity=qty, unit_price=price, line_subtotal=q(price * qty))
        availability = availability_of(product)
        if availability == "unavailable":
            line.problem = "Este producto no está a la venta."
        elif availability == "out_of_stock":
            line.problem = "Este producto está agotado."
        elif product.inventory.available < qty:
            line.problem = f"Solo hay {product.inventory.available} unidad(es) disponible(s)."
        lines.append(line)

    quote = Quote(lines=lines, delivery_method=delivery_method)
    quote.subtotal = q(sum((ln.line_subtotal for ln in lines), ZERO))
    quote.problems = [f"{ln.product.name}: {ln.problem}" for ln in lines if ln.problem]

    if delivery_method == "shipping":
        if not settings_.shipping_enabled:
            quote.problems.append("El envío no está disponible en este momento.")
        threshold = settings_.free_shipping_threshold
        free = threshold is not None and quote.subtotal >= threshold
        quote.shipping_total = ZERO if free or not lines else q(settings_.shipping_flat_fee)
    elif delivery_method == "pickup":
        if not settings_.pickup_enabled:
            quote.problems.append("El recogido no está disponible en este momento.")
    else:
        quote.problems.append("Elige un método de entrega.")

    if settings_.tax_enabled and settings_.tax_rate_percent > 0:
        rate = settings_.tax_rate_percent / Decimal(100)
        quote.tax_rate_percent = settings_.tax_rate_percent
        for ln in lines:
            ln.line_tax = q(ln.line_subtotal * rate) if ln.product.taxable else ZERO
        shipping_tax = q(quote.shipping_total * rate) if settings_.tax_applies_to_shipping else ZERO
        quote.tax_total = q(sum((ln.line_tax for ln in lines), ZERO) + shipping_tax)

    quote.total = q(quote.subtotal - quote.discount_total + quote.shipping_total + quote.tax_total)
    return quote


def quote_to_dict(quote: Quote) -> dict:
    return {
        "delivery_method": quote.delivery_method,
        "subtotal": str(quote.subtotal),
        "discount_total": str(quote.discount_total),
        "shipping_total": str(quote.shipping_total),
        "tax_total": str(quote.tax_total),
        "tax_rate_percent": str(quote.tax_rate_percent),
        "total": str(quote.total),
        "problems": quote.problems,
    }
