"""Transactional email with branded templates, deduplication and bounded retries."""
import logging
import uuid

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.db import IntegrityError, transaction
from django.template.loader import render_to_string
from django.utils import timezone
from django.utils.safestring import mark_safe

from .models import Notification

logger = logging.getLogger(__name__)

SUBJECTS = {
    "welcome": "Te damos la bienvenida a Yalinnette Beauty",
    "verify_email": "Verifica tu correo — Yalinnette Beauty",
    "register_existing": "Ayuda para entrar — Yalinnette Beauty",
    "password_reset": "Cambia tu contraseña — Yalinnette Beauty",  # nosec B105 - email subject
    "password_changed": "Tu contraseña se cambió — Yalinnette Beauty",  # nosec B105 - email subject
    "security_alert": "Alerta de seguridad — Yalinnette Beauty",
    "email_change": "Confirma tu correo nuevo — Yalinnette Beauty",
    "admin_invite": "Te invitaron a Yalinnette Beauty Admin",
    "order_confirmation": "Recibimos tu orden — Yalinnette Beauty",
    "payment_confirmation": "Pago confirmado — Yalinnette Beauty",
    "order_update": "Tu orden se actualizó — Yalinnette Beauty",
    "refund": "Reembolso procesado — Yalinnette Beauty",
    "back_in_stock": "Ya está disponible en Yalinnette Beauty",
}


def send_email(template: str, to_email: str, context: dict, *, user=None, dedupe_key: str | None = None) -> Notification | None:
    dedupe_key = dedupe_key or f"{template}:{to_email}:{uuid.uuid4().hex}"
    try:
        with transaction.atomic():
            notification = Notification.objects.create(
                user=user, to_email=to_email, template=template, subject=SUBJECTS[template], dedupe_key=dedupe_key
            )
    except IntegrityError:
        notification = Notification.objects.get(dedupe_key=dedupe_key)
        if notification.status == "sent" or notification.attempts >= settings.EMAIL_MAX_ATTEMPTS:
            return notification  # already delivered (or gave up): never send twice
    ctx = {"brand": settings.BRAND, "frontend_url": settings.FRONTEND_URL, "subject": notification.subject, **context}
    deliver(notification, ctx)
    return notification


def deliver(notification: Notification, ctx: dict):
    text = render_to_string(f"emails/{notification.template}.txt", ctx)
    body = mark_safe(render_to_string(f"emails/{notification.template}.html", ctx))  # noqa: S308  # nosec B308 B703 - autoescaped template output
    html = render_to_string("emails/base.html", {**ctx, "body": body})
    while notification.attempts < settings.EMAIL_MAX_ATTEMPTS and notification.status != "sent":
        notification.attempts += 1
        try:
            msg = EmailMultiAlternatives(notification.subject, text, settings.DEFAULT_FROM_EMAIL, [notification.to_email])
            msg.attach_alternative(html, "text/html")
            msg.send()
            notification.status = "sent"
            notification.sent_at = timezone.now()
            notification.last_error = ""
        except Exception as exc:  # network/SES errors: retry a bounded number of times
            notification.status = "failed"
            notification.last_error = type(exc).__name__
            logger.warning("email delivery failed template=%s attempt=%s", notification.template, notification.attempts)
    notification.save()
