from django.db import transaction
from rest_framework import serializers

from apps.common.images import process_image
from apps.inventory.models import Inventory

from .models import Category, Product, ProductImage


def availability_of(product: Product) -> str:
    if product.status != Product.Status.PUBLISHED or not product.category.is_active:
        return "unavailable"  # blocked / archived / draft
    inv = getattr(product, "inventory", None)
    available = inv.available if inv else 0
    if available <= 0:
        return "out_of_stock"
    if inv and available <= inv.min_stock:
        return "low_stock"
    return "in_stock"


class CategoryPublicSerializer(serializers.ModelSerializer):
    image_url = serializers.SerializerMethodField()
    product_count = serializers.IntegerField(read_only=True, default=None)

    class Meta:
        model = Category
        fields = ["id", "name", "slug", "description", "image_url", "product_count"]

    def get_image_url(self, obj):
        return obj.image.url if obj.image else None


class ImageSerializer(serializers.ModelSerializer):
    url = serializers.SerializerMethodField()

    class Meta:
        model = ProductImage
        fields = ["id", "url", "alt_text", "position", "is_primary"]

    def get_url(self, obj):
        return obj.image.url


def _primary_image(product):
    images = list(product.images.all())
    if not images:
        return None
    primary = next((i for i in images if i.is_primary), images[0])
    return primary.image.url


class ProductCardSerializer(serializers.ModelSerializer):
    """Customer-facing: never exposes cost, margin, suppliers or internal fields."""

    id = serializers.UUIDField(source="public_id", read_only=True)
    category = serializers.CharField(source="category.name")
    category_slug = serializers.CharField(source="category.slug")
    image_url = serializers.SerializerMethodField()
    availability = serializers.SerializerMethodField()
    available_quantity = serializers.SerializerMethodField()

    class Meta:
        model = Product
        fields = ["id", "slug", "sku", "name", "brand", "category", "category_slug", "price", "image_url", "availability", "available_quantity"]

    def get_image_url(self, obj):
        return _primary_image(obj)

    def get_availability(self, obj):
        return availability_of(obj)

    def get_available_quantity(self, obj):
        if availability_of(obj) in ("unavailable", "out_of_stock"):
            return 0
        return min(obj.inventory.available, 99)


class ProductDetailSerializer(ProductCardSerializer):
    images = ImageSerializer(many=True, read_only=True)

    class Meta(ProductCardSerializer.Meta):
        fields = ProductCardSerializer.Meta.fields + ["description", "images"]


# ─── Administration ──────────────────────────────────────────────────────────


class CategoryAdminSerializer(serializers.ModelSerializer):
    product_count = serializers.IntegerField(read_only=True, default=0)
    image = serializers.ImageField(required=False, allow_null=True, write_only=True)
    image_url = serializers.SerializerMethodField()

    class Meta:
        model = Category
        fields = ["id", "name", "slug", "description", "image", "image_url", "is_active", "sort_order", "product_count", "created_at", "updated_at"]
        read_only_fields = ["id", "created_at", "updated_at"]
        extra_kwargs = {"slug": {"required": False}}

    def get_image_url(self, obj):
        return obj.image.url if obj.image else None

    def validate_image(self, f):
        return process_image(f, max_side=1200) if f else f


class ProductAdminSerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(source="public_id", read_only=True)
    category_id = serializers.PrimaryKeyRelatedField(source="category", queryset=Category.objects.all())
    category_name = serializers.CharField(source="category.name", read_only=True)
    images = ImageSerializer(many=True, read_only=True)
    on_hand = serializers.IntegerField(source="inventory.on_hand", read_only=True)
    reserved = serializers.IntegerField(source="inventory.reserved", read_only=True)
    available = serializers.IntegerField(source="inventory.available", read_only=True)
    min_stock = serializers.IntegerField(required=False, min_value=0, max_value=100000, write_only=True)
    min_stock_level = serializers.IntegerField(source="inventory.min_stock", read_only=True)
    availability = serializers.SerializerMethodField()
    margin_percent = serializers.SerializerMethodField()

    class Meta:
        model = Product
        fields = [
            "id", "sku", "barcode", "name", "slug", "brand", "category_id", "category_name", "description",
            "unit_cost", "price", "taxable", "status", "blocked_reason", "images",
            "on_hand", "reserved", "available", "min_stock", "min_stock_level", "availability", "margin_percent",
            "published_at", "created_at", "updated_at",
        ]
        read_only_fields = ["slug", "status", "blocked_reason", "published_at", "created_at", "updated_at"]

    def get_availability(self, obj):
        return availability_of(obj)

    def get_margin_percent(self, obj):
        if not obj.price:
            return None
        return round(float((obj.price - obj.unit_cost) / obj.price * 100), 1)

    def validate_sku(self, v):
        v = v.strip().upper()
        if Product.objects.filter(sku=v).exclude(pk=getattr(self.instance, "pk", None)).exists():
            raise serializers.ValidationError("Este SKU ya está en uso.")
        return v

    @transaction.atomic
    def create(self, data):
        min_stock = data.pop("min_stock", None)
        product = Product.objects.create(**data)
        from apps.commerce.models import StoreSettings

        Inventory.objects.create(product=product, min_stock=min_stock if min_stock is not None else StoreSettings.load().low_stock_default)
        return product

    @transaction.atomic
    def update(self, product, data):
        min_stock = data.pop("min_stock", None)
        for k, v in data.items():
            setattr(product, k, v)
        product.save()
        if min_stock is not None:
            Inventory.objects.filter(product=product).update(min_stock=min_stock)
            product.inventory.refresh_from_db()
        return product
