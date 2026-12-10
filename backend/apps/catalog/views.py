from datetime import timedelta

from django.db import IntegrityError, transaction
from django.db.models import Count, F, OuterRef, Q, Subquery, Sum, Value
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, status
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit.services import audit, diff
from apps.common.exceptions import DomainError
from apps.common.images import process_image
from apps.common.ordering import alphabetical
from apps.common.permissions import IsStaffRole

from .models import Category, Product, ProductDailyStat, ProductImage
from .serializers import (
    CategoryAdminSerializer,
    CategoryPublicSerializer,
    ImageSerializer,
    ProductAdminSerializer,
    ProductCardSerializer,
    ProductDetailSerializer,
)

PAID_STATES = ["paid", "partially_refunded"]


def storefront_products():
    """Products customers may see: published or blocked (shown as unavailable), in active categories."""
    return (
        Product.objects.filter(status__in=[Product.Status.PUBLISHED, Product.Status.BLOCKED], category__is_active=True)
        .select_related("category", "inventory")
        .prefetch_related("images")
    )


def search_filter(qs, term: str):
    term = (term or "").strip()[:100]
    if not term:
        return qs
    return qs.filter(
        Q(name__icontains=term) | Q(brand__icontains=term) | Q(sku__iexact=term)
        | Q(description__icontains=term) | Q(category__name__icontains=term)
    )


def best_sellers(qs, since, limit=8):
    return (
        qs.annotate(units=Coalesce(Sum("order_items__quantity", filter=Q(
            order_items__order__payment_status__in=PAID_STATES, order_items__order__paid_at__gte=since)), Value(0)))
        .filter(units__gt=0)
        .order_by("-units", alphabetical())[:limit]
    )


def popular(qs, since, limit=8):
    """Popularity score (30 days) = detail views + 3 × product requests + 5 × units sold (paid orders)."""
    views = (
        ProductDailyStat.objects.filter(product=OuterRef("pk"), date__gte=since.date())
        .values("product").annotate(v=Sum("views")).values("v")
    )
    sold = (
        Product.objects.filter(pk=OuterRef("pk"))
        .annotate(u=Sum("order_items__quantity", filter=Q(order_items__order__payment_status__in=PAID_STATES, order_items__order__paid_at__gte=since)))
        .values("u")
    )
    reqs = Product.objects.filter(pk=OuterRef("pk")).annotate(r=Count("requests", filter=Q(requests__created_at__gte=since))).values("r")
    return (
        qs.annotate(
            v=Coalesce(Subquery(views), Value(0)),
            s=Coalesce(Subquery(sold), Value(0)),
            r=Coalesce(Subquery(reqs), Value(0)),
        )
        .annotate(score=F("v") + 3 * F("r") + 5 * F("s"))
        .filter(score__gt=0)
        .order_by("-score", alphabetical())[:limit]
    )


class PublicCategoryListView(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = CategoryPublicSerializer
    pagination_class = None

    def get_queryset(self):
        return Category.objects.filter(is_active=True).annotate(
            product_count=Count("products", filter=Q(products__status=Product.Status.PUBLISHED))
        )


class PublicProductListView(generics.ListAPIView):
    """Alphabetical A→Z, text search (name, brand, SKU, description, category) + category filter, paginated."""

    permission_classes = [AllowAny]
    serializer_class = ProductCardSerializer

    def get_queryset(self):
        qs = search_filter(storefront_products(), self.request.query_params.get("search"))
        category = self.request.query_params.get("category")
        if category:
            qs = qs.filter(category__slug=category)
        return qs.order_by(alphabetical(), "pk")


class PublicProductDetailView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, slug):
        product = get_object_or_404(storefront_products(), slug=slug)
        today = timezone.localdate()
        stat, _ = ProductDailyStat.objects.get_or_create(product=product, date=today)
        ProductDailyStat.objects.filter(pk=stat.pk).update(views=F("views") + 1)
        related = (
            storefront_products().filter(category=product.category, status=Product.Status.PUBLISHED)
            .exclude(pk=product.pk).order_by("?")[:4]
        )
        data = ProductDetailSerializer(product).data
        data["related"] = ProductCardSerializer(related, many=True).data
        return Response(data)


class StorefrontHomeView(APIView):
    """Customer dashboard data computed from real sales and interest metrics."""

    permission_classes = [AllowAny]

    def get(self, request):
        now = timezone.now()
        base = storefront_products().filter(status=Product.Status.PUBLISHED)
        return Response({
            "best_sellers": ProductCardSerializer(best_sellers(base, now - timedelta(days=90)), many=True).data,
            "popular": ProductCardSerializer(popular(base, now - timedelta(days=30)), many=True).data,
            "new_arrivals": ProductCardSerializer(base.order_by("-published_at", "-created_at")[:8], many=True).data,
            "categories": CategoryPublicSerializer(PublicCategoryListView().get_queryset(), many=True).data,
            "definitions": {
                "best_sellers": "Unidades vendidas en órdenes pagadas en los últimos 90 días.",
                "popular": "Últimos 30 días: vistas + 3 × solicitudes + 5 × unidades vendidas.",
            },
        })


