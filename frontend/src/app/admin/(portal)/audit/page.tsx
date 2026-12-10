"use client";
import { useEffect, useState } from "react";

import { Dialog } from "@/components/ui/dialog";
import { Input, Select } from "@/components/ui/input";
import { Badge, EmptyState, PageHeader, Skeleton } from "@/components/ui/misc";
import { Pagination, Table, Td, Th } from "@/components/ui/table";
import { api, type Paginated } from "@/lib/api";
import { titleCase, dateTime, qs } from "@/lib/utils";

type Log = { id: string; timestamp: string; actor_email: string; action: string; resource_type: string; resource_id: string; result: string; ip_address: string; user_agent: string; correlation_id: string; changes: unknown };

export default function AuditPage() {
  const [f, setF] = useState({ search: "", action: "", result: "", date_from: "", date_to: "", page: 1 });
  const [data, setData] = useState<Paginated<Log> | null>(null);
  const [sel, setSel] = useState<Log | null>(null);
  useEffect(() => { const t = setTimeout(() => api<Paginated<Log>>(`/admin/audit/${qs(f)}`).then(setData).catch(() => setData({ count: 0, next: null, previous: null, results: [] })), 250); return () => clearTimeout(t); }, [f]);
  return (
    <>
      <PageHeader title="Auditoría" description="Registro permanente de eventos de seguridad y del negocio. Los datos sensibles se ocultan." />
      <div className="mb-4 grid gap-2 sm:grid-cols-2 lg:grid-cols-5">
        <Input type="search" aria-label="Buscar" placeholder="Usuario, recurso, IP" value={f.search} onChange={(e) => setF({ ...f, search: e.target.value, page: 1 })} />
        <Input aria-label="Prefijo de acción" placeholder="Acción (ej. auth.)" value={f.action} onChange={(e) => setF({ ...f, action: e.target.value, page: 1 })} />
        <Select aria-label="Resultado" value={f.result} onChange={(e) => setF({ ...f, result: e.target.value, page: 1 })}><option value="">Cualquier resultado</option><option value="success">Éxito</option><option value="failure">Falla</option><option value="denied">Denegado</option></Select>
        <Input type="date" aria-label="Desde" value={f.date_from} onChange={(e) => setF({ ...f, date_from: e.target.value, page: 1 })} />
        <Input type="date" aria-label="Hasta" value={f.date_to} onChange={(e) => setF({ ...f, date_to: e.target.value, page: 1 })} />
      </div>
      {!data ? <Skeleton className="h-64" /> : !data.results.length ? <EmptyState title="No hay eventos" /> : (
        <>
          <Table>
            <thead><tr><Th>Cuándo</Th><Th>Usuario</Th><Th>Acción</Th><Th>Recurso</Th><Th>Resultado</Th><Th>IP</Th></tr></thead>
            <tbody>{data.results.map((l) => (
              <tr key={l.id} className="cursor-pointer hover:bg-champagne/30" onClick={() => setSel(l)} tabIndex={0} onKeyDown={(e) => e.key === "Enter" && setSel(l)}>
                <Td className="whitespace-nowrap text-xs">{dateTime(l.timestamp)}</Td><Td className="text-xs">{l.actor_email || "anonymous"}</Td><Td className="font-mono text-xs">{l.action}</Td>
                <Td className="text-xs">{l.resource_type} {l.resource_id && <span className="text-muted">{l.resource_id.slice(0, 12)}</span>}</Td>
                <Td><Badge tone={l.result === "success" ? "success" : "danger"}>{titleCase(l.result)}</Badge></Td><Td className="text-xs">{l.ip_address}</Td></tr>))}</tbody>
          </Table>
          <Pagination page={f.page} count={data.count} onPage={(page) => setF({ ...f, page })} />
        </>
      )}
      <Dialog open={!!sel} onOpenChange={(o) => !o && setSel(null)} title="Evento de auditoría" wide>
        {sel && <pre className="max-h-[60vh] overflow-auto rounded-lg bg-champagne/50 p-4 text-xs">{JSON.stringify(sel, null, 2)}</pre>}
      </Dialog>
    </>
  );
}
