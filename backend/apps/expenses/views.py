"""Operating expenses. Records are never edited or deleted: corrections void the original and create a new entry."""
from django.db import transaction
from django.db.models import Q, Sum
from django.http import FileResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit.services import audit
from apps.common.exceptions import DomainError
from apps.common.images import validate_document
from apps.common.permissions import IsStaffRole

from .models import Expense


class ExpenseSerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(source="public_id", read_only=True)
    created_by = serializers.CharField(source="created_by.email", read_only=True)
    has_attachment = serializers.SerializerMethodField()
    attachment = serializers.FileField(write_only=True, required=False)
    corrects_id = serializers.UUIDField(source="corrects.public_id", read_only=True, default=None)
    category_label = serializers.CharField(source="get_category_display", read_only=True)

    class Meta:
        model = Expense
        fields = ["id", "concept", "category", "category_label", "amount", "date", "reference", "description", "attachment",
                  "has_attachment", "created_by", "created_at", "voided_at", "void_reason", "corrects_id"]
        read_only_fields = ["voided_at", "void_reason"]

    def get_has_attachment(self, obj):
        return bool(obj.attachment)

    def validate_amount(self, v):
        if v <= 0:
            raise serializers.ValidationError("La cantidad debe ser mayor que cero.")
        return v

    def validate_attachment(self, f):
        return validate_document(f)


class ExpenseListCreateView(generics.ListCreateAPIView):
    permission_classes = [IsStaffRole]
    serializer_class = ExpenseSerializer

    def get_queryset(self):
        p = self.request.query_params
        qs = Expense.objects.select_related("created_by", "corrects")
        if p.get("category"):
            qs = qs.filter(category=p["category"])
        if p.get("date_from"):
            qs = qs.filter(date__gte=p["date_from"])
        if p.get("date_to"):
            qs = qs.filter(date__lte=p["date_to"])
        if p.get("include_voided") != "1":
            qs = qs.filter(voided_at__isnull=True)
        if p.get("search"):
            t = p["search"][:100]
            qs = qs.filter(Q(concept__icontains=t) | Q(reference__icontains=t) | Q(description__icontains=t))
        return qs

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        response.data["total_amount"] = str(self.get_queryset().filter(voided_at__isnull=True).aggregate(s=Sum("amount"))["s"] or "0.00")
        return response

    def perform_create(self, serializer):
        obj = serializer.save(created_by=self.request.user)
        audit("expense.created", request=self.request, resource=obj, changes={"concept": obj.concept, "amount": obj.amount, "category": obj.category})


class ExpenseDetailView(generics.RetrieveAPIView):
    permission_classes = [IsStaffRole]
    serializer_class = ExpenseSerializer
    lookup_field = "public_id"
    queryset = Expense.objects.select_related("created_by", "corrects")


class ExpenseCorrectView(APIView):
    """Voids an expense and (optionally) records the corrected version, both audited."""

    permission_classes = [IsStaffRole]

    def post(self, request, public_id):
        reason = str(request.data.get("reason", "")).strip()
        if not reason:
            raise DomainError("Se requiere el motivo de la corrección.", code="reason_required")
        with transaction.atomic():
            original = get_object_or_404(Expense.objects.select_for_update(), public_id=public_id)
            if original.voided_at:
                raise DomainError("Este gasto ya fue corregido o anulado.", code="already_voided", status_code=409)
            original.voided_at, original.void_reason = timezone.now(), reason[:255]
            original.save(update_fields=["voided_at", "void_reason", "updated_at"])
            replacement = None
            if request.data.get("replacement"):
                s = ExpenseSerializer(data=request.data["replacement"])
                s.is_valid(raise_exception=True)
                replacement = s.save(created_by=request.user, corrects=original, attachment=original.attachment)
        audit("expense.corrected", request=request, resource=original,
              changes={"reason": reason, "replacement": str(replacement.public_id) if replacement else None})
        return Response({"voided": ExpenseSerializer(original).data,
                         "replacement": ExpenseSerializer(replacement).data if replacement else None})


class ExpenseAttachmentView(APIView):
    permission_classes = [IsStaffRole]

    def get(self, request, public_id):
        expense = get_object_or_404(Expense, public_id=public_id)
        if not expense.attachment:
            return Response(status=404)
        return FileResponse(expense.attachment.open("rb"), as_attachment=True, filename=expense.attachment.name.rsplit("/", 1)[-1])


class ExpenseCategoriesView(APIView):
    permission_classes = [IsStaffRole]

    def get(self, request):
        return Response([{"value": v, "label": label, "operating": v not in Expense.NON_OPERATING} for v, label in Expense.Category.choices])
