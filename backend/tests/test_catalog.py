import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.audit.models import AuditLog
from apps.catalog.models import Category, Product

from .conftest import make_product, png_bytes

pytestmark = pytest.mark.django_db


class TestStorefront:
    def test_alphabetical_search_and_category_filter(self, api, category):
        skin = Category.objects.create(name="Skin Care")
        make_product(category, "zinc Shampoo", "S1")
        make_product(category, "Argan Oil", "S2", brand="Moroccan Gold")
        make_product(skin, "Brightening Serum", "S3")
        make_product(category, "Draft thing", "S4", status="draft")
        make_product(category, "Old thing", "S5", status="archived")
        names = [p["name"] for p in api.get("/api/catalog/products/").data["results"]]
        assert names == ["Argan Oil", "Brightening Serum", "zinc Shampoo"]  # A→Z, case-insensitive, no draft/archived
        assert [p["name"] for p in api.get("/api/catalog/products/?search=moroccan").data["results"]] == ["Argan Oil"]  # brand
        assert [p["name"] for p in api.get("/api/catalog/products/?search=s3").data["results"]] == ["Brightening Serum"]  # SKU
        assert api.get(f"/api/catalog/products/?category={skin.slug}").data["count"] == 1
        both = api.get(f"/api/catalog/products/?category={category.slug}&search=argan").data
        assert both["count"] == 1

    def test_accented_names_sort_with_their_plain_letter(self, api, category):
        make_product(category, "Limpiador facial", "S1")
        make_product(category, "Lápiz labial", "S2")
        make_product(category, "Loción corporal", "S3")
        names = [p["name"] for p in api.get("/api/catalog/products/").data["results"]]
        assert names == ["Lápiz labial", "Limpiador facial", "Loción corporal"]  # same result on any server locale

    def test_public_card_never_exposes_cost(self, api, product):
        card = api.get("/api/catalog/products/").data["results"][0]
        detail = api.get(f"/api/catalog/products/{product.slug}/").data
        for payload in (card, detail):
            text = str(payload)
            assert "unit_cost" not in text and "margin" not in text and "8.00" not in text

    def test_availability_states(self, api, category):
        make_product(category, "In", "A1", stock=10)
        make_product(category, "Low", "A2", stock=1)
        make_product(category, "Out", "A3", stock=0)
        make_product(category, "Blocked", "A4", status="blocked")
        states = {p["name"]: p["availability"] for p in api.get("/api/catalog/products/").data["results"]}
        assert states == {"In": "in_stock", "Low": "low_stock", "Out": "out_of_stock", "Blocked": "unavailable"}

    def test_inactive_category_hides_products(self, api, product, category):
        category.is_active = False
        category.save()
        assert api.get("/api/catalog/products/").data["count"] == 0
        assert api.get(f"/api/catalog/products/{product.slug}/").status_code == 404

    def test_detail_records_views_for_popularity(self, api, product):
        api.get(f"/api/catalog/products/{product.slug}/")
        api.get(f"/api/catalog/products/{product.slug}/")
        assert product.daily_stats.first().views == 2
        home = api.get("/api/catalog/home/").data
        assert home["popular"][0]["name"] == product.name
        assert home["best_sellers"] == []  # no real sales yet → no fake numbers


class TestAdminCategories:
    def test_crud_and_protected_delete(self, admin_client, product, category):
        r = admin_client.post("/api/admin/categories/", {"name": "Nails", "description": "Nail care"})
        assert r.status_code == 201 and r.data["slug"] == "nails"
        cid = r.data["id"]
        assert admin_client.patch(f"/api/admin/categories/{cid}/", {"is_active": False}, format="json").data["is_active"] is False
        assert admin_client.delete(f"/api/admin/categories/{category.pk}/").status_code == 409  # has products
        assert admin_client.post(f"/api/admin/categories/{category.pk}/reassign/", {"target_category_id": cid}).data["moved"] == 1
        assert admin_client.delete(f"/api/admin/categories/{category.pk}/").status_code == 204
        assert AuditLog.objects.filter(action__startswith="catalog.category").count() >= 3


