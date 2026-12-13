"use client";
import { Archive, Ban, Eye, Undo2 } from "lucide-react";
import { useCallback, useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { Input, Select } from "@/components/ui/input";
import { Badge, EmptyState, PageHeader, Skeleton } from "@/components/ui/misc";
import { Pagination, Table, Td, Th } from "@/components/ui/table";
import type { AdminProduct, Cat } from "@/features/admin/product-dialog";
import { AvailabilityBadge } from "@/features/catalog/product-card";
import { ask } from "@/features/ui/ask";
import { api, ApiError, type Paginated } from "@/lib/api";
import { cn, money, qs, titleCase } from "@/lib/utils";
import { toast } from "@/stores/ui";

const statusTone = { published: "success", draft: "neutral", blocked: "danger", archived: "muted" } as const;

export default function ProductsAdmin() {
  const [filters, setFilters] = useState({ search: "", category: "", status: "", stock: "", page: 1 });
  const [data, setData] = useState<Paginated<AdminProduct> | null>(null);
  const [cats, setCats] = useState<Cat[]>([]);
  const load = useCallback(() => api<Paginated<AdminProduct>>(`/admin/products/${qs(filters)}`).then(setData).catch(() => undefined), [filters]);
  useEffect(() => { const t = setTimeout(load, 250); return () => clearTimeout(t); }, [load]);
  useEffect(() => { api<Cat[]>("/admin/categories/").then(setCats).catch(() => undefined); }, []);

  async function transition(p: AdminProduct, action: string) {
    let reason = "";
    if (action === "block") {
      const r = await ask({ title: "Bloquear producto", message: `${p.name} dejará de estar disponible en la tienda hasta que lo desbloquees.`, confirmLabel: "Bloquear", danger: true, input: { label: "Motivo del bloqueo (interno)", required: true } });
      if (r === null) return;
      reason = r;
    }
    if (action === "archive" && (await ask({ title: "Archivar producto", message: `¿Archivar ${p.name}? Desaparecerá de la tienda. Podrás restaurarlo como borrador.`, confirmLabel: "Archivar", danger: true })) === null) return;
    try { const r = await api<AdminProduct>(`/admin/products/${p.id}/${action}/`, { method: "POST", body: { reason } }); toast.success(`Producto: ${titleCase(r.status)}.`); load(); }
    catch (e) { toast.error(e instanceof ApiError ? e.message : "No se pudo completar la acción."); }
  }

  return (
    <>
      <PageHeader title="Productos" description="Publica, bloquea, archiva y restaura. Para crear o editar un producto, ve a Inventario." />
      <div className="mb-4 grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
        <Input type="search" aria-label="Buscar" placeholder="Nombre, SKU, marca…" value={filters.search} onChange={(e) => setFilters({ ...filters, search: e.target.value, page: 1 })} />
        <Select aria-label="Categoría" value={filters.category} onChange={(e) => setFilters({ ...filters, category: e.target.value, page: 1 })}><option value="">Todas las categorías</option>{cats.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</Select>
        <Select aria-label="Estado" value={filters.status} onChange={(e) => setFilters({ ...filters, status: e.target.value, page: 1 })}><option value="">Todos los estados</option>{["draft", "published", "blocked", "archived"].map((s) => <option key={s} value={s}>{titleCase(s)}</option>)}</Select>
        <Select aria-label="Existencias" value={filters.stock} onChange={(e) => setFilters({ ...filters, stock: e.target.value, page: 1 })}><option value="">Cualquier existencia</option><option value="available">Disponible</option><option value="low">Quedan pocos</option><option value="out">Agotado</option></Select>
      </div>
      {!data ? <Skeleton className="h-64" /> : !data.results.length ? <EmptyState title="No hay productos" description="Ajusta los filtros o crea un producto en Inventario." /> : (
        <>
          <Table>
            <thead><tr><Th /><Th>Producto</Th><Th>SKU</Th><Th>Categoría</Th><Th className="text-right">Costo</Th><Th className="text-right">Precio</Th><Th className="text-right">Margen</Th><Th className="text-right">Disponible</Th><Th>Estado</Th><Th /></tr></thead>
            <tbody>{data.results.map((p) => {
              const img = p.images.find((i) => i.is_primary) ?? p.images[0];
              return (
                <tr key={p.id} className="hover:bg-champagne/30">
                  <Td>{img ? (
                    // eslint-disable-next-line @next/next/no-img-element
                    <img src={img.url} alt="" className={cn("size-10 min-w-10 rounded object-cover", p.availability === "out_of_stock" && "img-soldout")} />
                  ) : <span className="block size-10 min-w-10 rounded bg-champagne" />}</Td>
                  <Td><p className="font-medium">{p.name}</p><p className="text-xs text-muted">{p.brand}</p></Td>
                  <Td className="font-mono text-xs">{p.sku}</Td><Td>{p.category_name}</Td>
                  <Td className="text-right tabular-nums">{money(p.unit_cost)}</Td><Td className="text-right tabular-nums">{money(p.price)}</Td>
                  <Td className="text-right">{p.margin_percent !== null ? `${p.margin_percent}%` : "—"}</Td>
                  <Td className="text-right"><span className="mr-2 tabular-nums">{p.available}</span><AvailabilityBadge a={p.availability} /></Td>
                  <Td><Badge tone={statusTone[p.status as keyof typeof statusTone] ?? "neutral"}>{titleCase(p.status)}</Badge></Td>
                  <Td className="whitespace-nowrap text-right">
                    {p.status === "draft" && <Button variant="ghost" size="icon" aria-label={`Publicar ${p.name}`} title="Publicar" onClick={() => transition(p, "publish")}><Eye /></Button>}
                    {(p.status === "published" || p.status === "draft") && <Button variant="ghost" size="icon" aria-label={`Bloquear ${p.name}`} title="Bloquear" onClick={() => transition(p, "block")}><Ban /></Button>}
                    {p.status === "blocked" && <Button variant="ghost" size="icon" aria-label={`Desbloquear ${p.name}`} title="Desbloquear" onClick={() => transition(p, "unblock")}><Undo2 /></Button>}
                    {p.status !== "archived" ? <Button variant="ghost" size="icon" aria-label={`Archivar ${p.name}`} title="Archivar" onClick={() => transition(p, "archive")}><Archive /></Button>
                      : <Button variant="ghost" size="icon" aria-label={`Restaurar ${p.name}`} title="Restaurar como borrador" onClick={() => transition(p, "unarchive")}><Undo2 /></Button>}
                  </Td>
                </tr>
              );
            })}</tbody>
          </Table>
          <Pagination page={filters.page} count={data.count} onPage={(page) => setFilters({ ...filters, page })} />
        </>
      )}
    </>
  );
}
