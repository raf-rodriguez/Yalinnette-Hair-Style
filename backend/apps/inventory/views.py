"""Inventory is read-only here; quantities change only through recorded movements."""
from decimal import Decimal

from django.db.models import DecimalField, ExpressionWrapper, F, Q, Sum
from django.shortcuts import get_object_or_404
from rest_framework import generics, serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit.services import audit
from apps.catalog.models import Product
from apps.catalog.serializers import availability_of
from apps.common.ordering import alphabetical
from apps.common.permissions import IsStaffRole

from . import services
from .models import InventoryMovement


def inventory_queryset(params):
    qs = Product.objects.exclude(status=Product.Status.ARCHIVED).select_related("category", "inventory").prefetch_related("images")
    if params.get("search"):
        t = params["search"].strip()[:100]
        qs = qs.filter(Q(name__icontains=t) | Q(sku__icontains=t) | Q(brand__icontains=t))
    if params.get("category"):
        qs = qs.filter(category_id=params["category"])
    if params.get("brand"):
        qs = qs.filter(brand__iexact=params["brand"])
    state = params.get("state")
    avail = F("inventory__on_hand") - F("inventory__reserved")
    if state == "available":
        qs = qs.annotate(av=avail).filter(av__gt=F("inventory__min_stock"))
    elif state == "out_of_stock":
        qs = qs.annotate(av=avail).filter(av__lte=0)
    elif state == "low_stock":
        qs = qs.annotate(av=avail).filter(av__gt=0, av__lte=F("inventory__min_stock"))
    elif state == "blocked":
        qs = qs.filter(status=Product.Status.BLOCKED)
    return qs.order_by(alphabetical(), "pk")


def inventory_row(p) -> dict:
    inv = p.inventory
    images = list(p.images.all())
    primary = next((i for i in images if i.is_primary), images[0] if images else None)
    state = "blocked" if p.status == Product.Status.BLOCKED else (
        "out_of_stock" if inv.available <= 0 else "low_stock" if inv.available <= inv.min_stock else "available")
    return {
        "id": str(p.public_id), "sku": p.sku, "name": p.name, "brand": p.brand, "category": p.category.name,
        "image_url": primary.image.url if primary else None, "unit_cost": str(p.unit_cost), "price": str(p.price),
        "on_hand": inv.on_hand, "reserved": inv.reserved, "available": inv.available, "min_stock": inv.min_stock,
        "status": p.status, "state": state, "availability": availability_of(p),
        "last_movement_at": inv.last_movement_at, "inventory_value": str((p.unit_cost * inv.on_hand).quantize(Decimal("0.01"))),
    }


class InventoryListView(APIView):
    permission_classes = [IsStaffRole]

    def get(self, request):
        qs = inventory_queryset(request.query_params)
        value = qs.aggregate(v=Sum(ExpressionWrapper(F("unit_cost") * F("inventory__on_hand"), output_field=DecimalField())))["v"] or 0
        from apps.common.pagination import StandardPagination

        paginator = StandardPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        response = paginator.get_paginated_response([inventory_row(p) for p in page])
        response.data["total_inventory_value"] = str(Decimal(value).quantize(Decimal("0.01")))
        return response


class MovementSerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(source="public_id", read_only=True)
    product_id = serializers.UUIDField(source="product.public_id", read_only=True)
    product_name = serializers.CharField(source="product.name", read_only=True)
    sku = serializers.CharField(source="product.sku", read_only=True)
    created_by = serializers.CharField(source="created_by.email", default=None, read_only=True)
    order_number = serializers.CharField(source="order.number", default=None, read_only=True)

    class Meta:
        model = InventoryMovement
        fields = ["id", "product_id", "product_name", "sku", "type", "quantity", "on_hand_before", "on_hand_after",
                  "reserved_before", "reserved_after", "unit_cost", "reason", "reference", "order_number", "created_by", "created_at"]


class MovementCreateSerializer(serializers.Serializer):
    product_id = serializers.UUIDField()
    type = serializers.ChoiceField(choices=[(t, t) for t in InventoryMovement.MANUAL_TYPES])
    quantity = serializers.IntegerField(min_value=-100000, max_value=100000)
    reason = serializers.CharField(max_length=255)
    reference = serializers.CharField(max_length=80, required=False, allow_blank=True)
    unit_cost = serializers.DecimalField(max_digits=10, decimal_places=2, required=False, allow_null=True, min_value=0)


class MovementListCreateView(generics.ListCreateAPIView):
    permission_classes = [IsStaffRole]
    serializer_class = MovementSerializer

    def get_queryset(self):
        p = self.request.query_params
        qs = InventoryMovement.objects.select_related("product", "created_by", "order")
        if p.get("product"):
            qs = qs.filter(product__public_id=p["product"])
        if p.get("type"):
            qs = qs.filter(type=p["type"])
        if p.get("date_from"):
            qs = qs.filter(created_at__date__gte=p["date_from"])
        if p.get("date_to"):
            qs = qs.filter(created_at__date__lte=p["date_to"])
        if p.get("search"):
            t = p["search"][:100]
            qs = qs.filter(Q(product__name__icontains=t) | Q(product__sku__icontains=t) | Q(reference__icontains=t))
        return qs

    def create(self, request, *args, **kwargs):
        s = MovementCreateSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        d = s.validated_data
        product = get_object_or_404(Product, public_id=d["product_id"])
        movement = services.record_manual_movement(
            product, d["type"], d["quantity"], user=request.user, reason=d["reason"], reference=d.get("reference", ""),
            unit_cost=d.get("unit_cost"),
        )
        if d["type"] == InventoryMovement.Type.PURCHASE_IN and d.get("unit_cost") is not None and d["unit_cost"] != product.unit_cost:
            old = product.unit_cost
            product.unit_cost = d["unit_cost"]  # latest purchase cost becomes the catalog cost (historical sales keep theirs)
            product.save(update_fields=["unit_cost", "updated_at"])
            audit("catalog.product_cost_updated", request=request, resource=product, changes={"unit_cost": {"from": old, "to": d["unit_cost"]}})
        audit("inventory.movement", request=request, resource=movement,
              changes={"product": product.sku, "type": d["type"], "quantity": d["quantity"], "after": movement.on_hand_after})
        from apps.product_requests.services import mark_available_if_restocked

        mark_available_if_restocked(product)
        return Response(MovementSerializer(movement).data, status=201)
