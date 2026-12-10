"""Creates (or resets) the accounts used by Playwright E2E tests. Refuses to run unless DEBUG is on."""

import os

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.accounts.models import User
from apps.common.permissions import Roles


class Command(BaseCommand):
    help = "DEBUG only: create a verified E2E customer and an E2E admin without MFA (password from E2E_PASSWORD)."

    def handle(self, *args, **opts):
        if not settings.DEBUG:
            raise CommandError("Refusing to create E2E accounts when DEBUG is off.")
        password = os.environ.get("E2E_PASSWORD", "")
        if len(password) < 12:
            raise CommandError("Set E2E_PASSWORD (12+ chars) in the environment.")
        for email, role in (("e2e.pw.customer@example.test", Roles.CUSTOMER), ("e2e.pw.admin@example.test", Roles.ADMIN)):
            user = User.objects.filter(email=email).first() or User.objects.create_user(email=email, password=None, first_name="E2E", last_name=role.title())
            user.role = role
            user.email_verified = True
            user.terms_accepted_at = user.terms_accepted_at or timezone.now()
            user.blocked_at, user.is_active = None, True
            user.set_password(password)
            user.save()
            user.sessions.update(revoked_at=timezone.now())
        self.stdout.write("e2e users ready")
