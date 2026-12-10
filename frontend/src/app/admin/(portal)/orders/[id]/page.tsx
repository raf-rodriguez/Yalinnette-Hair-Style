"use client";
import { Download, RotateCcw, Truck, XCircle } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Field, Input, Textarea } from "@/components/ui/input";
import { Alert, Card, CardHeader, PageHeader, Skeleton } from "@/components/ui/misc";
import { Table, Td, Th } from "@/components/ui/table";
import { withReauth } from "@/features/account/reauth";
import { CartTotals } from "@/features/checkout/totals";
import { StatusBadge } from "@/features/orders/status";
import { ask } from "@/features/ui/ask";
import { api, ApiError, download } from "@/lib/api";
import { dateTime, money, titleCase } from "@/lib/utils";
import { toast } from "@/stores/ui";
import type { OrderDetail } from "@/types";

type AdminOrder = OrderDetail & {
  customer_id: string; notes: string;
  refunds: { id: number; amount: string; status: string; reason: string; restock: boolean; created_at: string; created_by: string | null }[];
  payments: { payment_intent: string; status: string; amount: string; fee: string | null; card_brand: string; card_last4: string; livemode: boolean; created_at: string }[];
};
const NEXT: Record<string, Record<string, string[]>> = {
  pickup: { processing: ["ready_for_pickup"], ready_for_pickup: ["delivered"] },
  shipping: { processing: ["shipped"], shipped: ["delivered"] },
};

