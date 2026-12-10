"use client";
import { Archive, Ban, Eye, ImagePlus, Pencil, Plus, Star, Trash2, Undo2 } from "lucide-react";
import { useCallback, useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Field, Input, Select, Textarea } from "@/components/ui/input";
import { Alert, Badge, EmptyState, PageHeader, Skeleton } from "@/components/ui/misc";
import { Pagination, Table, Td, Th } from "@/components/ui/table";
import { AvailabilityBadge } from "@/features/catalog/product-card";
import { ask } from "@/features/ui/ask";
import { api, ApiError, type Paginated } from "@/lib/api";
import { cn, money, qs, titleCase } from "@/lib/utils";
import { toast } from "@/stores/ui";
import type { Availability, ProductImage } from "@/types";

type AdminProduct = {
  id: string; sku: string; barcode: string; name: string; slug: string; brand: string; category_id: number; category_name: string; description: string;
  unit_cost: string; price: string; taxable: boolean; status: string; blocked_reason: string; images: ProductImage[];
  on_hand: number; reserved: number; available: number; min_stock_level: number; availability: Availability; margin_percent: number | null;
};
type Cat = { id: number; name: string };
type Form = Partial<Omit<AdminProduct, "images">> & { min_stock?: number };

const statusTone = { published: "success", draft: "neutral", blocked: "danger", archived: "muted" } as const;

function ImageManager({ product, onChange }: { product: AdminProduct; onChange: (imgs: ProductImage[]) => void }) {
  const [busy, setBusy] = useState(false);
  async function upload(files: FileList) {
    const fd = new FormData();
    Array.from(files).forEach((f) => fd.append("images", f));
    setBusy(true);
    try { onChange(await api<ProductImage[]>(`/admin/products/${product.id}/images/`, { method: "POST", body: fd })); toast.success("Fotos subidas."); }
    catch (e) { toast.error(e instanceof ApiError ? e.message : "No se pudo subir."); } finally { setBusy(false); }
  }
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap gap-3">
        {product.images.map((im) => (
          <div key={im.id} className={cn("relative size-24 overflow-hidden rounded-lg border-2", im.is_primary ? "border-gold" : "border-border")}>
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={im.url} alt={im.alt_text || product.name} className="size-full object-cover" />
            <div className="absolute inset-x-0 bottom-0 flex justify-between bg-dark/60 p-0.5">
              <button type="button" className="p-1 text-white" aria-label="Usar como foto principal" aria-pressed={im.is_primary}
                onClick={async () => onChange(await api<ProductImage[]>(`/admin/products/${product.id}/images/`, { method: "PATCH", body: { primary: im.id } }))}><Star className={cn("size-3.5", im.is_primary && "fill-current")} /></button>
              <button type="button" className="p-1 text-white" aria-label="Eliminar foto"
                onClick={async () => { if ((await ask({ title: "Eliminar fotografía", message: "¿Eliminar esta fotografía del producto? Esta acción no se puede deshacer.", confirmLabel: "Eliminar", danger: true })) === null) return; try { await api(`/admin/products/${product.id}/images/${im.id}/`, { method: "DELETE" }); onChange(product.images.filter((x) => x.id !== im.id)); } catch (e) { toast.error(e instanceof ApiError ? e.message : "No se pudo completar."); } }}><Trash2 className="size-3.5" /></button>
            </div>
          </div>
        ))}
        <label className="flex size-24 cursor-pointer flex-col items-center justify-center gap-1 rounded-lg border-2 border-dashed border-border text-xs text-muted hover:border-gold">
          <ImagePlus className="size-5" aria-hidden />{busy ? "Subiendo…" : "Añadir fotos"}
          <input type="file" multiple accept="image/jpeg,image/png,image/webp" className="sr-only" onChange={(e) => e.target.files && upload(e.target.files)} />
        </label>
      </div>
      <p className="text-xs text-muted">Hasta 10 fotos · JPG/PNG/WEBP · al subirlas se procesan y se les quitan los metadatos. La foto con estrella es la principal.</p>
    </div>
  );
}

