from zoneinfo import ZoneInfo

from django.conf import settings
from reportlab.lib.units import inch

from apps.common.pdf import BODY, H1, H2, SMALL, Paragraph, Spacer, build_pdf, local_now_str, table


def _money(v) -> str:
    return f"${v:,.2f}"


def receipt_pdf(order) -> bytes:
    tz = ZoneInfo(settings.BUSINESS_TIME_ZONE)
    paid = order.paid_at.astimezone(tz).strftime("%Y-%m-%d %H:%M") if order.paid_at else "—"
    payment = order.payments.filter(status="succeeded").first()
    story = [
        Paragraph(f"Recibo — Orden {order.number}", H1),
        Paragraph(f"Customer: {order.customer_name} ({order.customer_email})", BODY),
        Paragraph(f"Order date: {order.created_at.astimezone(tz).strftime('%Y-%m-%d %H:%M')} · Paid: {paid}", BODY),
        Paragraph(f"Payment status: {order.get_payment_status_display()} · Delivery: {order.get_delivery_method_display()}", BODY),
    ]
    if payment and payment.card_last4:
        story.append(Paragraph(f"Pagado con {payment.card_brand.title()} •••• {payment.card_last4}", BODY))
    rows = [["SKU", "Producto", "Cant.", "Precio unitario", "Subtotal"]]
    for i in order.items.all():
        rows.append([i.sku, i.product_name, str(i.quantity), _money(i.unit_price), _money(i.line_subtotal)])
    story += [Spacer(1, 10), table(rows, [1.1 * inch, 3.2 * inch, 0.5 * inch, 1 * inch, 1.1 * inch]), Spacer(1, 8)]
    totals = [["Subtotal", _money(order.subtotal)]]
    if order.discount_total:
        totals.append(["Descuentos", "-" + _money(order.discount_total)])
    totals.append(["Envío", _money(order.shipping_total)])
    totals.append([f"IVU ({order.tax_rate_percent}%)", _money(order.tax_total)])
    totals.append(["Total", _money(order.total)])
    if order.refunded_total:
        totals.append(["Reembolsada", "-" + _money(order.refunded_total)])
    story += [table(totals, [5.8 * inch, 1.1 * inch], header=False, total_row=not order.refunded_total)]
    story += [Spacer(1, 14), Paragraph("Gracias por comprar en Yalinnette Beauty.", H2),
              Paragraph(f"Generado {local_now_str()}. Conserva este recibo para devoluciones o reclamaciones de garantía.", SMALL)]
    return build_pdf(story, subtitle=f"Recibo {order.number}")