export default function AdminOrderDetail() {
  const { id } = useParams<{ id: string }>();
  const [o, setO] = useState<AdminOrder | null>(null);
  const [ful, setFul] = useState<{ status: string; tracking_number: string; note: string } | null>(null);
  const [refund, setRefund] = useState<{ amount: string; reason: string; restock: Record<number, number> } | null>(null);
  const load = useCallback(() => api<AdminOrder>(`/admin/orders/${id}/`).then(setO).catch(() => toast.error("Orden no encontrada.")), [id]);
  useEffect(() => { load(); }, [load]);
  if (!o) return <Skeleton className="h-96" />;
  const next = NEXT[o.delivery_method]?.[o.fulfillment_status] ?? [];
  const paid = ["paid", "partially_refunded"].includes(o.payment_status);
  const refundable = (Number(o.total) - Number(o.refunded_total)).toFixed(2);

  async function doRefund(e: React.FormEvent) {
    e.preventDefault();
    if (!refund) return;
    const restock_items = Object.entries(refund.restock).filter(([, q]) => q > 0).map(([k, q]) => ({ order_item_id: Number(k), quantity: q }));
    try {
      const r = await withReauth(() => api<AdminOrder>(`/admin/orders/${id}/refund/`, { method: "POST", body: { amount: refund.amount, reason: refund.reason, restock_items } }));
      setO(r); setRefund(null); toast.success("Reembolso enviado a Stripe. El estado final se confirma por webhook.");
    } catch (e2) { toast.error(e2 instanceof ApiError ? e2.message : "El reembolso falló."); }
  }

  return (
    <>
      <PageHeader title={`Orden ${o.number}`} description={`Creada ${dateTime(o.created_at)}${o.paid_at ? ` · pagada ${dateTime(o.paid_at)}` : ""}`}
        actions={<>
          {paid && next.length > 0 && <Button onClick={() => setFul({ status: next[0] ?? "", tracking_number: o.tracking_number ?? "", note: "" })}><Truck /> Actualizar entrega</Button>}
          {paid && Number(refundable) > 0 && <Button variant="outline" onClick={() => setRefund({ amount: refundable, reason: "", restock: {} })}><RotateCcw /> Reembolsar</Button>}
          {o.payment_status === "pending" && <Button variant="outline" onClick={async () => { const reason = await ask({ title: "Cancelar orden", message: "La orden se cancelará y se liberará el inventario reservado.", confirmLabel: "Cancelar orden", danger: true, input: { label: "Motivo de la cancelación" } }); if (reason === null) return; try { setO(await api<AdminOrder>(`/admin/orders/${id}/cancel/`, { method: "POST", body: { reason } })); toast.success("Orden cancelada."); } catch (e) { toast.error(e instanceof ApiError ? e.message : "No se pudo completar."); } }}><XCircle /> Cancelar</Button>}
          {paid && <Button variant="ghost" onClick={() => download(`/admin/orders/${id}/receipt/`, `${o.number}.pdf`).catch(() => toast.error("No disponible."))}><Download /> Recibo</Button>}
        </>} />
      {o.requires_attention && <Alert tone="danger" className="mb-4">Esta orden requiere atención (monto distinto, pago tardío o conflicto de inventario). Revisa los pagos y el historial abajo.</Alert>}
      <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_340px]">
        <div className="space-y-6">
          <Table>
            <thead><tr><Th>Producto</Th><Th>SKU</Th><Th className="text-right">Costo unitario</Th><Th className="text-right">Precio</Th><Th className="text-right">Cant.</Th><Th className="text-right">Subtotal</Th></tr></thead>
            <tbody>{o.items.map((i) => <tr key={i.id}><Td>{i.product_name}</Td><Td className="font-mono text-xs">{i.sku}</Td><Td className="text-right">{money(i.unit_cost)}</Td><Td className="text-right">{money(i.unit_price)}</Td><Td className="text-right">{i.quantity}</Td><Td className="text-right">{money(i.line_subtotal)}</Td></tr>)}</tbody>
          </Table>
          <Card><CardHeader title="Pagos" />
            <div className="p-4 text-sm">{o.payments.length ? o.payments.map((p) => (
              <div key={p.payment_intent} className="flex flex-wrap justify-between gap-2 border-b border-border py-2 last:border-0">
                <span><StatusBadge status={p.status} /> <span className="capitalize">{p.card_brand}</span> {p.card_last4 && `•••• ${p.card_last4}`}</span>
                <span className="text-muted">{money(p.amount)}{p.fee && ` · comisión ${money(p.fee)}`} · <span className="font-mono text-xs">{p.payment_intent}</span>{p.livemode ? " · REAL" : " · prueba"}</span>
              </div>)) : <p className="text-muted">Todavía no hay pagos.</p>}</div></Card>
          {o.refunds.length > 0 && <Card><CardHeader title="Reembolsos" />
            <div className="p-4 text-sm">{o.refunds.map((r) => <div key={r.id} className="flex justify-between border-b border-border py-2 last:border-0"><span><StatusBadge status={r.status} /> {r.reason}{r.restock && " · devuelto al inventario"}</span><span>{money(r.amount)} · {r.created_by} · {dateTime(r.created_at)}</span></div>)}</div></Card>}
          <Card><CardHeader title="Historial" />
            <ol className="space-y-2 p-4 text-sm">{o.history.map((h, i) => <li key={i}><span className="font-medium">{titleCase(h.field)}</span>: {titleCase(h.from_value || "—")} → {titleCase(h.to_value)} <span className="text-muted">· {h.actor ?? "Sistema"} · {dateTime(h.created_at)}{h.note && ` · ${h.note}`}</span></li>)}</ol></Card>
        </div>
        <div className="space-y-4">
          <Card className="space-y-2 p-5 text-sm">
            <p className="font-medium">{o.customer_name}</p><p className="text-muted">{o.customer_email}</p>
            <Link href={`/admin/customers/${o.customer_id}`} className="text-goldink hover:underline">Ver clienta</Link>
            <div className="flex justify-between pt-2"><span className="text-muted">Pago</span><StatusBadge status={o.payment_status} /></div>
            <div className="flex justify-between"><span className="text-muted">Entrega</span><StatusBadge status={o.fulfillment_status} /></div>
            <div className="flex justify-between"><span className="text-muted">Método</span><span>{titleCase(o.delivery_method)}</span></div>
            {o.tracking_number && <div className="flex justify-between"><span className="text-muted">Rastreo</span><span>{o.tracking_number}</span></div>}
            {o.shipping_address?.line1 && <p className="border-t border-border pt-2">{o.shipping_address.recipient_name}<br />{o.shipping_address.line1} {o.shipping_address.line2}<br />{o.shipping_address.city}, {o.shipping_address.state} {o.shipping_address.postal_code}</p>}
          </Card>
          <Card className="p-5"><CartTotals summary={o} />{Number(o.refunded_total) > 0 && <p className="mt-2 text-sm text-danger">Reembolsado {money(o.refunded_total)}</p>}</Card>
        </div>
      </div>
      <Dialog open={!!ful} onOpenChange={(v) => !v && setFul(null)} title="Actualizar entrega">
        {ful && (
          <form className="space-y-4" onSubmit={async (e) => { e.preventDefault(); try { setO(await api<AdminOrder>(`/admin/orders/${id}/fulfillment/`, { method: "POST", body: ful })); setFul(null); toast.success("Entrega actualizada; se notificó a la clienta."); } catch (e2) { toast.error(e2 instanceof ApiError ? e2.message : "No se pudo completar."); } }}>
            <fieldset className="space-y-2"><legend className="text-sm font-medium">Estado nuevo</legend>{next.map((s) => <label key={s} className="flex items-center gap-2 text-sm"><input type="radio" name="fs" checked={ful.status === s} onChange={() => setFul({ ...ful, status: s })} className="accent-[var(--yb-brown)]" />{titleCase(s)}</label>)}</fieldset>
            {o.delivery_method === "shipping" && <Field label="Número de rastreo" htmlFor="tn"><Input id="tn" value={ful.tracking_number} onChange={(e) => setFul({ ...ful, tracking_number: e.target.value })} /></Field>}
            <Field label="Nota (opcional)" htmlFor="fn"><Textarea id="fn" value={ful.note} onChange={(e) => setFul({ ...ful, note: e.target.value })} /></Field>
            <div className="flex justify-end"><Button type="submit">Guardar</Button></div>
          </form>
        )}
      </Dialog>
      <Dialog open={!!refund} onOpenChange={(v) => !v && setRefund(null)} title="Emitir reembolso" description={`Reembolsable: ${money(refundable)}. Se procesa con Stripe y requiere confirmar tu identidad.`} wide>
        {refund && (
          <form className="space-y-4" onSubmit={doRefund}>
            <div className="grid gap-4 sm:grid-cols-2">
              <Field label="Cantidad (USD)" htmlFor="ra"><Input id="ra" inputMode="decimal" required value={refund.amount} onChange={(e) => setRefund({ ...refund, amount: e.target.value })} /></Field>
              <Field label="Motivo" htmlFor="rr"><Input id="rr" required value={refund.reason} onChange={(e) => setRefund({ ...refund, reason: e.target.value })} /></Field>
            </div>
            <div><p className="mb-2 text-sm font-medium">Devolver artículos al inventario (opcional)</p>
              {o.items.map((i) => <div key={i.id} className="flex items-center justify-between gap-3 py-1 text-sm"><span>{i.product_name} (vendidos {i.quantity})</span>
                <Input type="number" min={0} max={i.quantity} aria-label={`Unidades de ${i.product_name} que vuelven al inventario`} className="w-24" value={refund.restock[i.id] ?? 0} onChange={(e) => setRefund({ ...refund, restock: { ...refund.restock, [i.id]: Number(e.target.value) } })} /></div>)}
            </div>
            <Alert tone="warning">En modo real los reembolsos mueven dinero. En desarrollo solo se usa el modo de prueba de Stripe.</Alert>
            <div className="flex justify-end"><Button type="submit" variant="danger">Emitir reembolso</Button></div>
          </form>
        )}
      </Dialog>
    </>
  );
}
