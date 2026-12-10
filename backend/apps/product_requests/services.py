from django.utils import timezone

from apps.catalog.serializers import availability_of
from apps.notifications.services import send_email

from .models import ProductRequest


def mark_available_if_restocked(product) -> int:
    product.inventory.refresh_from_db()
    if availability_of(product) in ("in_stock", "low_stock"):
        return ProductRequest.objects.filter(product=product, status=ProductRequest.Status.PENDING).update(
            status=ProductRequest.Status.AVAILABLE, updated_at=timezone.now()
        )
    return 0


def notify_customers(product, *, only_ids=None) -> int:
    qs = ProductRequest.objects.select_related("customer").filter(product=product, status__in=ProductRequest.ACTIVE)
    if only_ids:
        qs = qs.filter(pk__in=only_ids)
    sent = 0
    for req in qs:
        send_email("back_in_stock", req.customer.email, {"first_name": req.customer.first_name, "product_name": product.name,
                   "product_slug": product.slug}, user=req.customer, dedupe_key=f"back_in_stock:{req.pk}")
        req.status, req.notified_at = ProductRequest.Status.NOTIFIED, timezone.now()
        req.save(update_fields=["status", "notified_at", "updated_at"])
        sent += 1
    return sent
