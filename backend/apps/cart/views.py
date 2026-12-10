from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.catalog.serializers import ProductCardSerializer, availability_of
from apps.catalog.views import storefront_products
from apps.common.exceptions import DomainError
from apps.common.permissions import IsCustomer
from apps.orders.pricing import build_quote, quote_to_dict
from apps.orders.services import cart_lines

from .models import CartItem


class AddItemSerializer(serializers.Serializer):
    product_id = serializers.UUIDField()
    quantity = serializers.IntegerField(min_value=1, max_value=99)


class QuantitySerializer(serializers.Serializer):
    quantity = serializers.IntegerField(min_value=1, max_value=99)


def cart_payload(user, delivery_method="pickup"):
    cart, items = cart_lines(user)
    quote = build_quote([(i.product, i.quantity) for i in items], delivery_method)
    problems = {ln.product.pk: ln.problem for ln in quote.lines}
    return {
        "items": [
            {
                "id": i.pk,
                "product": ProductCardSerializer(i.product).data,
                "quantity": i.quantity,
                "unit_price": str(i.product.price),
                "line_subtotal": str(i.product.price * i.quantity),
                "problem": problems.get(i.product.pk),
            }
            for i in items
        ],
        "item_count": sum(i.quantity for i in items),
        "summary": quote_to_dict(quote),
    }


class CartView(APIView):
    permission_classes = [IsCustomer]

    def get(self, request):
        method = request.query_params.get("delivery_method", "pickup")
        return Response(cart_payload(request.user, method if method in ("pickup", "shipping") else "pickup"))

    def delete(self, request):
        CartItem.objects.filter(cart__user=request.user).delete()
        return Response(cart_payload(request.user))


class CartItemsView(APIView):
    permission_classes = [IsCustomer]

    def post(self, request):
        s = AddItemSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        product = get_object_or_404(storefront_products(), public_id=s.validated_data["product_id"])
        state = availability_of(product)
        if state in ("unavailable", "out_of_stock"):
            raise DomainError("Este producto no se puede añadir al carrito.", code=f"product_{state}", status_code=409)
        cart, _ = cart_lines(request.user)
        with transaction.atomic():
            item, created = CartItem.objects.select_for_update().get_or_create(
                cart=cart, product=product, defaults={"quantity": s.validated_data["quantity"]}
            )
            new_qty = s.validated_data["quantity"] if created else item.quantity + s.validated_data["quantity"]
            if new_qty > min(product.inventory.available, 99):
                raise DomainError(f"Solo hay {product.inventory.available} unidad(es) disponible(s).", code="insufficient_inventory", status_code=409)
            item.quantity = new_qty
            item.save()
        return Response(cart_payload(request.user), status=201)


class CartItemDetailView(APIView):
    permission_classes = [IsCustomer]

    def patch(self, request, pk):
        s = QuantitySerializer(data=request.data)
        s.is_valid(raise_exception=True)
        item = get_object_or_404(CartItem.objects.select_related("product__inventory"), pk=pk, cart__user=request.user)
        if s.validated_data["quantity"] > item.product.inventory.available:
            raise DomainError(f"Solo hay {item.product.inventory.available} unidad(es) disponible(s).", code="insufficient_inventory", status_code=409)
        item.quantity = s.validated_data["quantity"]
        item.save(update_fields=["quantity", "updated_at"])
        return Response(cart_payload(request.user))

    def delete(self, request, pk):
        get_object_or_404(CartItem, pk=pk, cart__user=request.user).delete()
        return Response(cart_payload(request.user))
