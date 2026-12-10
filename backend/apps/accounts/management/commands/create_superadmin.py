"""Create the first SUPER_ADMIN interactively (no default credentials ever exist)."""
import getpass

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from apps.accounts.models import AdminProfile, User
from apps.audit.services import audit


class Command(BaseCommand):
    help = "Create a SUPER_ADMIN account. MFA enrolment is required at first sign-in."

    def add_arguments(self, parser):
        parser.add_argument("--email", required=True)
        parser.add_argument("--first-name", required=True)
        parser.add_argument("--last-name", required=True)
        parser.add_argument("--password-env", help="Read the password from this environment variable (CI/automation).")

    def handle(self, *args, **o):
        import os

        email = o["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise CommandError("An account with this email already exists.")
        password = os.environ.get(o["password_env"], "") if o.get("password_env") else getpass.getpass("Password: ")
        if not o.get("password_env") and password != getpass.getpass("Confirm password: "):
            raise CommandError("Passwords do not match.")
        probe = User(email=email, first_name=o["first_name"], last_name=o["last_name"])
        try:
            validate_password(password, probe)
        except ValidationError as e:
            raise CommandError(" ".join(e.messages)) from None
        user = User.objects.create_superuser(email=email, password=password, first_name=o["first_name"], last_name=o["last_name"])
        AdminProfile.objects.create(user=user)
        audit("admin.superadmin_created", actor=None, resource=user, changes={"via": "management command"})
        self.stdout.write(self.style.SUCCESS(f"SUPER_ADMIN {email} created. Sign in at /admin/login and enrol MFA."))