# ─── Administration: categories ──────────────────────────────────────────────


class AdminCategoryListCreateView(generics.ListCreateAPIView):
    permission_classes = [IsStaffRole]
    serializer_class = CategoryAdminSerializer
    pagination_class = None

    def get_queryset(self):
        qs = Category.objects.annotate(product_count=Count("products"))
        term = self.request.query_params.get("search")
        if term:
            qs = qs.filter(Q(name__icontains=term) | Q(description__icontains=term))
        if self.request.query_params.get("status") in ("active", "inactive"):
            qs = qs.filter(is_active=self.request.query_params["status"] == "active")
        return qs.order_by("sort_order", alphabetical())

    def perform_create(self, serializer):
        obj = serializer.save()
        audit("catalog.category_created", request=self.request, resource=obj, changes={"name": obj.name})


class AdminCategoryDetailView(generics.RetrieveUpdateDestroyAPIView):
    permission_classes = [IsStaffRole]
    serializer_class = CategoryAdminSerializer

    def get_queryset(self):
        return Category.objects.annotate(product_count=Count("products"))

    def perform_update(self, serializer):
        changes = diff(serializer.instance, serializer.validated_data, ["name", "slug", "description", "is_active", "sort_order"])
        obj = serializer.save()
        audit("catalog.category_updated", request=self.request, resource=obj, changes=changes)

    def destroy(self, request, *args, **kwargs):
        category = self.get_object()
        if category.products.exists():
            raise DomainError(
                "Esta categoría tiene productos. Muévelos o desactiva la categoría.", code="category_in_use", status_code=409
            )
        audit("catalog.category_deleted", request=request, resource=category, changes={"name": category.name})
        category.delete()
        return Response(status=204)


class AdminCategoryReassignView(APIView):
    permission_classes = [IsStaffRole]

    def post(self, request, pk):
        source = get_object_or_404(Category, pk=pk)
        target = get_object_or_404(Category, pk=request.data.get("target_category_id"))
        if source.pk == target.pk:
            raise ValidationError({"target_category_id": ["Elige otra categoría."]})
        moved = Product.objects.filter(category=source).update(category=target)
        audit("catalog.category_reassigned", request=request, resource=source, changes={"to": target.pk, "products": moved})
        return Response({"moved": moved})


# ─── Administration: products ────────────────────────────────────────────────


class AdminProductListCreateView(generics.ListCreateAPIView):
    permission_classes = [IsStaffRole]
    serializer_class = ProductAdminSerializer

    def get_queryset(self):
        p = self.request.query_params
        qs = search_filter(Product.objects.select_related("category", "inventory").prefetch_related("images"), p.get("search"))
        if p.get("category"):
            qs = qs.filter(category_id=p["category"])
        if p.get("status") in Product.Status.values:
            qs = qs.filter(status=p["status"])
        stock = p.get("stock")
        if stock == "out":
            qs = qs.filter(inventory__on_hand__lte=F("inventory__reserved"))
        elif stock == "low":
            qs = qs.filter(inventory__on_hand__gt=F("inventory__reserved"),
                           inventory__on_hand__lte=F("inventory__reserved") + F("inventory__min_stock"))
        elif stock == "available":
            qs = qs.filter(inventory__on_hand__gt=F("inventory__reserved"))
        return qs.order_by(alphabetical(), "pk")

    def perform_create(self, serializer):
        obj = serializer.save()
        audit("catalog.product_created", request=self.request, resource=obj, changes={"sku": obj.sku, "name": obj.name, "price": obj.price})


class AdminProductDetailView(generics.RetrieveUpdateDestroyAPIView):
    permission_classes = [IsStaffRole]
    serializer_class = ProductAdminSerializer
    lookup_field = "public_id"

    def get_queryset(self):
        return Product.objects.select_related("category", "inventory").prefetch_related("images")

    def perform_update(self, serializer):
        fields = ["sku", "barcode", "name", "brand", "category", "description", "unit_cost", "price", "taxable"]
        changes = diff(serializer.instance, serializer.validated_data, fields)
        obj = serializer.save()
        audit("catalog.product_updated", request=self.request, resource=obj, changes=changes)

    def destroy(self, request, *args, **kwargs):
        product = self.get_object()
        has_history = product.order_items.exists() or product.movements.exists() or product.requests.exists()
        if has_history:
            raise DomainError("Este producto tiene historial comercial. Archívalo.", code="product_has_history", status_code=409)
        audit("catalog.product_deleted", request=request, resource=product, changes={"sku": product.sku})
        for img in product.images.all():
            img.image.delete(save=False)
        product.delete()
        return Response(status=204)


