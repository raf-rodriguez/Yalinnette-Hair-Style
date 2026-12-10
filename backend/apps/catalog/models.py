import uuid

from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils.text import slugify

from apps.common.models import TimeStampedModel


def unique_slug(model, base: str, instance_pk=None) -> str:
    root = slugify(base)[:70] or uuid.uuid4().hex[:8]
    slug, n = root, 2
    while model.objects.filter(slug=slug).exclude(pk=instance_pk).exists():
        slug, n = f"{root}-{n}", n + 1
    return slug


class Category(TimeStampedModel):
    name = models.CharField(max_length=80, unique=True)
    slug = models.SlugField(max_length=90, unique=True)
    description = models.TextField(blank=True)
    image = models.ImageField(upload_to="categories/", blank=True)
    is_active = models.BooleanField(default=True, db_index=True)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "name"]
        verbose_name_plural = "categories"

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = unique_slug(Category, self.name, self.pk)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class Product(TimeStampedModel):
    class Status(models.TextChoices):
        DRAFT = "draft", "Borrador"
        PUBLISHED = "published", "Publicado"
        BLOCKED = "blocked", "Bloqueado"
        ARCHIVED = "archived", "Archivado"

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    sku = models.CharField(max_length=40, unique=True)
    barcode = models.CharField(max_length=40, blank=True)
    name = models.CharField(max_length=140, db_index=True)
    slug = models.SlugField(max_length=160, unique=True)
    brand = models.CharField(max_length=80, blank=True, db_index=True)
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="products")
    description = models.TextField(blank=True)
    unit_cost = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])
    price = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])
    taxable = models.BooleanField(default=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.DRAFT, db_index=True)
    blocked_reason = models.CharField(max_length=200, blank=True)
    published_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.CheckConstraint(condition=Q(price__gte=0), name="product_price_non_negative"),
            models.CheckConstraint(condition=Q(unit_cost__gte=0), name="product_cost_non_negative"),
        ]
        indexes = [models.Index(fields=["status", "name"])]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = unique_slug(Product, f"{self.brand} {self.name}" if self.brand else self.name, self.pk)
        self.sku = self.sku.strip().upper()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.sku} {self.name}"

    @property
    def is_sellable_status(self) -> bool:
        return self.status == self.Status.PUBLISHED and self.category.is_active


def product_image_upload_to(instance, filename):
    return f"products/{instance.product.public_id}/{filename}"


class ProductImage(TimeStampedModel):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="images")
    image = models.ImageField(upload_to=product_image_upload_to)
    alt_text = models.CharField(max_length=160, blank=True)
    position = models.PositiveIntegerField(default=0)
    is_primary = models.BooleanField(default=False)

    class Meta:
        ordering = ["-is_primary", "position", "id"]
        constraints = [
            models.UniqueConstraint(fields=["product"], condition=Q(is_primary=True), name="one_primary_image_per_product")
        ]


class ProductDailyStat(models.Model):
    """Daily interest metrics for the 'popular' ranking (detail views)."""

    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="daily_stats")
    date = models.DateField()
    views = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["product", "date"], name="one_stat_per_product_day")]
