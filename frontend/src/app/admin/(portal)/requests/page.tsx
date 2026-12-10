"use client";
import { Mail } from "lucide-react";
import { useCallback, useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { Input, Select } from "@/components/ui/input";
import { Card, CardHeader, EmptyState, PageHeader, Skeleton } from "@/components/ui/misc";
import { Pagination, Table, Td, Th } from "@/components/ui/table";
import { AvailabilityBadge } from "@/features/catalog/product-card";
import { StatusBadge } from "@/features/orders/status";
import { api, ApiError, type Paginated } from "@/lib/api";
import { dateTime, qs, titleCase } from "@/lib/utils";
import { toast } from "@/stores/ui";
import type { Availability } from "@/types";

type Req = { id: number; product_id: string; product_name: string; quantity: number; note: string; status: string; availability: Availability; created_at: string; notified_at: string | null; customer_name: string; customer_email: string; product_request_total: number };
type Sum = { product_id: string; name: string; sku: string; active_requests: number; availability: Availability };

export default function RequestsAdmin() {
  const [f, setF] = useState({ search: "", status: "", page: 1 });
  const [data, setData] = useState<Paginated<Req> | null>(null);
  const [summary, setSummary] = useState<Sum[]>([]);
  const load = useCallback(() => {
    api<Paginated<Req>>(`/admin/requests/${qs(f)}`).then(setData).catch(() => undefined);
    api<Sum[]>("/admin/requests/summary/").then(setSummary).catch(() => undefined);
  }, [f]);
  useEffect(() => { const t = setTimeout(load, 250); return () => clearTimeout(t); }, [load]);
  async function notify(s: Sum) {
    try { const r = await api<{ notified: number }>(`/admin/requests/notify/${s.product_id}/`, { method: "POST" }); toast.success(`${r.notified ?? 0} clienta(s) notificada(s).`); load(); }
    catch (e) { toast.error(e instanceof ApiError ? e.message : "No se pudo completar."); }
  }
  return (
    <>
      <PageHeader title="Solicitudes de productos" description="Interés de las clientas en productos agotados. Las solicitudes nunca crean órdenes ni cargos." />
      <Card className="mb-6"><CardHeader title="Más solicitados" description="Productos con solicitudes activas" />
        <div className="p-4">{!summary.filter((s) => s.active_requests > 0).length ? <p className="text-sm text-muted">No hay solicitudes activas.</p> : (
          <ul className="divide-y divide-border">{summary.filter((s) => s.active_requests > 0).map((s) => (
            <li key={s.product_id} className="flex flex-wrap items-center gap-3 py-2 text-sm"><span className="flex-1 font-medium">{s.name} <span className="font-mono text-xs text-muted">{s.sku}</span></span>
              <span>{s.active_requests} solicitud(es)</span><AvailabilityBadge a={s.availability} />
              <Button size="sm" variant="outline" disabled={!["in_stock", "low_stock"].includes(s.availability)} onClick={() => notify(s)}><Mail /> Avisar que está disponible</Button></li>))}</ul>)}</div></Card>
      <div className="mb-4 grid gap-2 sm:grid-cols-3">
        <Input type="search" aria-label="Buscar" placeholder="Producto, SKU o clienta" value={f.search} onChange={(e) => setF({ ...f, search: e.target.value, page: 1 })} />
        <Select aria-label="Estado" value={f.status} onChange={(e) => setF({ ...f, status: e.target.value, page: 1 })}><option value="">Cualquier estado</option>{["pending", "available", "notified", "closed"].map((s) => <option key={s} value={s}>{titleCase(s)}</option>)}</Select>
      </div>
      {!data ? <Skeleton className="h-64" /> : !data.results.length ? <EmptyState title="No hay solicitudes" /> : (
        <>
          <Table>
            <thead><tr><Th>Fecha</Th><Th>Producto</Th><Th>Clienta</Th><Th className="text-right">Cant.</Th><Th>Existencias</Th><Th>Estado</Th><Th /></tr></thead>
            <tbody>{data.results.map((r) => (
              <tr key={r.id}><Td className="text-xs">{dateTime(r.created_at)}</Td><Td><p>{r.product_name}</p><p className="text-xs text-muted">{r.product_request_total} solicitudes en total</p></Td>
                <Td><p>{r.customer_name}</p><p className="text-xs text-muted">{r.customer_email}</p></Td><Td className="text-right">{r.quantity}</Td>
                <Td><AvailabilityBadge a={r.availability} /></Td><Td><StatusBadge status={r.status} />{r.notified_at && <p className="text-xs text-muted">{dateTime(r.notified_at)}</p>}</Td>
                <Td>{r.status !== "closed" && <Button variant="ghost" size="sm" onClick={async () => { await api(`/admin/requests/${r.id}/status/`, { method: "POST", body: { status: "closed" } }).catch(() => toast.error("No se pudo completar.")); load(); }}>Cerrar</Button>}</Td></tr>))}</tbody>
          </Table>
          <Pagination page={f.page} count={data.count} onPage={(page) => setF({ ...f, page })} />
        </>
      )}
    </>
  );
}
