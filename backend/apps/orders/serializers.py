from rest_framework import serializers

from .models import Order, OrderItem, OrderStatusHistory


class OrderItemSerializer(serializers.ModelSerializer):
    product_slug = serializers.CharField(source="product.slug", read_only=True)

    class Meta:
        model = OrderItem
        fields = ["id", "product_name", "sku", "brand", "category_name", "unit_price", "quantity", "line_subtotal", "line_tax", "product_slug"]


class OrderAdminItemSerializer(OrderItemSerializer):
    class Meta(OrderItemSerializer.Meta):
        fields = OrderItemSerializer.Meta.fields + ["unit_cost"]


class HistorySerializer(serializers.ModelSerializer):
    actor = serializers.CharField(source="actor.email", default=None)

    class Meta:
        model = OrderStatusHistory
        fields = ["field", "from_value", "to_value", "note", "actor", "created_at"]


class OrderListSerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(source="public_id")
    item_count = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = ["id", "number", "created_at", "paid_at", "total", "payment_status", "fulfillment_status",
                  "display_status", "delivery_method", "item_count"]

    def get_item_count(self, obj):
        return sum(i.quantity for i in obj.items.all())


class AdminOrderListSerializer(OrderListSerializer):
    class Meta(OrderListSerializer.Meta):
        fields = OrderListSerializer.Meta.fields + ["customer_name", "customer_email", "requires_attention"]


class OrderDetailSerializer(OrderListSerializer):
    items = OrderItemSerializer(many=True)
    history = HistorySerializer(many=True)
    payment = serializers.SerializerMethodField()

    class Meta(OrderListSerializer.Meta):
        fields = OrderListSerializer.Meta.fields + [
            "items", "history", "subtotal", "discount_total", "shipping_total", "tax_total", "tax_rate_percent",
            "refunded_total", "shipping_address", "tracking_number", "payment", "customer_name", "customer_email",
        ]

    def get_payment(self, obj):
        p = obj.payments.order_by("-created_at").first()
        if not p:
            return None
        return {"status": p.status, "card_brand": p.card_brand, "card_last4": p.card_last4, "succeeded_at": p.succeeded_at,
                "failure_message": p.failure_message}


class OrderAdminSerializer(OrderDetailSerializer):
    items = OrderAdminItemSerializer(many=True)
    customer_id = serializers.UUIDField(source="customer.public_id")
    refunds = serializers.SerializerMethodField()
    payments = serializers.SerializerMethodField()

    class Meta(OrderDetailSerializer.Meta):
        fields = OrderDetailSerializer.Meta.fields + ["customer_id", "requires_attention", "refunds", "payments", "notes"]

    def get_refunds(self, obj):
        return [{"id": r.pk, "amount": str(r.amount), "status": r.status, "reason": r.reason, "restock": r.restock,
                 "created_at": r.created_at, "created_by": getattr(r.created_by, "email", None)} for r in obj.refunds.all()]

    def get_payments(self, obj):
        return [{"payment_intent": p.stripe_payment_intent_id, "status": p.status, "amount": str(p.amount),
                 "fee": str(p.fee) if p.fee is not None else None, "card_brand": p.card_brand, "card_last4": p.card_last4,
                 "livemode": p.livemode, "created_at": p.created_at} for p in obj.payments.all()]
