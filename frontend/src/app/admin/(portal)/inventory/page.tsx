"use client";
import { Download, PackagePlus } from "lucide-react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useCallback, useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { Input, Select } from "@/components/ui/input";
import { Badge, EmptyState, PageHeader, Skeleton, Stat } from "@/components/ui/misc";
import { Pagination, Table, Td, Th } from "@/components/ui/table";
import { MovementDialog } from "@/features/admin/movement-dialog";
import { api, download, type Paginated } from "@/lib/api";
import { cn, dateTime, money, qs, titleCase } from "@/lib/utils";
import { toast } from "@/stores/ui";

type InvRow = { id: string; sku: string; name: string; brand: string; category: string; image_url: string | null; unit_cost: string; price: string;
  on_hand: number; reserved: number; available: number; min_stock: number; status: string; state: string; last_movement_at: string | null; inventory_value: string };
const stateTone = { available: "success", low_stock: "warning", out_of_stock: "danger", blocked: "muted" } as const;

function Inventory() {
  const params = useSearchParams();
  const [f, setF] = useState({ search: "", category: "", state: params.get("state") ?? "", page: 1 });
  const [data, setData] = useState<(Paginated<InvRow> & { total_inventory_value: string }) | null>(null);
  const [cats, setCats] = useState<{ id: number; name: string }[]>([]);
  const [move, setMove] = useState<InvRow | null>(null);
  const load = useCallback(() => api<Paginated<InvRow> & { total_inventory_value: string }>(`/admin/inventory/${qs(f)}`).then(setData).catch(() => undefined), [f]);
  useEffect(() => { const t = setTimeout(load, 250); return () => clearTimeout(t); }, [load]);
  useEffect(() => { api<{ id: number; name: string }[]>("/admin/categories/").then(setCats).catch(() => undefined); }, []);
  return (
    <>
      <PageHeader title="Inventario" description="Vista de solo lectura. Cada cambio queda como un movimiento; las existencias no se editan directamente."
        actions={<>
          <Button variant="outline" onClick={() => download(`/admin/inventory/export/${qs({ ...f, page: undefined, format: "xlsx" })}`, "inventory.xlsx").catch(() => toast.error("No se pudo exportar."))}><Download /> Excel</Button>
          <Button variant="outline" onClick={() => download(`/admin/inventory/export/${qs({ ...f, page: undefined, format: "pdf" })}`, "inventory.pdf").catch(() => toast.error("No se pudo exportar."))}><Download /> PDF</Button>
          <Button asChild><Link href="/admin/inventory/movements">Historial de movimientos</Link></Button>
        </>} />
      {data && <div className="mb-4 grid gap-4 sm:grid-cols-3"><Stat label="Valor del inventario (al costo)" value={money(data.total_inventory_value)} /><Stat label="Productos en la lista" value={data.count} /></div>}
      <div className="mb-4 grid gap-2 sm:grid-cols-3">
        <Input type="search" aria-label="Buscar" placeholder="Nombre, SKU o marca" value={f.search} onChange={(e) => setF({ ...f, search: e.target.value, page: 1 })} />
        <Select aria-label="Categoría" value={f.category} onChange={(e) => setF({ ...f, category: e.target.value, page: 1 })}><option value="">Todas las categorías</option>{cats.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</Select>
        <Select aria-label="Estado de existencias" value={f.state} onChange={(e) => setF({ ...f, state: e.target.value, page: 1 })}><option value="">Cualquier estado</option><option value="available">Disponible</option><option value="low_stock">Quedan pocos</option><option value="out_of_stock">Agotado</option><option value="blocked">Bloqueada</option></Select>
      </div>
      {!data ? <Skeleton className="h-64" /> : !data.results.length ? <EmptyState title="No hay productos" /> : (
        <>
          <Table>
            <thead><tr><Th /><Th>Producto</Th><Th>SKU</Th><Th>Categoría</Th><Th className="text-right">En existencia</Th><Th className="text-right">Reservado</Th><Th className="text-right">Disponible</Th><Th className="text-right">Mín.</Th><Th className="text-right">Valor</Th><Th>Estado</Th><Th>Último movimiento</Th><Th /></tr></thead>
            <tbody>{data.results.map((r) => (
              <tr key={r.id}>
                <Td>{r.image_url ? (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img src={r.image_url} alt="" className={cn("size-9 rounded object-cover", r.state === "out_of_stock" && "img-soldout")} />
                ) : <span className="block size-9 rounded bg-champagne" />}</Td>
                <Td><p className="font-medium">{r.name}</p><p className="text-xs text-muted">{r.brand}</p></Td><Td className="font-mono text-xs">{r.sku}</Td><Td>{r.category}</Td>
                <Td className="text-right">{r.on_hand}</Td><Td className="text-right">{r.reserved}</Td><Td className="text-right font-semibold">{r.available}</Td><Td className="text-right">{r.min_stock}</Td>
                <Td className="text-right">{money(r.inventory_value)}</Td><Td><Badge tone={stateTone[r.state as keyof typeof stateTone] ?? "neutral"}>{titleCase(r.state)}</Badge></Td>
                <Td className="text-xs">{dateTime(r.last_movement_at)}</Td>
                <Td><Button variant="ghost" size="icon" aria-label={`Registrar movimiento de ${r.name}`} onClick={() => setMove(r)}><PackagePlus /></Button></Td>
              </tr>))}</tbody>
          </Table>
          <Pagination page={f.page} count={data.count} onPage={(page) => setF({ ...f, page })} />
        </>
      )}
      <MovementDialog key={move?.id ?? "none"} product={move} onClose={() => setMove(null)} onSaved={load} />
    </>
  );
}
export default function Page() { return <Suspense><Inventory /></Suspense>; }
