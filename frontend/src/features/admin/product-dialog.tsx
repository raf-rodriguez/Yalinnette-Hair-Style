"use client";
import { Eye, ImagePlus, Plus, Star, Trash2 } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Field, Input, Select, Textarea } from "@/components/ui/input";
import { Alert } from "@/components/ui/misc";
import { CategoryDialog } from "@/features/admin/categories";
import { ask } from "@/features/ui/ask";
import { api, ApiError } from "@/lib/api";
import { cn, titleCase } from "@/lib/utils";
import { toast } from "@/stores/ui";
import type { Availability, ProductImage } from "@/types";

export type AdminProduct = {
  id: string; sku: string; barcode: string; name: string; slug: string; brand: string; category_id: number; category_name: string; description: string;
  unit_cost: string; price: string; taxable: boolean; status: string; blocked_reason: string; images: ProductImage[];
  on_hand: number; reserved: number; available: number; min_stock_level: number; availability: Availability; margin_percent: number | null;
};
export type Cat = { id: number; name: string };
type Form = Partial<Omit<AdminProduct, "images">> & { min_stock?: number };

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

/** Create (product = null) or edit a product. Mount it only while open. */
export function ProductDialog({ product, cats, onClose, onChanged, onCategoryCreated }: {
  product: AdminProduct | null; cats: Cat[]; onClose: () => void; onChanged: () => void; onCategoryCreated: () => void;
}) {
  const [current, setCurrent] = useState(product);
  const [form, setForm] = useState<Form>(product ? { ...product, min_stock: product.min_stock_level } : { taxable: true, min_stock: 3, category_id: cats[0]?.id });
  const [errors, setErrors] = useState<Record<string, string[]>>({});
  const [newCategory, setNewCategory] = useState(false);
  const [photos, setPhotos] = useState<{ file: File; url: string }[]>([]);
  const [busy, setBusy] = useState(false);
  const previews = useRef<string[]>([]);
  const [initialQty, setInitialQty] = useState("");
  useEffect(() => () => previews.current.forEach((url) => URL.revokeObjectURL(url)), []);

  function pickPhotos(files: FileList | null) {
    previews.current.forEach((url) => URL.revokeObjectURL(url));
    const picked = Array.from(files ?? []).map((file) => ({ file, url: URL.createObjectURL(file) }));
    previews.current = picked.map((p) => p.url);
    setPhotos(picked);
  }
  /** After creating: record the starting stock, upload the photos, publish. On failure the product is kept and the dialog stays open. */
  async function finishCreation(created: AdminProduct) {
    const quantity = Number(initialQty);
    if (quantity > 0) {
      try {
        await api("/admin/inventory/movements/", { method: "POST", body: { product_id: created.id, type: "purchase_in", quantity, reason: "Cantidad inicial", unit_cost: created.unit_cost } });
        setCurrent((c) => c && { ...c, on_hand: quantity, available: quantity });
      } catch (e) { toast.error(`No se registró la cantidad inicial; usa “Registrar movimiento”. ${e instanceof ApiError ? e.message : ""}`); }
    }
    const fd = new FormData();
    photos.forEach((p) => fd.append("images", p.file));
    try {
      const images = await api<ProductImage[]>(`/admin/products/${created.id}/images/`, { method: "POST", body: fd });
      setCurrent((c) => c && { ...c, images });
      await api(`/admin/products/${created.id}/publish/`, { method: "POST", body: { reason: "" } });
      toast.success("Producto creado y publicado en la tienda.");
      onChanged(); onClose();
    } catch (e) {
      toast.error(`El producto se creó, pero no se publicó. ${e instanceof ApiError ? (e.fields.images?.[0] ?? e.message) : "Revisa la foto e inténtalo de nuevo."}`);
      onChanged();
    }
  }

  async function save(e: React.FormEvent) {
    e.preventDefault();
    setErrors({});
    setBusy(true);
    const body = { sku: form.sku, barcode: form.barcode ?? "", name: form.name, brand: form.brand ?? "", category_id: form.category_id, description: form.description ?? "",
      unit_cost: form.unit_cost, price: form.price, taxable: form.taxable, min_stock: form.min_stock };
    try {
      const saved = await api<AdminProduct>(current ? `/admin/products/${current.id}/` : "/admin/products/", { method: current ? "PATCH" : "POST", body });
      setCurrent(saved); setForm({ ...saved, min_stock: saved.min_stock_level });
      if (!current) await finishCreation(saved);
      else { toast.success("Producto actualizado."); onChanged(); }
    } catch (e2) { if (e2 instanceof ApiError) { setErrors(e2.fields); toast.error(e2.message); } }
    finally { setBusy(false); }
  }
  async function publish() {
    if (!current) return;
    try { const r = await api<AdminProduct>(`/admin/products/${current.id}/publish/`, { method: "POST", body: { reason: "" } }); toast.success(`Producto: ${titleCase(r.status)}.`); setCurrent(r); onChanged(); }
    catch (e) { toast.error(e instanceof ApiError ? e.message : "No se pudo completar la acción."); }
  }
  const set = (k: keyof Form) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) => setForm((f) => ({ ...f, [k]: e.target.value }));
  const margin = form?.price && form?.unit_cost && Number(form.price) > 0 ? ((Number(form.price) - Number(form.unit_cost)) / Number(form.price)) * 100 : null;

  return (
    <Dialog open onOpenChange={(o) => !o && onClose()} title={current ? `Editar ${current.name}` : "Nuevo producto"} wide>
          <div className="space-y-6">
            {current?.status === "blocked" && <Alert tone="danger">Bloqueado: {current.blocked_reason || "sin motivo registrado"}</Alert>}
            <form onSubmit={save} className="grid gap-4 sm:grid-cols-2">
              <Field label="Nombre" htmlFor="pn" error={errors.name?.[0]}><Input id="pn" required maxLength={160} value={form.name ?? ""} onChange={set("name")} /></Field>
              <Field label="Marca" htmlFor="pb" error={errors.brand?.[0]}><Input id="pb" maxLength={80} value={form.brand ?? ""} onChange={set("brand")} /></Field>
              <Field label="SKU" htmlFor="ps" error={errors.sku?.[0]} hint="Único; se guarda en mayúsculas"><Input id="ps" required maxLength={40} value={form.sku ?? ""} onChange={set("sku")} /></Field>
              <Field label="Código de barras (opcional)" htmlFor="pbc" error={errors.barcode?.[0]}><Input id="pbc" maxLength={40} value={form.barcode ?? ""} onChange={set("barcode")} /></Field>
              <Field label="Categoría" htmlFor="pc" error={errors.category_id?.[0]}><Select id="pc" required value={form.category_id ?? ""} onChange={(e) => setForm({ ...form, category_id: Number(e.target.value) })}>
                <option value="" disabled>Selecciona…</option>{cats.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</Select>
                <Button type="button" variant="link" size="sm" className="mt-1" onClick={() => setNewCategory(true)}><Plus /> Nueva categoría</Button></Field>
              {!current && <Field label="Cantidad inicial" htmlFor="pq" hint="Cuántas unidades tienes ahora"><Input id="pq" type="number" required min={0} step={1} value={initialQty} onChange={(e) => setInitialQty(e.target.value)} /></Field>}
              <Field label="Mínimo de existencias" htmlFor="pm" error={errors.min_stock?.[0]}><Input id="pm" type="number" min={0} value={form.min_stock ?? 0} onChange={(e) => setForm({ ...form, min_stock: Number(e.target.value) })} /></Field>
              <Field label="Costo unitario (USD), interno" htmlFor="pco" error={errors.unit_cost?.[0]}><Input id="pco" required inputMode="decimal" value={form.unit_cost ?? ""} onChange={set("unit_cost")} /></Field>
              <Field label="Precio (USD)" htmlFor="ppr" error={errors.price?.[0]} hint={margin !== null ? `Margen ${margin.toFixed(1)}%` : undefined}><Input id="ppr" required inputMode="decimal" value={form.price ?? ""} onChange={set("price")} /></Field>
              <Field label="Descripción" htmlFor="pd" className="sm:col-span-2" error={errors.description?.[0]}><Textarea id="pd" rows={4} value={form.description ?? ""} onChange={set("description")} /></Field>
              {!current && (
                <Field label="Foto del producto" htmlFor="pf" className="sm:col-span-2" hint="JPG, PNG o WEBP. Puedes elegir hasta 10; la primera será la principal.">
                  <Input id="pf" type="file" required multiple accept="image/jpeg,image/png,image/webp" onChange={(e) => pickPhotos(e.target.files)} />
                  {photos.length > 0 && <div className="mt-2 flex flex-wrap gap-2">{photos.map((p) => (
                    // eslint-disable-next-line @next/next/no-img-element
                    <img key={p.url} src={p.url} alt={p.file.name} className="size-20 rounded-lg border border-border object-cover" />
                  ))}</div>}
                </Field>
              )}
              <label className="flex items-center gap-2 text-sm sm:col-span-2"><input type="checkbox" className="size-4 accent-[var(--yb-brown)]" checked={!!form.taxable} onChange={(e) => setForm({ ...form, taxable: e.target.checked })} /> Paga IVU</label>
              <div className="flex justify-end gap-2 sm:col-span-2"><Button type="button" variant="ghost" onClick={() => onClose()}>Cerrar</Button><Button type="submit" loading={busy}>{current ? "Guardar cambios" : "Crear"}</Button></div>
            </form>
            {current && (
              <div className="border-t border-border pt-5">
                <h3 className="mb-3 text-lg text-brown">Fotos</h3>
                <ImageManager product={current} onChange={(images) => { setCurrent({ ...current, images }); onChanged(); }} />
                <div className="mt-4 flex flex-wrap gap-3 text-sm text-muted"><span>En existencia: {current.on_hand}</span><span>Reservado: {current.reserved}</span><span>Disponible: {current.available}</span></div>
                {current.status === "draft" && <Button className="mt-4" onClick={publish} disabled={!current.images.length}><Eye /> Publicar</Button>}
              </div>
            )}
          </div>
      {/* Outside the product <form>, so saving a category does not submit the product. */}
      {newCategory && <CategoryDialog category={{}} onClose={() => setNewCategory(false)} onSaved={(c) => { setForm((f) => ({ ...f, category_id: c.id })); onCategoryCreated(); }} />}
    </Dialog>
  );
}
