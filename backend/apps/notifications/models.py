from django.conf import settings
from django.db import models

from apps.common.models import TimeStampedModel


class Notification(TimeStampedModel):
    STATUS = [("pending", "Pendiente"), ("sent", "Enviado"), ("failed", "Fallido")]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="notifications")
    to_email = models.EmailField()
    template = models.CharField(max_length=60)
    subject = models.CharField(max_length=200)
    dedupe_key = models.CharField(max_length=200, unique=True)  # prevents duplicate sends
    status = models.CharField(max_length=10, choices=STATUS, default="pending", db_index=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    last_error = models.CharField(max_length=300, blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)
