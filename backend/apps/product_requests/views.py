from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404
from rest_framework import generics, serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit.services import audit
from apps.catalog.models import Product
from apps.catalog.serializers import availability_of
from apps.catalog.views import storefront_products
from apps.common.exceptions import DomainError
from apps.common.permissions import IsCustomer, IsStaffRole

from .models import ProductRequest
from .services import notify_customers


class RequestCreateSerializer(serializers.Serializer):
    product_id = serializers.UUIDField()
    quantity = serializers.IntegerField(min_value=1, max_value=50, default=1)
    note = serializers.CharField(max_length=300, required=False, allow_blank=True)


class RequestSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name")
    product_slug = serializers.CharField(source="product.slug")
    product_id = serializers.UUIDField(source="product.public_id")
    availability = serializers.SerializerMethodField()

    class Meta:
        model = ProductRequest
        fields = ["id", "product_id", "product_name", "product_slug", "quantity", "note", "status", "availability", "created_at", "notified_at"]

    def get_availability(self, obj):
        return availability_of(obj.product)


class AdminRequestSerializer(RequestSerializer):
    customer_name = serializers.CharField(source="customer.full_name")
    customer_email = serializers.CharField(source="customer.email")
    product_request_total = serializers.SerializerMethodField()

    class Meta(RequestSerializer.Meta):
        fields = RequestSerializer.Meta.fields + ["customer_name", "customer_email", "product_request_total"]

    def get_product_request_total(self, obj):
        total = getattr(obj, "product_request_total", None)
        return total if total is not None else obj.product.requests.filter(status__in=ProductRequest.ACTIVE).count()


class CustomerRequestView(generics.ListCreateAPIView):
    """Out-of-stock request: no order, no charge, no card, no inventory change."""

    permission_classes = [IsCustomer]
    serializer_class = RequestSerializer
    throttle_scope = "product_request"

    def get_queryset(self):
        return ProductRequest.objects.filter(customer=self.request.user).select_related("product__inventory", "product__category")

    def create(self, request, *args, **kwargs):
        s = RequestCreateSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        product = get_object_or_404(storefront_products(), public_id=s.validated_data["product_id"])
        if availability_of(product) != "out_of_stock":
            raise DomainError("Solo se pueden solicitar productos agotados.", code="not_out_of_stock", status_code=409)
        try:
            with transaction.atomic():
                req = ProductRequest.objects.create(customer=request.user, product=product, quantity=s.validated_data["quantity"],
                                                    note=s.validated_data.get("note", ""))
        except IntegrityError:
            raise DomainError("Ya tienes una solicitud activa para este producto.", code="duplicate_request", status_code=409) from None
        audit("product_request.created", request=request, resource=req, changes={"product": product.sku})
        return Response(RequestSerializer(req).data, status=201)


class CustomerRequestCancelView(APIView):
    permission_classes = [IsCustomer]

    def post(self, request, pk):
        req = get_object_or_404(ProductRequest, pk=pk, customer=request.user, status__in=ProductRequest.ACTIVE)
        req.status = ProductRequest.Status.CLOSED
        req.save(update_fields=["status", "updated_at"])
        return Response(RequestSerializer(req).data)


class AdminRequestListView(generics.ListAPIView):
    permission_classes = [IsStaffRole]
    serializer_class = AdminRequestSerializer

    def get_queryset(self):
        p = self.request.query_params
        qs = ProductRequest.objects.select_related("customer", "product__inventory", "product__category").annotate(
            product_request_total=Count("product__requests", filter=Q(product__requests__status__in=ProductRequest.ACTIVE)))
        if p.get("status"):
            qs = qs.filter(status=p["status"])
        if p.get("product"):
            qs = qs.filter(product__public_id=p["product"])
        if p.get("search"):
            t = p["search"][:100]
            qs = qs.filter(Q(product__name__icontains=t) | Q(customer__email__icontains=t) | Q(product__sku__icontains=t))
        return qs.order_by("-created_at", "-id")


class AdminRequestSummaryView(APIView):
    permission_classes = [IsStaffRole]

    def get(self, request):
        rows = (
            Product.objects.filter(requests__status__in=ProductRequest.ACTIVE)
            .annotate(active=Count("requests", filter=Q(requests__status__in=ProductRequest.ACTIVE)))
            .select_related("inventory", "category").order_by("-active")[:50]
        )
        return Response([{"product_id": str(p.public_id), "name": p.name, "sku": p.sku, "active_requests": p.active,
                          "availability": availability_of(p)} for p in rows])


class AdminRequestNotifyView(APIView):
    """Email every active requester (or selected ids) that the product is available again."""

    permission_classes = [IsStaffRole]

    def post(self, request, product_id):
        product = get_object_or_404(Product.objects.select_related("inventory", "category"), public_id=product_id)
        if availability_of(product) not in ("in_stock", "low_stock"):
            raise DomainError("El producto todavía no está disponible.", code="not_available", status_code=409)
        sent = notify_customers(product, only_ids=request.data.get("request_ids"))
        audit("product_request.notified", request=request, resource=product, changes={"sent": sent})
        return Response({"notified": sent})


class AdminRequestStatusView(APIView):
    permission_classes = [IsStaffRole]

    def post(self, request, pk):
        req = get_object_or_404(ProductRequest, pk=pk)
        new = request.data.get("status")
        if new != ProductRequest.Status.CLOSED:
            raise DomainError("Las solicitudes solo se cierran manualmente.", code="invalid_transition")
        req.status = new
        req.save(update_fields=["status", "updated_at"])
        audit("product_request.closed", request=request, resource=req)
        return Response(AdminRequestSerializer(req).data)
