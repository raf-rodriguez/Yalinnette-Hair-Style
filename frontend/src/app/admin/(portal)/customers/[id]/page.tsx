"use client";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { Badge, Card, CardHeader, PageHeader, Skeleton, Stat } from "@/components/ui/misc";
import { Table, Td, Th } from "@/components/ui/table";
import { withReauth } from "@/features/account/reauth";
import { type CustomerRow, statusTone } from "@/features/admin/customers";
import { StatusBadge } from "@/features/orders/status";
import { ask } from "@/features/ui/ask";
import { api, ApiError } from "@/lib/api";
import { dateTime, money, titleCase } from "@/lib/utils";
import { toast } from "@/stores/ui";
import type { OrderListItem } from "@/types";

type Detail = CustomerRow & { addresses: Record<string, string | boolean>[]; orders: OrderListItem[]; product_requests: { id: number; product_name: string; quantity: number; status: string; created_at: string }[]; active_sessions: number };

export default function CustomerDetail() {
  const { id } = useParams<{ id: string }>();
  const [c, setC] = useState<Detail | null>(null);
  const load = useCallback(() => api<Detail>(`/admin/customers/${id}/`).then(setC).catch(() => toast.error("Clienta no encontrada.")), [id]);
  useEffect(() => { load(); }, [load]);
  if (!c) return <Skeleton className="h-96" />;
  async function act(action: string, body: Record<string, string> = {}) {
    try { await withReauth(() => api(`/admin/customers/${id}/${action}/`, { method: "POST", body })); toast.success("Listo."); load(); }
    catch (e) { toast.error(e instanceof ApiError ? e.message : "No se pudo completar."); }
  }
  return (
    <>
      <PageHeader title={`${c.first_name} ${c.last_name}`} description={c.email}
        actions={<>
          {c.status === "blocked" ? <Button variant="outline" onClick={() => act("reactivate")}>Reactivar</Button>
            : <Button variant="danger" onClick={async () => { const reason = await ask({ title: "Bloquear clienta", message: "La clienta no podrá iniciar sesión mientras esté bloqueada.", confirmLabel: "Bloquear", danger: true, input: { label: "Motivo del bloqueo", required: true } }); if (reason) act("block", { reason }); }}>Bloquear</Button>}
          <Button variant="outline" disabled={!c.active_sessions} onClick={() => act("revoke-sessions")}>Cerrar todas las sesiones ({c.active_sessions})</Button>
        </>} />
      <div className="mb-6 grid gap-4 sm:grid-cols-4">
        <Stat label="Estado" value={<Badge tone={statusTone[c.status as keyof typeof statusTone] ?? "neutral"}>{titleCase(c.status)}</Badge>} />
        <Stat label="Órdenes pagadas" value={c.order_count} /><Stat label="Total gastado" value={money(c.total_spent)} />
        <Stat label="Seguridad" value={c.mfa_enabled ? "MFA activado" : "MFA desactivado"} hint={c.email_verified ? "Correo verificado" : "Correo sin verificar"} />
      </div>
      <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_320px]">
        <div className="space-y-6">
          <Card><CardHeader title="Órdenes" />
            <div className="p-3">{c.orders.length ? <Table className="border-0"><thead><tr><Th>Orden</Th><Th>Fecha</Th><Th>Estado</Th><Th className="text-right">Total</Th></tr></thead>
              <tbody>{c.orders.map((o) => <tr key={o.id}><Td><Link href={`/admin/orders/${o.id}`} className="text-brown hover:underline">{o.number}</Link></Td><Td>{dateTime(o.created_at)}</Td><Td><StatusBadge status={o.display_status} /></Td><Td className="text-right">{money(o.total)}</Td></tr>)}</tbody></Table>
              : <p className="p-2 text-sm text-muted">No hay órdenes.</p>}</div></Card>
          <Card><CardHeader title="Solicitudes de productos" />
            <div className="p-3">{c.product_requests.length ? <ul className="space-y-1 text-sm">{c.product_requests.map((r) => <li key={r.id}>{r.product_name} × {r.quantity} · <StatusBadge status={r.status} /> · {dateTime(r.created_at)}</li>)}</ul> : <p className="p-2 text-sm text-muted">Ninguna.</p>}</div></Card>
        </div>
        <Card className="h-fit space-y-3 p-5 text-sm">
          <p><span className="text-muted">Teléfono:</span> {c.phone_primary || "—"}{c.phone_secondary && ` / ${c.phone_secondary}`}</p>
          <p><span className="text-muted">Registrada:</span> {dateTime(c.created_at)}</p>
          <p><span className="text-muted">Último acceso:</span> {dateTime(c.last_login)}</p>
          {c.addresses.map((a, i) => <p key={i} className="border-t border-border pt-2"><Badge>{titleCase(String(a.kind))}</Badge><br />{String(a.line1)} {String(a.line2 ?? "")}{a.urbanization ? `, Urb. ${a.urbanization}` : ""}<br />{String(a.city)}, {String(a.state)} {String(a.postal_code)}</p>)}
        </Card>
      </div>
    </>
  );
}
