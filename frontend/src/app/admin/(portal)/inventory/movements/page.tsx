"use client";
import { Plus } from "lucide-react";
import { useCallback, useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { Input, Select } from "@/components/ui/input";
import { EmptyState, PageHeader, Skeleton } from "@/components/ui/misc";
import { Pagination, Table, Td, Th } from "@/components/ui/table";
import { MovementDialog } from "@/features/admin/movement-dialog";
import { api, type Paginated } from "@/lib/api";
import { cn, dateTime, money, qs, titleCase } from "@/lib/utils";

type Mv = { id: string; product_name: string; sku: string; type: string; quantity: number; on_hand_before: number; on_hand_after: number; reserved_before: number; reserved_after: number;
  unit_cost: string | null; reason: string; reference: string; order_number: string | null; created_by: string | null; created_at: string };
const TYPES = ["purchase_in", "sale_out", "sale_in_person", "return_in", "damage_out", "loss_out", "adjustment", "reservation", "reservation_release"];

export default function MovementsPage() {
  const [f, setF] = useState({ search: "", type: "", date_from: "", date_to: "", page: 1 });
  const [data, setData] = useState<Paginated<Mv> | null>(null);
  const [open, setOpen] = useState(false);
  const load = useCallback(() => api<Paginated<Mv>>(`/admin/inventory/movements/${qs(f)}`).then(setData).catch(() => undefined), [f]);
  useEffect(() => { const t = setTimeout(load, 250); return () => clearTimeout(t); }, [load]);
  return (
    <>
      <PageHeader title="Movimientos de inventario" description="Registro permanente. No se puede editar ni borrar; las correcciones son movimientos nuevos." actions={<Button onClick={() => setOpen(true)}><Plus /> Nuevo movimiento</Button>} />
      <div className="mb-4 grid gap-2 sm:grid-cols-4">
        <Input type="search" aria-label="Buscar" placeholder="Producto, SKU, referencia" value={f.search} onChange={(e) => setF({ ...f, search: e.target.value, page: 1 })} />
        <Select aria-label="Tipo" value={f.type} onChange={(e) => setF({ ...f, type: e.target.value, page: 1 })}><option value="">Todos los tipos</option>{TYPES.map((t) => <option key={t} value={t}>{titleCase(t)}</option>)}</Select>
        <Input type="date" aria-label="Desde" value={f.date_from} onChange={(e) => setF({ ...f, date_from: e.target.value, page: 1 })} />
        <Input type="date" aria-label="Hasta" value={f.date_to} onChange={(e) => setF({ ...f, date_to: e.target.value, page: 1 })} />
      </div>
      {!data ? <Skeleton className="h-64" /> : !data.results.length ? <EmptyState title="No hay movimientos" /> : (
        <>
          <Table>
            <thead><tr><Th>Fecha</Th><Th>Producto</Th><Th>Tipo</Th><Th className="text-right">Cant.</Th><Th className="text-right">En existencia</Th><Th className="text-right">Reservado</Th><Th className="text-right">Costo</Th><Th>Motivo / referencia</Th><Th>Por</Th></tr></thead>
            <tbody>{data.results.map((m) => (
              <tr key={m.id}><Td className="whitespace-nowrap text-xs">{dateTime(m.created_at)}</Td><Td><p>{m.product_name}</p><p className="font-mono text-xs text-muted">{m.sku}</p></Td>
                <Td>{titleCase(m.type)}</Td><Td className={cn("text-right font-semibold tabular-nums", m.quantity < 0 ? "text-danger" : "text-success")}>{m.quantity > 0 ? `+${m.quantity}` : m.quantity}</Td>
                <Td className="text-right tabular-nums">{m.on_hand_before} → {m.on_hand_after}</Td><Td className="text-right tabular-nums">{m.reserved_before} → {m.reserved_after}</Td>
                <Td className="text-right">{m.unit_cost ? money(m.unit_cost) : "—"}</Td><Td className="max-w-xs text-xs"><p>{m.reason}</p><p className="text-muted">{m.order_number ?? m.reference}</p></Td><Td className="text-xs">{m.created_by ?? "system"}</Td></tr>))}</tbody>
          </Table>
          <Pagination page={f.page} count={data.count} onPage={(page) => setF({ ...f, page })} />
        </>
      )}
      <MovementDialog key={String(open)} product={null} open={open} onClose={() => setOpen(false)} onSaved={load} />
    </>
  );
}
