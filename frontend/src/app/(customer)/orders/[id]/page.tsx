"use client";
import { Download, XCircle } from "lucide-react";
import Link from "next/link";
import { useParams, useSearchParams } from "next/navigation";
import { Suspense, useCallback, useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { Alert, Card, EmptyState, PageHeader, Skeleton } from "@/components/ui/misc";
import { Table, Td, Th } from "@/components/ui/table";
import { CartTotals } from "@/features/checkout/totals";
import { StatusBadge } from "@/features/orders/status";
import { ask } from "@/features/ui/ask";
import { api, ApiError, download } from "@/lib/api";
import { dateTime, money, titleCase } from "@/lib/utils";
import { useCart } from "@/stores/cart";
import { toast } from "@/stores/ui";
import type { OrderDetail } from "@/types";

function Order() {
  const { id } = useParams<{ id: string }>();
  const fromCheckout = useSearchParams().get("checkout") === "1";
  const [o, setO] = useState<OrderDetail | null | "missing">(null);
  const [polls, setPolls] = useState(0);
  const load = useCallback(() => api<OrderDetail>(`/orders/${id}/`).then(setO).catch(() => setO("missing")), [id]);
  useEffect(() => { load(); }, [load]);
  // After checkout, wait for the Stripe webhook to confirm payment (the browser never marks an order paid).
  useEffect(() => {
    if (!fromCheckout || o === null || o === "missing" || polls >= 20) return;
    if (!["pending", "processing"].includes(o.payment_status)) { if (o.payment_status === "paid") useCart.getState().refresh().catch(() => undefined); return; }
    const t = setTimeout(() => { setPolls((n) => n + 1); load(); }, 3000);
    return () => clearTimeout(t);
  }, [fromCheckout, o, polls, load]);

  if (o === null) return <Skeleton className="h-96" />;
  if (o === "missing") return <EmptyState title="Orden no encontrada" action={<Button asChild><Link href="/orders">Mis órdenes</Link></Button>} />;
  const addr = o.shipping_address ?? {};

  async function cancel() {
    if ((await ask({ title: "Cancelar orden", message: "¿Cancelar esta orden sin pagar? Los artículos reservados se liberarán.", confirmLabel: "Cancelar orden", danger: true })) === null) return;
    try { setO(await api<OrderDetail>(`/orders/${id}/cancel/`, { method: "POST" })); toast.success("Orden cancelada."); }
    catch (e) { toast.error(e instanceof ApiError ? e.message : "No se pudo cancelar."); }
  }

  return (
    <>
      <PageHeader title={`Orden ${o.number}`} description={`Hecha el ${dateTime(o.created_at)}`}
        actions={<>
          {o.payment_status === "pending" && <Button variant="outline" onClick={cancel}><XCircle /> Cancelar orden</Button>}
          {["paid", "refunded", "partially_refunded"].includes(o.payment_status) && <Button variant="outline" onClick={() => download(`/orders/${id}/receipt/`, `${o.number}.pdf`).catch(() => toast.error("El recibo no está disponible."))}><Download /> Recibo (PDF)</Button>}
        </>} />
      {fromCheckout && ["pending", "processing"].includes(o.payment_status) && <Alert className="mb-4">Estamos confirmando tu pago con Stripe. Esta página se actualiza sola.</Alert>}
      {fromCheckout && o.payment_status === "paid" && <Alert tone="success" className="mb-4">¡Gracias! Tu pago fue confirmado. Te enviamos un correo de confirmación.</Alert>}
      {o.payment_status === "failed" && <Alert tone="danger" className="mb-4">{o.payment?.failure_message || "El pago falló."} No se hizo ningún cargo.</Alert>}
      <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_340px]">
        <div className="space-y-6">
          <Table className="[&_table]:min-w-[34rem]">
            <thead><tr><Th>Producto</Th><Th>SKU</Th><Th className="text-right">Precio</Th><Th className="text-right">Cant.</Th><Th className="text-right">Subtotal</Th></tr></thead>
            <tbody>{o.items.map((i) => (
              <tr key={i.id}><Td>{i.product_slug ? <Link href={`/products/${i.product_slug}`} className="hover:underline">{i.product_name}</Link> : i.product_name}</Td>
                <Td className="text-muted">{i.sku}</Td><Td className="text-right tabular-nums">{money(i.unit_price)}</Td><Td className="text-right">{i.quantity}</Td><Td className="text-right tabular-nums">{money(i.line_subtotal)}</Td></tr>))}
            </tbody>
          </Table>
          <Card className="p-5">
            <h2 className="mb-3 text-xl text-brown">Historial de estado</h2>
            <ol className="space-y-3 border-l-2 border-champagne pl-4">
              {o.history.map((h, idx) => (
                <li key={idx} className="text-sm"><p className="font-medium text-dark">{titleCase(h.field)}: {titleCase(h.to_value)}</p>
                  <p className="text-xs text-muted">{dateTime(h.created_at)}{h.note && ` · ${h.note}`}</p></li>))}
            </ol>
          </Card>
        </div>
        <div className="space-y-4">
          <Card className="space-y-3 p-5 text-sm">
            <div className="flex justify-between"><span className="text-muted">Estado</span><StatusBadge status={o.display_status} /></div>
            <div className="flex justify-between"><span className="text-muted">Pago</span><StatusBadge status={o.payment_status} /></div>
            {o.payment?.card_last4 && <div className="flex justify-between"><span className="text-muted">Tarjeta</span><span className="capitalize">{o.payment.card_brand} •••• {o.payment.card_last4}</span></div>}
            <div className="flex justify-between"><span className="text-muted">Entrega</span><span>{titleCase(o.delivery_method)}</span></div>
            {o.tracking_number && <div className="flex justify-between"><span className="text-muted">Rastreo</span><span>{o.tracking_number}</span></div>}
            {o.delivery_method === "shipping" && addr.line1 && <p className="border-t border-border pt-3">{addr.recipient_name}<br />{addr.line1}{addr.line2 && `, ${addr.line2}`}<br />{addr.city}, {addr.state} {addr.postal_code}</p>}
          </Card>
          <Card className="p-5"><CartTotals summary={o} />
            {Number(o.refunded_total) > 0 && <p className="mt-3 text-sm text-success">Reembolsado: {money(o.refunded_total)}</p>}</Card>
        </div>
      </div>
    </>
  );
}
export default function Page() { return <Suspense><Order /></Suspense>; }
