from django.core.management.base import BaseCommand

from apps.orders.services import expire_due_orders


class Command(BaseCommand):
    help = "Cancel unpaid orders whose inventory reservation expired (schedule every 5 minutes)."

    def handle(self, *args, **options):
        n = expire_due_orders()
        self.stdout.write(f"expired_orders={n}")
