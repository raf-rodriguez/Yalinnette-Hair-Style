"""DEVELOPMENT ONLY: creates a small catalogue so the portals can be exercised locally.
Refuses to run unless DEBUG is on. Product photos are plain branded placeholders — replace with real photography."""
import io
from decimal import Decimal

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone
from PIL import Image, ImageDraw

from apps.catalog.models import Category, Product, ProductImage
from apps.inventory.models import Inventory
from apps.inventory.services import record_manual_movement

CATALOG = {
    "Cuidado del cabello": [("Champú reparador con argán", "Yalinnette Pro", "18.50", "7.20", 24), ("Acondicionador suavizante de seda", "Yalinnette Pro", "19.00", "7.60", 3),
                            ("Mascarilla sin enjuague con queratina", "Lumière", "32.00", "13.00", 0)],
    "Cuidado de la piel": [("Sérum hidratante de rosas", "Bloom Lab", "42.00", "16.50", 12), ("Limpiador facial en espuma suave", "Bloom Lab", "21.00", "8.10", 30)],
    "Maquillaje": [("Lápiz labial mate aterciopelado — Nude", "Maison Y", "24.00", "9.00", 15), ("Base de maquillaje luminosa", "Maison Y", "38.00", "15.20", 0)],
    "Accesorios": [("Dona de satén para el cabello (3)", "Yalinnette", "12.00", "3.40", 40), ("Peinilla de dientes anchos para desenredar", "Yalinnette", "9.50", "2.10", 2)],
}
PALETTE = ["#F5E9E4", "#D8B4A6", "#A47E65", "#65483E"]


def placeholder(text: str, color: str) -> ContentFile:
    img = Image.new("RGB", (900, 900), color)
    d = ImageDraw.Draw(img)
    d.ellipse((330, 250, 570, 490), outline="#FFFFFF", width=6)
    d.text((450, 370), "Y", fill="#FFFFFF", anchor="mm", font_size=120)
    d.text((450, 640), text[:44], fill="#FFFFFF", anchor="mm", font_size=34)
    buf = io.BytesIO()
    img.save(buf, "WEBP", quality=85)
    return ContentFile(buf.getvalue(), name="placeholder.webp")


class Command(BaseCommand):
    help = "Seed a development catalogue (DEBUG only)."

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("seed_dev_catalog only runs with DEBUG=True (never in production).")
        n = 0
        for ci, (cat_name, items) in enumerate(CATALOG.items()):
            cat, _ = Category.objects.get_or_create(name=cat_name, defaults={"description": f"Esenciales de {cat_name.lower()}", "sort_order": ci})
            for name, brand, price, cost, qty in items:
                sku = "YB-" + "".join(w[0] for w in name.split() if w[0].isalnum()).upper()[:6] + f"{n:03d}"
                if Product.objects.filter(name=name).exists():
                    continue
                p = Product.objects.create(sku=sku, name=name, brand=brand, category=cat, description=f"{name}, de {brand}.",
                                           price=Decimal(price), unit_cost=Decimal(cost), status="published", published_at=timezone.now())
                Inventory.objects.create(product=p, min_stock=5)
                ProductImage.objects.create(product=p, image=placeholder(name, PALETTE[n % 4]), is_primary=True, alt_text=name)
                if qty:
                    record_manual_movement(p, "purchase_in", qty, user=None, reason="Datos de ejemplo (desarrollo)", unit_cost=Decimal(cost))
                n += 1
        self.stdout.write(self.style.SUCCESS(f"seeded_products={n}"))
