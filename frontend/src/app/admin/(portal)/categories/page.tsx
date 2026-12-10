"use client";
import { Pencil, Plus, Trash2 } from "lucide-react";
import { useCallback, useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Field, Input, Select, Textarea } from "@/components/ui/input";
import { Alert, Badge, EmptyState, PageHeader, Skeleton } from "@/components/ui/misc";
import { Table, Td, Th } from "@/components/ui/table";
import { ask } from "@/features/ui/ask";
import { api, ApiError } from "@/lib/api";
import { toast } from "@/stores/ui";

type Cat = { id: number; name: string; slug: string; description: string; image_url: string | null; is_active: boolean; sort_order: number; product_count: number };

export default function CategoriesPage() {
  const [rows, setRows] = useState<Cat[] | null>(null);
  const [search, setSearch] = useState("");
  const [edit, setEdit] = useState<Partial<Cat> | null>(null);
  const [file, setFile] = useState<File | null>(null);
  const [reassign, setReassign] = useState<{ from: Cat; to: string } | null>(null);
  const load = useCallback(() => api<Cat[]>(`/admin/categories/?search=${encodeURIComponent(search)}`).then(setRows).catch(() => setRows([])), [search]);
  useEffect(() => { const t = setTimeout(load, 250); return () => clearTimeout(t); }, [load]);

  async function save(e: React.FormEvent) {
    e.preventDefault();
    if (!edit) return;
    const fd = new FormData();
    fd.append("name", edit.name ?? ""); fd.append("description", edit.description ?? "");
    fd.append("is_active", String(edit.is_active ?? true)); fd.append("sort_order", String(edit.sort_order ?? 0));
    if (file) fd.append("image", file);
    try {
      await api(edit.id ? `/admin/categories/${edit.id}/` : "/admin/categories/", { method: edit.id ? "PATCH" : "POST", body: fd });
      toast.success("Categoría guardada."); setEdit(null); setFile(null); load();
    } catch (e2) { toast.error(e2 instanceof ApiError ? e2.message : "No se pudo guardar."); }
  }
  async function remove(c: Cat) {
    if ((await ask({ title: "Eliminar categoría", message: `¿Eliminar la categoría “${c.name}”? Esta acción no se puede deshacer.`, confirmLabel: "Eliminar", danger: true })) === null) return;
    try { await api(`/admin/categories/${c.id}/`, { method: "DELETE" }); toast.success("Eliminado."); load(); }
    catch (e) {
      if (e instanceof ApiError && e.status === 409) setReassign({ from: c, to: "" });
      else toast.error(e instanceof ApiError ? e.message : "No se pudo eliminar.");
    }
  }

  return (
    <>
      <PageHeader title="Categorías" description="Organiza el catálogo. Una categoría en uso no se puede eliminar hasta que muevas sus productos."
        actions={<Button onClick={() => { setFile(null); setEdit({ is_active: true, sort_order: 0 }); }}><Plus /> Nueva categoría</Button>} />
      <Input type="search" placeholder="Buscar categorías" aria-label="Buscar categorías" className="mb-4 max-w-sm" value={search} onChange={(e) => setSearch(e.target.value)} />
      {!rows ? <Skeleton className="h-48" /> : !rows.length ? <EmptyState title="No hay categorías" description="Crea la primera categoría para empezar el catálogo." /> : (
        <Table>
          <thead><tr><Th>Nombre</Th><Th>Identificador</Th><Th>Productos</Th><Th>Estado</Th><Th>Orden</Th><Th /></tr></thead>
          <tbody>{rows.map((c) => (
            <tr key={c.id}><Td className="font-medium">{c.name}</Td><Td className="text-muted">{c.slug}</Td><Td>{c.product_count}</Td>
              <Td>{c.is_active ? <Badge tone="success">Activa</Badge> : <Badge tone="muted">Inactiva</Badge>}</Td><Td>{c.sort_order}</Td>
              <Td className="whitespace-nowrap text-right"><Button variant="ghost" size="icon" aria-label={`Editar ${c.name}`} onClick={() => { setFile(null); setEdit(c); }}><Pencil /></Button>
                <Button variant="ghost" size="icon" aria-label={`Eliminar ${c.name}`} onClick={() => remove(c)}><Trash2 /></Button></Td></tr>))}
          </tbody>
        </Table>
      )}
      <Dialog open={!!edit} onOpenChange={(o) => !o && setEdit(null)} title={edit?.id ? "Editar categoría" : "Nueva categoría"}>
        {edit && (
          <form onSubmit={save} className="space-y-4">
            <Field label="Nombre" htmlFor="cn"><Input id="cn" required maxLength={80} value={edit.name ?? ""} onChange={(e) => setEdit({ ...edit, name: e.target.value })} /></Field>
            <Field label="Descripción" htmlFor="cd"><Textarea id="cd" value={edit.description ?? ""} onChange={(e) => setEdit({ ...edit, description: e.target.value })} /></Field>
            <div className="grid grid-cols-2 gap-4">
              <Field label="Estado" htmlFor="cs"><Select id="cs" value={String(edit.is_active ?? true)} onChange={(e) => setEdit({ ...edit, is_active: e.target.value === "true" })}><option value="true">Activa</option><option value="false">Inactiva</option></Select></Field>
              <Field label="Orden de aparición" htmlFor="co"><Input id="co" type="number" min={0} value={edit.sort_order ?? 0} onChange={(e) => setEdit({ ...edit, sort_order: Number(e.target.value) })} /></Field>
            </div>
            <Field label="Imagen (opcional)" htmlFor="ci" hint="JPG, PNG o WEBP"><Input id="ci" type="file" accept="image/jpeg,image/png,image/webp" onChange={(e) => setFile(e.target.files?.[0] ?? null)} /></Field>
            <div className="flex justify-end gap-2"><Button type="button" variant="ghost" onClick={() => setEdit(null)}>Cancelar</Button><Button type="submit">Guardar</Button></div>
          </form>
        )}
      </Dialog>
      <Dialog open={!!reassign} onOpenChange={(o) => !o && setReassign(null)} title="Categoría en uso" description="Mueve sus productos a otra categoría y luego elimínala.">
        {reassign && (
          <div className="space-y-4">
            <Alert tone="warning">“{reassign.from.name}” tiene {reassign.from.product_count} producto(s).</Alert>
            <Field label="Mover productos a" htmlFor="rt"><Select id="rt" value={reassign.to} onChange={(e) => setReassign({ ...reassign, to: e.target.value })}>
              <option value="">Selecciona una categoría…</option>{rows?.filter((c) => c.id !== reassign.from.id).map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</Select></Field>
            <div className="flex justify-end"><Button disabled={!reassign.to} onClick={async () => {
              try { const r = await api<{ moved: number }>(`/admin/categories/${reassign.from.id}/reassign/`, { method: "POST", body: { target_category_id: Number(reassign.to) } }); toast.success(`${r.moved} producto(s) movido(s).`); setReassign(null); load(); }
              catch (e) { toast.error(e instanceof ApiError ? e.message : "No se pudo completar."); }
            }}>Mover productos</Button></div>
          </div>
        )}
      </Dialog>
    </>
  );
}
