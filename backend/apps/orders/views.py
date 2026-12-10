from decimal import Decimal, InvalidOperation

from django.db.models import Q, Sum
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from rest_framework import generics, serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit.services import audit
from apps.common.exceptions import DomainError
from apps.common.money import ZERO, q
from apps.common.permissions import IsCustomer, IsStaffRole, require_recent_auth
from apps.inventory import services as stock
from apps.inventory.models import InventoryMovement
from apps.payments.models import Payment, Refund

from . import services
from .models import Order
from .receipts import receipt_pdf
from .serializers import AdminOrderListSerializer, OrderAdminSerializer, OrderDetailSerializer, OrderListSerializer

PS = Order.PaymentStatus


def _orders():
    return Order.objects.select_related("customer").prefetch_related("items__product", "history__actor", "payments", "refunds__created_by")


class CheckoutSerializer(serializers.Serializer):
    delivery_method = serializers.ChoiceField(choices=Order.Delivery.choices)
    address_id = serializers.IntegerField(required=False, allow_null=True)


class CheckoutView(APIView):
    """Creates a pending order + inventory reservation + Stripe PaymentIntent. Totals are computed server-side."""

    permission_classes = [IsCustomer]

    def post(self, request):
        from django.conf import settings

        s = CheckoutSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        result = services.checkout(request.user, delivery_method=s.validated_data["delivery_method"],
                                   address_id=s.validated_data.get("address_id"), request=request)
        order = result["order"]
        return Response({
            "order": OrderDetailSerializer(order).data,
            "client_secret": result["client_secret"],
            "publishable_key": settings.STRIPE_PUBLISHABLE_KEY,
            "reservation_minutes": settings.RESERVATION_TTL_MINUTES,
        }, status=201)


class CustomerOrderListView(generics.ListAPIView):
    permission_classes = [IsCustomer]
    serializer_class = OrderListSerializer

    def get_queryset(self):
        return Order.objects.filter(customer=self.request.user).prefetch_related("items")  # ownership


class CustomerOrderDetailView(APIView):
    permission_classes = [IsCustomer]

    def get(self, request, public_id):
        order = get_object_or_404(_orders(), public_id=public_id, customer=request.user)  # no IDOR/BOLA
        return Response(OrderDetailSerializer(order).data)


class CustomerOrderCancelView(APIView):
    permission_classes = [IsCustomer]

    def post(self, request, public_id):
        order = get_object_or_404(Order, public_id=public_id, customer=request.user)
        if order.payment_status not in (PS.PENDING, PS.FAILED):
            raise DomainError("Aquí solo se cancelan órdenes sin pagar. Para órdenes pagadas, comunícate con nosotros.", code="order_not_cancellable", status_code=409)
        order = services.cancel_unpaid_order(order, reason="Cancelada por la clienta", actor=request.user)
        audit("order.cancelled", request=request, resource=order)
        return Response(OrderDetailSerializer(_orders().get(pk=order.pk)).data)


