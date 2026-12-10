"use client";
import { AlertTriangle, Trash2 } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { Alert, Card, EmptyState, PageHeader, Skeleton } from "@/components/ui/misc";
import { QuantityStepper } from "@/features/catalog/product-card";
import { CartTotals } from "@/features/checkout/totals";
import { api, ApiError } from "@/lib/api";
import { cn, money } from "@/lib/utils";
import { useCart } from "@/stores/cart";
import { toast } from "@/stores/ui";
import type { Cart } from "@/types";

export default function CartPage() {
  const { cart, refresh, setCart } = useCart();
  const [busy, setBusy] = useState<number | null>(null);
  useEffect(() => { refresh().catch(() => undefined); }, [refresh]);

  async function mutate(id: number, fn: () => Promise<Cart>) {
    setBusy(id);
    try { setCart(await fn()); } catch (e) { toast.error(e instanceof ApiError ? e.message : "No se pudo actualizar el carrito."); } finally { setBusy(null); }
  }

  if (!cart) return <div className="space-y-3"><Skeleton className="h-9 w-48" /><Skeleton className="h-28" /><Skeleton className="h-28" /></div>;
  if (!cart.items.length) return (<><PageHeader title="Tu carrito" /><EmptyState title="Tu carrito está vacío" description="Descubre productos seleccionados por Yalinnette Beauty." action={<Button asChild><Link href="/products">Ver productos</Link></Button>} /></>);
  const blocked = cart.summary.problems.length > 0;

  return (
    <>
      <PageHeader title="Tu carrito" description={`${cart.item_count} artículo${cart.item_count === 1 ? "" : "s"} · los precios y la disponibilidad se confirman al pagar`}
        actions={<Button variant="ghost" onClick={() => mutate(-1, () => api<Cart>("/cart/", { method: "DELETE" }))}>Vaciar carrito</Button>} />
      <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_360px]">
        <ul className="space-y-3">
          {cart.items.map((i) => (
            <li key={i.id}>
              <Card className={cn("flex gap-4 p-4", i.problem && "border-danger/40")}>
                <Link href={`/products/${i.product.slug}`} className="size-24 shrink-0 overflow-hidden rounded-lg bg-champagne">
                  {i.product.image_url ? (
                    // eslint-disable-next-line @next/next/no-img-element
                    <img src={i.product.image_url} alt={i.product.name} className={cn("size-full object-cover", i.product.availability === "out_of_stock" && "img-soldout")} />
                  ) : <span className="flex size-full items-center justify-center font-display text-3xl text-nude">Y</span>}
                </Link>
                <div className="flex min-w-0 flex-1 flex-col gap-1">
                  <Link href={`/products/${i.product.slug}`} className="font-medium text-dark hover:underline">{i.product.name}</Link>
                  <p className="text-xs text-muted">{i.product.brand} · SKU {i.product.sku}</p>
                  <p className="text-sm text-brown">{money(i.unit_price)} cada uno</p>
                  {i.problem && <p className="flex items-center gap-1 text-xs text-danger" role="alert"><AlertTriangle className="size-3.5" />{i.problem}</p>}
                  <div className="mt-auto flex flex-wrap items-center justify-between gap-3 pt-2">
                    <QuantityStepper value={i.quantity} max={Math.max(i.quantity, Math.min(99, i.product.available_quantity))} disabled={busy === i.id}
                      onChange={(q) => mutate(i.id, () => api<Cart>(`/cart/items/${i.id}/`, { method: "PATCH", body: { quantity: q } }))} label={`Cantidad de ${i.product.name}`} />
                    <div className="flex items-center gap-3">
                      <span className="font-semibold text-dark">{money(i.line_subtotal)}</span>
                      <Button variant="ghost" size="icon" aria-label={`Quitar ${i.product.name}`} disabled={busy === i.id}
                        onClick={() => mutate(i.id, () => api<Cart>(`/cart/items/${i.id}/`, { method: "DELETE" }))}><Trash2 /></Button>
                    </div>
                  </div>
                </div>
              </Card>
            </li>
          ))}
        </ul>
        <Card className="h-fit p-5 lg:sticky lg:top-24">
          <h2 className="mb-3 text-xl text-brown">Resumen de la orden</h2>
          <CartTotals summary={cart.summary} estimate />
          {blocked && <Alert tone="danger" className="mt-4">Algunos artículos requieren tu atención antes de pagar.</Alert>}
          <Button asChild={!blocked} size="lg" className="mt-5 w-full" disabled={blocked}>{blocked ? <span>Proceder al pago</span> : <Link href="/checkout">Proceder al pago</Link>}</Button>
          <Link href="/products" className="mt-3 block text-center text-sm text-goldink hover:underline">Seguir comprando</Link>
        </Card>
      </div>
    </>
  );
}
