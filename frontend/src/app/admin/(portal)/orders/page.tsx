"use client";
import { AlertTriangle } from "lucide-react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";

import { Input, Select } from "@/components/ui/input";
import { EmptyState, PageHeader, Skeleton } from "@/components/ui/misc";
import { Pagination, Table, Td, Th } from "@/components/ui/table";
import { StatusBadge } from "@/features/orders/status";
import { api, type Paginated } from "@/lib/api";
import { dateTime, money, qs, titleCase } from "@/lib/utils";
import type { OrderListItem } from "@/types";

function Orders() {
  const params = useSearchParams();
  const [f, setF] = useState({ search: "", payment_status: "", fulfillment_status: "", date_from: "", date_to: "", attention: params.get("attention") ?? "", customer: params.get("customer") ?? "", page: 1 });
  const [data, setData] = useState<Paginated<OrderListItem> | null>(null);
  useEffect(() => { const t = setTimeout(() => api<Paginated<OrderListItem>>(`/admin/orders/${qs(f)}`).then(setData).catch(() => undefined), 250); return () => clearTimeout(t); }, [f]);
  return (
    <>
      <PageHeader title="Órdenes" description="Una orden queda pagada solo con un webhook verificado de Stripe." />
      <div className="mb-4 grid gap-2 sm:grid-cols-2 lg:grid-cols-6">
        <Input className="lg:col-span-2" type="search" aria-label="Buscar órdenes" placeholder="Núm. de orden, nombre o correo de la clienta" value={f.search} onChange={(e) => setF({ ...f, search: e.target.value, page: 1 })} />
        <Select aria-label="Estado de pago" value={f.payment_status} onChange={(e) => setF({ ...f, payment_status: e.target.value, page: 1 })}><option value="">Cualquier pago</option>{["pending", "processing", "paid", "failed", "cancelled", "refunded", "partially_refunded"].map((s) => <option key={s} value={s}>{titleCase(s)}</option>)}</Select>
        <Select aria-label="Estado de entrega" value={f.fulfillment_status} onChange={(e) => setF({ ...f, fulfillment_status: e.target.value, page: 1 })}><option value="">Cualquier entrega</option>{["unfulfilled", "processing", "ready_for_pickup", "shipped", "delivered", "cancelled"].map((s) => <option key={s} value={s}>{titleCase(s)}</option>)}</Select>
        <Input type="date" aria-label="Desde la fecha" value={f.date_from} onChange={(e) => setF({ ...f, date_from: e.target.value, page: 1 })} />
        <Input type="date" aria-label="Hasta la fecha" value={f.date_to} onChange={(e) => setF({ ...f, date_to: e.target.value, page: 1 })} />
      </div>
      <label className="mb-4 flex items-center gap-2 text-sm"><input type="checkbox" className="size-4 accent-[var(--yb-brown)]" checked={f.attention === "1"} onChange={(e) => setF({ ...f, attention: e.target.checked ? "1" : "", page: 1 })} /> Solo órdenes que requieren atención</label>
      {!data ? <Skeleton className="h-64" /> : !data.results.length ? <EmptyState title="No se encontraron órdenes" /> : (
        <>
          <Table>
            <thead><tr><Th>Orden</Th><Th>Fecha</Th><Th>Clienta</Th><Th>Artículos</Th><Th>Método</Th><Th>Pago</Th><Th>Estado de entrega</Th><Th className="text-right">Total</Th></tr></thead>
            <tbody>{data.results.map((o) => (
              <tr key={o.id} className="hover:bg-champagne/30">
                <Td><Link href={`/admin/orders/${o.id}`} className="font-medium text-brown hover:underline">{o.number}</Link>{o.requires_attention && <AlertTriangle className="ml-1 inline size-4 text-danger" aria-label="Requiere atención" />}</Td>
                <Td>{dateTime(o.created_at)}</Td><Td><p>{o.customer_name}</p><p className="text-xs text-muted">{o.customer_email}</p></Td><Td>{o.item_count}</Td><Td>{titleCase(o.delivery_method)}</Td>
                <Td><StatusBadge status={o.payment_status} /></Td><Td><StatusBadge status={o.fulfillment_status} /></Td><Td className="text-right tabular-nums">{money(o.total)}</Td>
              </tr>))}</tbody>
          </Table>
          <Pagination page={f.page} count={data.count} onPage={(page) => setF({ ...f, page })} />
        </>
      )}
    </>
  );
}
export default function Page() { return <Suspense><Orders /></Suspense>; }