export default function ProductsAdmin() {
  const [filters, setFilters] = useState({ search: "", category: "", status: "", stock: "", page: 1 });
  const [data, setData] = useState<Paginated<AdminProduct> | null>(null);
  const [cats, setCats] = useState<Cat[]>([]);
  const [form, setForm] = useState<Form | null>(null);
  const [current, setCurrent] = useState<AdminProduct | null>(null);
  const [errors, setErrors] = useState<Record<string, string[]>>({});
  const load = useCallback(() => api<Paginated<AdminProduct>>(`/admin/products/${qs(filters)}`).then(setData).catch(() => undefined), [filters]);
  useEffect(() => { const t = setTimeout(load, 250); return () => clearTimeout(t); }, [load]);
  useEffect(() => { api<Cat[]>("/admin/categories/").then(setCats).catch(() => undefined); }, []);

  function open(p?: AdminProduct) {
    setErrors({});
    setCurrent(p ?? null);
    setForm(p ? { ...p, min_stock: p.min_stock_level } : { taxable: true, min_stock: 3, category_id: cats[0]?.id });
  }
  async function save(e: React.FormEvent) {
    e.preventDefault();
    if (!form) return;
    setErrors({});
    const body = { sku: form.sku, barcode: form.barcode ?? "", name: form.name, brand: form.brand ?? "", category_id: form.category_id, description: form.description ?? "",
      unit_cost: form.unit_cost, price: form.price, taxable: form.taxable, min_stock: form.min_stock };
    try {
      const saved = await api<AdminProduct>(current ? `/admin/products/${current.id}/` : "/admin/products/", { method: current ? "PATCH" : "POST", body });
      toast.success(current ? "Producto actualizado." : "Producto creado como borrador. Añade fotos y publícalo.");
      setCurrent(saved); setForm({ ...saved, min_stock: saved.min_stock_level }); load();
    } catch (e2) { if (e2 instanceof ApiError) { setErrors(e2.fields); toast.error(e2.message); } }
  }
  async function transition(p: AdminProduct, action: string) {
    let reason = "";
    if (action === "block") {
      const r = await ask({ title: "Bloquear producto", message: `${p.name} dejará de estar disponible en la tienda hasta que lo desbloquees.`, confirmLabel: "Bloquear", danger: true, input: { label: "Motivo del bloqueo (interno)", required: true } });
      if (r === null) return;
      reason = r;
    }
    if (action === "archive" && (await ask({ title: "Archivar producto", message: `¿Archivar ${p.name}? Desaparecerá de la tienda. Podrás restaurarlo como borrador.`, confirmLabel: "Archivar", danger: true })) === null) return;
    try { const r = await api<AdminProduct>(`/admin/products/${p.id}/${action}/`, { method: "POST", body: { reason } }); toast.success(`Producto: ${titleCase(r.status)}.`); if (current?.id === p.id) setCurrent(r); load(); }
    catch (e) { toast.error(e instanceof ApiError ? e.message : "No se pudo completar la acción."); }
  }
  const set = (k: keyof Form) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) => setForm((f) => ({ ...f, [k]: e.target.value }));
  const margin = form?.price && form?.unit_cost && Number(form.price) > 0 ? ((Number(form.price) - Number(form.unit_cost)) / Number(form.price)) * 100 : null;

  return (
    <>
      <PageHeader title="Productos" description="Crea, edita, publica, bloquea y archiva productos. Los cambios de existencias se registran en Inventario." actions={<Button onClick={() => open()}><Plus /> Nuevo producto</Button>} />
      <div className="mb-4 grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
        <Input type="search" aria-label="Buscar" placeholder="Nombre, SKU, marca…" value={filters.search} onChange={(e) => setFilters({ ...filters, search: e.target.value, page: 1 })} />
        <Select aria-label="Categoría" value={filters.category} onChange={(e) => setFilters({ ...filters, category: e.target.value, page: 1 })}><option value="">Todas las categorías</option>{cats.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</Select>
        <Select aria-label="Estado" value={filters.status} onChange={(e) => setFilters({ ...filters, status: e.target.value, page: 1 })}><option value="">Todos los estados</option>{["draft", "published", "blocked", "archived"].map((s) => <option key={s} value={s}>{titleCase(s)}</option>)}</Select>
        <Select aria-label="Existencias" value={filters.stock} onChange={(e) => setFilters({ ...filters, stock: e.target.value, page: 1 })}><option value="">Cualquier existencia</option><option value="available">Disponible</option><option value="low">Quedan pocos</option><option value="out">Agotado</option></Select>
      </div>
      {!data ? <Skeleton className="h-64" /> : !data.results.length ? <EmptyState title="No hay productos" description="Ajusta los filtros o crea un producto." /> : (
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
                    <Button variant="ghost" size="icon" aria-label={`Editar ${p.name}`} onClick={() => open(p)}><Pencil /></Button>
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
      <Dialog open={!!form} onOpenChange={(o) => !o && setForm(null)} title={current ? `Editar ${current.name}` : "Nuevo producto"} wide>
        {form && (
          <div className="space-y-6">
            {current?.status === "blocked" && <Alert tone="danger">Bloqueado: {current.blocked_reason || "sin motivo registrado"}</Alert>}
            <form onSubmit={save} className="grid gap-4 sm:grid-cols-2">
              <Field label="Nombre" htmlFor="pn" error={errors.name?.[0]}><Input id="pn" required maxLength={160} value={form.name ?? ""} onChange={set("name")} /></Field>
              <Field label="Marca" htmlFor="pb" error={errors.brand?.[0]}><Input id="pb" maxLength={80} value={form.brand ?? ""} onChange={set("brand")} /></Field>
              <Field label="SKU" htmlFor="ps" error={errors.sku?.[0]} hint="Único; se guarda en mayúsculas"><Input id="ps" required maxLength={40} value={form.sku ?? ""} onChange={set("sku")} /></Field>
              <Field label="Código de barras (opcional)" htmlFor="pbc" error={errors.barcode?.[0]}><Input id="pbc" maxLength={40} value={form.barcode ?? ""} onChange={set("barcode")} /></Field>
              <Field label="Categoría" htmlFor="pc" error={errors.category_id?.[0]}><Select id="pc" required value={form.category_id ?? ""} onChange={(e) => setForm({ ...form, category_id: Number(e.target.value) })}>
                <option value="" disabled>Selecciona…</option>{cats.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</Select></Field>
              <Field label="Mínimo de existencias" htmlFor="pm" error={errors.min_stock?.[0]}><Input id="pm" type="number" min={0} value={form.min_stock ?? 0} onChange={(e) => setForm({ ...form, min_stock: Number(e.target.value) })} /></Field>
              <Field label="Costo unitario (USD), interno" htmlFor="pco" error={errors.unit_cost?.[0]}><Input id="pco" required inputMode="decimal" value={form.unit_cost ?? ""} onChange={set("unit_cost")} /></Field>
              <Field label="Precio (USD)" htmlFor="ppr" error={errors.price?.[0]} hint={margin !== null ? `Margen ${margin.toFixed(1)}%` : undefined}><Input id="ppr" required inputMode="decimal" value={form.price ?? ""} onChange={set("price")} /></Field>
              <Field label="Descripción" htmlFor="pd" className="sm:col-span-2" error={errors.description?.[0]}><Textarea id="pd" rows={4} value={form.description ?? ""} onChange={set("description")} /></Field>
              <label className="flex items-center gap-2 text-sm sm:col-span-2"><input type="checkbox" className="size-4 accent-[var(--yb-brown)]" checked={!!form.taxable} onChange={(e) => setForm({ ...form, taxable: e.target.checked })} /> Paga IVU</label>
              <div className="flex justify-end gap-2 sm:col-span-2"><Button type="button" variant="ghost" onClick={() => setForm(null)}>Cerrar</Button><Button type="submit">{current ? "Guardar cambios" : "Crear borrador"}</Button></div>
            </form>
            {current && (
              <div className="border-t border-border pt-5">
                <h3 className="mb-3 text-lg text-brown">Fotos</h3>
                <ImageManager product={current} onChange={(images) => { setCurrent({ ...current, images }); load(); }} />
                <div className="mt-4 flex flex-wrap gap-3 text-sm text-muted"><span>En existencia: {current.on_hand}</span><span>Reservado: {current.reserved}</span><span>Disponible: {current.available}</span></div>
                {current.status === "draft" && <Button className="mt-4" onClick={() => transition(current, "publish")} disabled={!current.images.length}><Eye /> Publicar</Button>}
              </div>
            )}
          </div>
        )}
      </Dialog>
    </>
  );
}