class AdminProductStatusView(APIView):
    """publish | block | unblock | archive | unarchive (to draft)."""

    permission_classes = [IsStaffRole]
    TRANSITIONS = {
        "publish": ({Product.Status.DRAFT}, Product.Status.PUBLISHED),
        "block": ({Product.Status.PUBLISHED, Product.Status.DRAFT}, Product.Status.BLOCKED),
        "unblock": ({Product.Status.BLOCKED}, Product.Status.PUBLISHED),
        "archive": ({Product.Status.DRAFT, Product.Status.PUBLISHED, Product.Status.BLOCKED}, Product.Status.ARCHIVED),
        "unarchive": ({Product.Status.ARCHIVED}, Product.Status.DRAFT),
    }

    def post(self, request, public_id, action):
        if action not in self.TRANSITIONS:
            return Response(status=404)
        allowed, target = self.TRANSITIONS[action]
        with transaction.atomic():
            product = get_object_or_404(Product.objects.select_for_update(), public_id=public_id)
            if product.status not in allowed:
                raise DomainError(f"No se puede hacer esa acción: el producto está en estado «{product.get_status_display()}».", code="invalid_transition", status_code=409)
            if action == "publish" and not product.images.exists():
                raise DomainError("Añade al menos una foto antes de publicar.", code="image_required")
            previous = product.status
            product.status = target
            if action == "block":
                product.blocked_reason = str(request.data.get("reason", ""))[:200]
            if target != Product.Status.BLOCKED:
                product.blocked_reason = ""
            if target == Product.Status.PUBLISHED and not product.published_at:
                product.published_at = timezone.now()
            product.save()
        audit(f"catalog.product_{action}", request=request, resource=product, changes={"status": {"from": previous, "to": target}})
        return Response(ProductAdminSerializer(product).data)


class AdminProductImagesView(APIView):
    permission_classes = [IsStaffRole]

    def post(self, request, public_id):
        product = get_object_or_404(Product, public_id=public_id)
        files = request.FILES.getlist("images")
        if not files:
            raise ValidationError({"images": ["Selecciona al menos una imagen."]})
        if product.images.count() + len(files) > 10:
            raise ValidationError({"images": ["Un producto puede tener un máximo de 10 fotos."]})
        processed = [process_image(f) for f in files]  # validate all before saving any
        with transaction.atomic():
            start = product.images.count()
            has_primary = product.images.filter(is_primary=True).exists()
            for i, content in enumerate(processed):
                ProductImage.objects.create(
                    product=product, image=content, position=start + i,
                    is_primary=not has_primary and i == 0, alt_text=product.name[:160],
                )
        audit("catalog.product_images_added", request=request, resource=product, changes={"count": len(processed)})
        return Response(ImageSerializer(product.images.all(), many=True).data, status=status.HTTP_201_CREATED)

    def patch(self, request, public_id):
        """Body: {"order": [image ids...], "primary": image_id}"""
        product = get_object_or_404(Product, public_id=public_id)
        ids = set(product.images.values_list("id", flat=True))
        order = request.data.get("order")
        primary = request.data.get("primary")
        with transaction.atomic():
            if order is not None:
                if not isinstance(order, list) or set(order) != ids:
                    raise ValidationError({"order": ["Indica cada imagen exactamente una vez."]})
                for pos, image_id in enumerate(order):
                    ProductImage.objects.filter(pk=image_id).update(position=pos)
            if primary is not None:
                if primary not in ids:
                    raise ValidationError({"primary": ["Imagen desconocida."]})
                product.images.update(is_primary=False)
                ProductImage.objects.filter(pk=primary).update(is_primary=True)
        return Response(ImageSerializer(product.images.all(), many=True).data)


class AdminProductImageDeleteView(APIView):
    permission_classes = [IsStaffRole]

    def delete(self, request, public_id, image_id):
        product = get_object_or_404(Product, public_id=public_id)
        image = get_object_or_404(ProductImage, pk=image_id, product=product)
        if product.status == Product.Status.PUBLISHED and product.images.count() == 1:
            raise DomainError("Un producto publicado necesita al menos una foto.", code="image_required")
        with transaction.atomic():
            was_primary = image.is_primary
            image.image.delete(save=False)
            image.delete()
            if was_primary:
                nxt = product.images.order_by("position").first()
                if nxt:
                    nxt.is_primary = True
                    try:
                        nxt.save(update_fields=["is_primary"])
                    except IntegrityError:
                        pass
        return Response(status=204)
