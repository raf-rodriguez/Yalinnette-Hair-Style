"use client";
import { Download, PackagePlus, Pencil, Plus, Trash2 } from "lucide-react";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useCallback, useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { Input, Select } from "@/components/ui/input";
import { Badge, EmptyState, PageHeader, Skeleton, Stat } from "@/components/ui/misc";
import { Pagination, Table, Td, Th } from "@/components/ui/table";
import { CategoriesManager } from "@/features/admin/categories";
import { MovementDialog } from "@/features/admin/movement-dialog";
import { type AdminProduct, ProductDialog } from "@/features/admin/product-dialog";
import { ask } from "@/features/ui/ask";
import { api, ApiError, download, type Paginated } from "@/lib/api";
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
  const [editing, setEditing] = useState<{ product: AdminProduct | null } | null>(null);
  const router = useRouter();
  const tab = params.get("tab") === "categories" ? "categories" : "products";
  const load = useCallback(() => api<Paginated<InvRow> & { total_inventory_value: string }>(`/admin/inventory/${qs(f)}`).then(setData).catch(() => undefined), [f]);
  useEffect(() => { const t = setTimeout(load, 250); return () => clearTimeout(t); }, [load]);
  const loadCats = useCallback(() => api<{ id: number; name: string }[]>("/admin/categories/").then(setCats).catch(() => undefined), []);
  useEffect(() => { loadCats(); }, [loadCats]);

  async function edit(r: InvRow) {
    try { setEditing({ product: await api<AdminProduct>(`/admin/products/${r.id}/`) }); }
    catch (e) { toast.error(e instanceof ApiError ? e.message : "No se pudo abrir el producto."); }
  }
  async function remove(r: InvRow) {
    if ((await ask({ title: "Eliminar producto", message: `¿Eliminar “${r.name}”? Esta acción no se puede deshacer.`, confirmLabel: "Eliminar", danger: true })) === null) return;
    try { await api(`/admin/products/${r.id}/`, { method: "DELETE" }); toast.success("Producto eliminado."); load(); }
    catch (e) {
      if (!(e instanceof ApiError && e.code === "product_has_history")) { toast.error(e instanceof ApiError ? e.message : "No se pudo eliminar."); return; }
      // Products with sales, stock movements or requests are kept for the records.
      if ((await ask({ title: "No se puede eliminar", message: `“${r.name}” ya tiene historial (ventas, existencias o solicitudes) y debe conservarse. ¿Archivarlo? Desaparecerá de la tienda y de este inventario.`, confirmLabel: "Archivar", danger: true })) === null) return;
      try { await api(`/admin/products/${r.id}/archive/`, { method: "POST", body: { reason: "" } }); toast.success("Producto archivado."); load(); }
      catch (e2) { toast.error(e2 instanceof ApiError ? e2.message : "No se pudo archivar."); }
    }
  }
  return (
    <>
      <PageHeader title="Inventario" description="Crea, edita y elimina productos y categorías. Las existencias solo cambian registrando un movimiento."
        actions={<>
          <Button variant="outline" onClick={() => download(`/admin/inventory/export/${qs({ ...f, page: undefined, format: "xlsx" })}`, "inventory.xlsx").catch(() => toast.error("No se pudo exportar."))}><Download /> Excel</Button>
          <Button variant="outline" onClick={() => download(`/admin/inventory/export/${qs({ ...f, page: undefined, format: "pdf" })}`, "inventory.pdf").catch(() => toast.error("No se pudo exportar."))}><Download /> PDF</Button>
          <Button onClick={() => setEditing({ product: null })}><Plus /> Crear producto</Button>
        </>} />
      <nav className="mb-4 flex gap-1 border-b border-border" aria-label="Secciones de inventario">
        {([["products", "Productos"], ["categories", "Categorías"]] as const).map(([key, label]) => (
          <button key={key} type="button" aria-current={tab === key ? "page" : undefined} onClick={() => router.replace(key === "products" ? "/admin/inventory" : "/admin/inventory?tab=categories")}
            className={cn("-mb-px border-b-2 px-4 py-2 text-sm font-medium", tab === key ? "border-brown text-brown" : "border-transparent text-muted hover:text-brown")}>{label}</button>
        ))}
      </nav>
      {tab === "categories" ? <CategoriesManager onChanged={() => { loadCats(); load(); }} /> : (
        <>
      {data && <div className="mb-4 grid gap-4 sm:grid-cols-3"><Stat label="Valor del inventario (al costo)" value={money(data.total_inventory_value)} /><Stat label="Productos en la lista" value={data.count} /></div>}
      <div className="mb-4 grid gap-2 sm:grid-cols-3">
        <Input type="search" aria-label="Buscar" placeholder="Nombre, SKU o marca" value={f.search} onChange={(e) => setF({ ...f, search: e.target.value, page: 1 })} />
        <Select aria-label="Categoría" value={f.category} onChange={(e) => setF({ ...f, category: e.target.value, page: 1 })}><option value="">Todas las categorías</option>{cats.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</Select>
        <Select aria-label="Estado de existencias" value={f.state} onChange={(e) => setF({ ...f, state: e.target.value, page: 1 })}><option value="">Cualquier estado</option><option value="available">Disponible</option><option value="low_stock">Quedan pocos</option><option value="out_of_stock">Agotado</option><option value="blocked">Bloqueada</option></Select>
      </div>
      {!data ? <Skeleton className="h-64" /> : !data.results.length ? <EmptyState title="No hay productos" /> : (
        <>
          <Table>
            <thead><tr><Th /><Th>Producto</Th><Th>SKU</Th><Th>Categoría</Th><Th className="text-right">En existencia</Th><Th className="text-right">Reservado</Th><Th className="text-right">Disponible</Th><Th className="text-right">Mín.</Th><Th className="text-right">Valor</Th><Th>Estado</Th><Th>Último movimiento</Th><Th className="sticky right-0 bg-cream" /></tr></thead>
            <tbody>{data.results.map((r) => (
              <tr key={r.id}>
                <Td>{r.image_url ? (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img src={r.image_url} alt="" className={cn("size-9 min-w-9 rounded object-cover", r.state === "out_of_stock" && "img-soldout")} />
                ) : <span className="block size-9 min-w-9 rounded bg-champagne" />}</Td>
                <Td className="min-w-48"><p className="font-medium">{r.name}</p><p className="text-xs text-muted">{r.brand}</p></Td><Td className="font-mono text-xs">{r.sku}</Td><Td>{r.category}</Td>
                <Td className="text-right">{r.on_hand}</Td><Td className="text-right">{r.reserved}</Td><Td className="text-right font-semibold">{r.available}</Td><Td className="text-right">{r.min_stock}</Td>
                <Td className="text-right">{money(r.inventory_value)}</Td><Td><Badge tone={stateTone[r.state as keyof typeof stateTone] ?? "neutral"}>{titleCase(r.state)}</Badge></Td>
                <Td className="text-xs">{dateTime(r.last_movement_at)}</Td>
                <Td className="sticky right-0 whitespace-nowrap bg-surface text-right">
                  <Button variant="ghost" size="icon" aria-label={`Registrar movimiento de ${r.name}`} title="Registrar movimiento" onClick={() => setMove(r)}><PackagePlus /></Button>
                  <Button variant="ghost" size="icon" aria-label={`Editar ${r.name}`} title="Editar" onClick={() => edit(r)}><Pencil /></Button>
                  <Button variant="ghost" size="icon" aria-label={`Eliminar ${r.name}`} title="Eliminar" onClick={() => remove(r)}><Trash2 /></Button>
                </Td>
              </tr>))}</tbody>
          </Table>
          <Pagination page={f.page} count={data.count} onPage={(page) => setF({ ...f, page })} />
        </>
      )}
        </>
      )}
      <MovementDialog key={move?.id ?? "none"} product={move} onClose={() => setMove(null)} onSaved={load} />
      {editing && <ProductDialog product={editing.product} cats={cats} onClose={() => setEditing(null)} onChanged={load} onCategoryCreated={loadCats} />}
    </>
  );
}
export default function Page() { return <Suspense><Inventory /></Suspense>; }