def _receipt_response(order):
    response = HttpResponse(receipt_pdf(order), content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="receipt-{order.number}.pdf"'
    return response


class CustomerReceiptView(APIView):
    permission_classes = [IsCustomer]

    def get(self, request, public_id):
        order = get_object_or_404(_orders(), public_id=public_id, customer=request.user)
        if order.payment_status in (PS.PENDING, PS.FAILED, PS.CANCELLED, PS.PROCESSING):
            raise DomainError("El recibo está disponible cuando se confirme el pago.", code="receipt_unavailable", status_code=409)
        return _receipt_response(order)


# ─── Administration ──────────────────────────────────────────────────────────


class AdminOrderListView(generics.ListAPIView):
    permission_classes = [IsStaffRole]
    serializer_class = AdminOrderListSerializer

    def get_queryset(self):
        p = self.request.query_params
        qs = Order.objects.select_related("customer").prefetch_related("items")
        if p.get("search"):
            t = p["search"].strip()[:100]
            qs = qs.filter(Q(number__icontains=t) | Q(customer_email__icontains=t) | Q(customer_name__icontains=t))
        if p.get("customer"):
            qs = qs.filter(customer__public_id=p["customer"])
        if p.get("payment_status"):
            qs = qs.filter(payment_status=p["payment_status"])
        if p.get("fulfillment_status"):
            qs = qs.filter(fulfillment_status=p["fulfillment_status"])
        if p.get("date_from"):
            qs = qs.filter(created_at__date__gte=p["date_from"])
        if p.get("date_to"):
            qs = qs.filter(created_at__date__lte=p["date_to"])
        if p.get("attention") == "1":
            qs = qs.filter(requires_attention=True)
        return qs


class AdminOrderDetailView(APIView):
    permission_classes = [IsStaffRole]

    def get(self, request, public_id):
        return Response(OrderAdminSerializer(get_object_or_404(_orders(), public_id=public_id)).data)


class AdminOrderFulfillmentView(APIView):
    permission_classes = [IsStaffRole]

    def post(self, request, public_id):
        order = get_object_or_404(Order, public_id=public_id)
        services.update_fulfillment(order, str(request.data.get("status", "")), actor=request.user,
                                    tracking_number=str(request.data.get("tracking_number", "")),
                                    note=str(request.data.get("note", "")), request=request)
        return Response(OrderAdminSerializer(_orders().get(pk=order.pk)).data)


class AdminOrderCancelView(APIView):
    """Unpaid orders only. Paid orders are cancelled through a (full) refund."""

    permission_classes = [IsStaffRole]

    def post(self, request, public_id):
        order = get_object_or_404(Order, public_id=public_id)
        if order.payment_status not in (PS.PENDING, PS.FAILED):
            raise DomainError("Las órdenes pagadas se reembolsan, no se cancelan.", code="order_paid", status_code=409)
        reason = str(request.data.get("reason", "")).strip() or "Cancelada por un administrador"
        services.cancel_unpaid_order(order, reason=reason, actor=request.user)
        audit("order.cancelled", request=request, resource=order, changes={"reason": reason})
        return Response(OrderAdminSerializer(_orders().get(pk=order.pk)).data)


class AdminOrderRefundView(APIView):
    """Refund through Stripe (full or partial), optionally restocking returned items. Requires recent re-authentication."""

    permission_classes = [IsStaffRole]

    def post(self, request, public_id):
        require_recent_auth(request)
        order = get_object_or_404(Order, public_id=public_id)
        if order.payment_status not in (PS.PAID, PS.PARTIALLY_REFUNDED):
            raise DomainError("Solo se pueden reembolsar órdenes pagadas.", code="order_not_paid", status_code=409)
        payment = order.payments.filter(status=Payment.Status.SUCCEEDED).first()
        if not payment:
            raise DomainError("No se encontró un pago cobrado.", code="no_payment", status_code=409)
        try:
            amount = q(Decimal(str(request.data.get("amount"))))
        except (InvalidOperation, TypeError, ValueError):
            raise DomainError("Escribe una cantidad válida.", code="invalid_amount") from None
        reason = str(request.data.get("reason", "")).strip()
        if not reason:
            raise DomainError("Se requiere un motivo.", code="reason_required")
        in_flight = order.refunds.filter(status__in=[Refund.Status.PENDING, Refund.Status.SUCCEEDED]).aggregate(s=Sum("amount"))["s"] or ZERO
        refundable = order.total - in_flight
        if amount <= 0 or amount > refundable:
            raise DomainError(f"El reembolso debe estar entre $0.01 y ${refundable:,.2f}.", code="invalid_amount")

        restock_items = request.data.get("restock_items") or []  # [{"order_item_id": 1, "quantity": 1}]
        items = {i.pk: i for i in order.items.all()}
        returned = {}
        for m in InventoryMovement.objects.filter(order=order, type=InventoryMovement.Type.RETURN_IN):
            returned[m.reference] = returned.get(m.reference, 0) + m.quantity
        plan = []
        for row in restock_items:
            item = items.get(int(row.get("order_item_id", 0)))
            qty = int(row.get("quantity", 0))
            already = returned.get(f"{order.number}:{item.pk}" if item else "", 0)
            if not item or qty <= 0 or qty + already > item.quantity:
                raise DomainError("Las cantidades a devolver no son válidas.", code="invalid_restock")
            plan.append((item, qty))

        refund = Refund.objects.create(order=order, payment=payment, amount=amount, reason=reason[:255],
                                       restock=bool(plan), created_by=request.user)
        services.issue_refund(refund)
        for item, qty in plan:
            stock.record_manual_movement(item.product, InventoryMovement.Type.RETURN_IN, qty, user=request.user,
                                         reason=f"Devolución con el reembolso #{refund.pk}", reference=f"{order.number}:{item.pk}",
                                         unit_cost=item.unit_cost, order=order)
        audit("order.refund", request=request, resource=order, changes={"amount": amount, "reason": reason, "restocked": len(plan)})
        return Response(OrderAdminSerializer(_orders().get(pk=order.pk)).data, status=201)


class AdminReceiptView(APIView):
    permission_classes = [IsStaffRole]

    def get(self, request, public_id):
        order = get_object_or_404(_orders(), public_id=public_id)
        if order.payment_status in (PS.PENDING, PS.FAILED, PS.CANCELLED, PS.PROCESSING):
            raise DomainError("El recibo está disponible cuando se confirme el pago.", code="receipt_unavailable", status_code=409)
        return _receipt_response(order)