class TestAdminProducts:
    def payload(self, category, **kw):
        return {"sku": "yb-new-1", "name": "Curl Cream", "brand": "Lumiere", "category_id": category.pk, "description": "Defines curls",
                "unit_cost": "6.50", "price": "18.00", "min_stock": 3, **kw}

    def test_create_edit_publish_block_archive(self, admin_client, category):
        r = admin_client.post("/api/admin/products/", self.payload(category), format="json")
        assert r.status_code == 201 and r.data["sku"] == "YB-NEW-1" and r.data["status"] == "draft"
        assert r.data["on_hand"] == 0 and r.data["min_stock_level"] == 3
        pid = r.data["id"]
        assert admin_client.post(f"/api/admin/products/{pid}/publish/").status_code == 400  # needs a photo
        img = SimpleUploadedFile("a.png", png_bytes(), content_type="image/png")
        up = admin_client.post(f"/api/admin/products/{pid}/images/", {"images": [img]}, format="multipart")
        assert up.status_code == 201 and up.data[0]["is_primary"] and up.data[0]["url"].endswith(".webp")
        assert admin_client.post(f"/api/admin/products/{pid}/publish/").data["status"] == "published"
        assert admin_client.patch(f"/api/admin/products/{pid}/", {"price": "19.50"}, format="json").data["price"] == "19.50"
        assert admin_client.post(f"/api/admin/products/{pid}/block/", {"reason": "Recall"}).data["status"] == "blocked"
        assert admin_client.post(f"/api/admin/products/{pid}/unblock/").data["status"] == "published"
        assert admin_client.post(f"/api/admin/products/{pid}/archive/").data["status"] == "archived"
        actions = set(AuditLog.objects.values_list("action", flat=True))
        assert {"catalog.product_created", "catalog.product_updated", "catalog.product_block", "catalog.product_archive"} <= actions

    def test_duplicate_sku_rejected(self, admin_client, category, product):
        r = admin_client.post("/api/admin/products/", self.payload(category, sku=product.sku.lower()), format="json")
        assert r.status_code == 400

    def test_cannot_set_status_or_stock_via_mass_assignment(self, admin_client, product):
        admin_client.patch(f"/api/admin/products/{product.public_id}/", {"status": "archived", "on_hand": 999}, format="json")
        product.refresh_from_db()
        assert product.status == "published" and product.inventory.on_hand == 10

    def test_delete_with_history_requires_archive(self, admin_client, product):
        assert admin_client.delete(f"/api/admin/products/{product.public_id}/").status_code == 409

    def test_image_upload_rejects_invalid_files(self, admin_client, product):
        bad = [
            SimpleUploadedFile("x.png", b"<?php system($_GET['c']); ?>", content_type="image/png"),
            SimpleUploadedFile("x.svg", b"<svg onload=alert(1)>", content_type="image/svg+xml"),
            SimpleUploadedFile("x.gif", b"GIF89a" + b"\x00" * 50, content_type="image/gif"),
        ]
        for f in bad:
            r = admin_client.post(f"/api/admin/products/{product.public_id}/images/", {"images": [f]}, format="multipart")
            assert r.status_code == 400

    def test_uploaded_image_metadata_stripped(self, admin_client, product):
        import io

        from PIL import Image

        buf = io.BytesIO()
        img = Image.new("RGB", (40, 40), "red")
        exif = Image.Exif()
        exif[0x010F] = "SecretCameraMaker"
        img.save(buf, "JPEG", exif=exif)
        f = SimpleUploadedFile("gps.jpg", buf.getvalue(), content_type="image/jpeg")
        r = admin_client.post(f"/api/admin/products/{product.public_id}/images/", {"images": [f]}, format="multipart")
        assert r.status_code == 201
        stored = product.images.order_by("-id").first()
        data = stored.image.read()
        assert b"SecretCameraMaker" not in data

    def test_reorder_and_primary(self, admin_client, product):
        for _ in range(2):
            admin_client.post(f"/api/admin/products/{product.public_id}/images/",
                              {"images": [SimpleUploadedFile("a.png", png_bytes(), content_type="image/png")]}, format="multipart")
        ids = list(product.images.values_list("id", flat=True))
        r = admin_client.patch(f"/api/admin/products/{product.public_id}/images/", {"order": ids[::-1], "primary": ids[-1]}, format="json")
        assert r.status_code == 200 and r.data[0]["id"] == ids[-1] and r.data[0]["is_primary"]

    def test_filters(self, admin_client, category):
        make_product(category, "A", "F1", stock=0)
        make_product(category, "B", "F2", stock=1)
        make_product(category, "C", "F3", stock=50)
        assert [p["name"] for p in admin_client.get("/api/admin/products/?stock=out").data["results"]] == ["A"]
        assert [p["name"] for p in admin_client.get("/api/admin/products/?stock=low").data["results"]] == ["B"]
        assert admin_client.get("/api/admin/products/?status=published").data["count"] == 3
        assert Product.objects.count() == 3
