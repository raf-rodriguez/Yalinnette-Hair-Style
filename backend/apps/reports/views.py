from django.http import HttpResponse
from django.utils import timezone
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit.services import audit
from apps.common.permissions import IsStaffRole

from . import exports, metrics
from .registry import REPORTS, run


class DashboardView(APIView):
    permission_classes = [IsStaffRole]

    def get(self, request):
        from apps.orders.services import expire_due_orders

        expire_due_orders()
        return Response(metrics.dashboard(request.query_params))


class ReportListView(APIView):
    permission_classes = [IsStaffRole]

    def get(self, request):
        return Response([{"key": r["key"], "title": r["title"], "filters": r["filters"]} for r in REPORTS.values()])


class ReportView(APIView):
    permission_classes = [IsStaffRole]

    def get(self, request, key):
        if key not in REPORTS:
            return Response(status=404)
        return Response(run(key, request.query_params))


class ReportExportView(APIView):
    permission_classes = [IsStaffRole]
    throttle_scope = "export"

    def get(self, request, key):
        fmt = request.query_params.get("format")
        if key not in REPORTS or fmt not in ("pdf", "xlsx"):
            return Response(status=404)
        report = run(key, request.query_params)
        if fmt == "pdf":
            body, ctype = exports.to_pdf(report, user_email=request.user.email), "application/pdf"
        else:
            body = exports.to_xlsx(report, user_email=request.user.email)
            ctype = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        audit("report.exported", request=request, resource_type="report", resource_id=key,
              changes={"format": fmt, "filters": report["filters"], "period": report["period"], "rows": report["row_count"]})
        response = HttpResponse(body, content_type=ctype)
        response["Content-Disposition"] = f'attachment; filename="yalinnette-{key}-{timezone.now():%Y%m%d-%H%M}.{fmt}"'
        return response


class InventoryExportView(APIView):
    """Inventory screen export honouring the same filters as the on-screen list."""

    permission_classes = [IsStaffRole]
    throttle_scope = "export"

    def get(self, request):
        from apps.common.money import q
        from apps.inventory.views import inventory_queryset, inventory_row

        fmt = request.query_params.get("format")
        if fmt not in ("pdf", "xlsx"):
            return Response(status=404)
        rows = []
        for p in inventory_queryset(request.query_params):
            r = inventory_row(p)
            from decimal import Decimal

            r.update(unit_cost=Decimal(r["unit_cost"]), price=Decimal(r["price"]), inventory_value=q(Decimal(r["inventory_value"])))
            rows.append(r)
        cols = [{"key": "sku", "label": "SKU", "type": "text"}, {"key": "name", "label": "Producto", "type": "text"},
                {"key": "category", "label": "Categoría", "type": "text"}, {"key": "unit_cost", "label": "Costo unitario", "type": "money"},
                {"key": "price", "label": "Precio", "type": "money"}, {"key": "on_hand", "label": "En existencia", "type": "int"},
                {"key": "reserved", "label": "Reservado", "type": "int"}, {"key": "available", "label": "Disponible", "type": "int"},
                {"key": "min_stock", "label": "Mín.", "type": "int"}, {"key": "state", "label": "Estado", "type": "text"},
                {"key": "inventory_value", "label": "Valor", "type": "money"}]
        filters = {k: v for k, v in request.query_params.items() if k in ("search", "category", "brand", "state") and v}
        report = {"key": "inventory", "title": "Inventario", "period": timezone.localdate().isoformat(), "filters": filters,
                  "columns": cols, "rows": rows, "row_count": len(rows), "kpis": {},
                  "totals": {"on_hand": sum(r["on_hand"] for r in rows), "inventory_value": q(sum((r["inventory_value"] for r in rows), Decimal("0")))} if rows else {}}
        body = exports.to_pdf(report, user_email=request.user.email) if fmt == "pdf" else exports.to_xlsx(report, user_email=request.user.email)
        audit("report.exported", request=request, resource_type="report", resource_id="inventory", changes={"format": fmt, "filters": filters})
        ctype = "application/pdf" if fmt == "pdf" else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        response = HttpResponse(body, content_type=ctype)
        response["Content-Disposition"] = f'attachment; filename="yalinnette-inventory-{timezone.now():%Y%m%d-%H%M}.{fmt}"'
        return response
