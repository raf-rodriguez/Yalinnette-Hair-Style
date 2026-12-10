"use client";
import { MapPin, Pencil, Plus, Trash2 } from "lucide-react";
import { useCallback, useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Field, Input, Select } from "@/components/ui/input";
import { Badge, Card, EmptyState, Skeleton } from "@/components/ui/misc";
import { ask } from "@/features/ui/ask";
import { api, ApiError } from "@/lib/api";
import { titleCase } from "@/lib/utils";
import { toast } from "@/stores/ui";
import type { Address } from "@/types";

const blank: Omit<Address, "id"> = { kind: "shipping", label: "", recipient_name: "", line1: "", line2: "", urbanization: "", city: "", state: "PR", postal_code: "", country: "US", phone: "", is_default: false };

export function AddressBook({ defaultKind = "shipping" }: { defaultKind?: Address["kind"] }) {
  const [rows, setRows] = useState<Address[] | null>(null);
  const [edit, setEdit] = useState<(Omit<Address, "id"> & { id?: number }) | null>(null);
  const [errors, setErrors] = useState<Record<string, string[]>>({});
  const load = useCallback(() => api<Address[]>("/account/addresses/").then(setRows).catch(() => setRows([])), []);
  useEffect(() => { load(); }, [load]);

  async function save(e: React.FormEvent) {
    e.preventDefault();
    if (!edit) return;
    setErrors({});
    try {
      await api(edit.id ? `/account/addresses/${edit.id}/` : "/account/addresses/", { method: edit.id ? "PUT" : "POST", body: edit });
      setEdit(null); toast.success("Dirección guardada."); load();
    } catch (e2) { if (e2 instanceof ApiError) { setErrors(e2.fields); toast.error(e2.message); } }
  }
  const f = (k: keyof typeof blank, label: string, props: React.InputHTMLAttributes<HTMLInputElement> = {}) => edit && (
    <Field label={label} htmlFor={`a-${k}`} error={errors[k]?.[0]}><Input id={`a-${k}`} value={String(edit[k] ?? "")} onChange={(e) => setEdit({ ...edit, [k]: e.target.value })} {...props} /></Field>
  );

  return (
    <>
      <div className="mb-4 flex justify-end"><Button onClick={() => { setErrors({}); setEdit({ ...blank, kind: defaultKind }); }}><Plus /> Añadir dirección</Button></div>
      {!rows ? <Skeleton className="h-40" /> : !rows.length ? <EmptyState title="Todavía no hay direcciones" description="Añade tu dirección postal, física o de envío." icon={<MapPin className="size-6" />} /> : (
        <div className="grid gap-4 md:grid-cols-2">{rows.map((a) => (
          <Card key={a.id} className="p-5 text-sm">
            <div className="mb-2 flex items-center gap-2"><Badge>{titleCase(a.kind)}</Badge>{a.is_default && <Badge tone="gold">Predeterminada</Badge>}<span className="font-medium">{a.label}</span></div>
            <p>{a.recipient_name}<br />{a.line1}{a.line2 && `, ${a.line2}`}{a.urbanization && <><br />Urb. {a.urbanization}</>}<br />{a.city}, {a.state} {a.postal_code}<br />{a.phone}</p>
            <div className="mt-3 flex gap-2">
              <Button variant="outline" size="sm" onClick={() => { setErrors({}); setEdit({ ...a }); }}><Pencil /> Editar</Button>
              <Button variant="ghost" size="sm" onClick={async () => { if ((await ask({ title: "Eliminar dirección", message: "¿Eliminar esta dirección?", confirmLabel: "Eliminar", danger: true })) !== null) { await api(`/account/addresses/${a.id}/`, { method: "DELETE" }).catch(() => toast.error("No se pudo eliminar.")); load(); } }}><Trash2 /> Eliminar</Button>
            </div>
          </Card>))}
        </div>
      )}
      <Dialog open={!!edit} onOpenChange={(o) => !o && setEdit(null)} title={edit?.id ? "Editar dirección" : "Nueva dirección"} wide>
        {edit && (
          <form onSubmit={save} className="grid gap-4 sm:grid-cols-2">
            <Field label="Tipo" htmlFor="a-kind"><Select id="a-kind" value={edit.kind} onChange={(e) => setEdit({ ...edit, kind: e.target.value as Address["kind"] })}>
              <option value="shipping">Envío</option><option value="postal">Postal</option><option value="physical">Física</option></Select></Field>
            {f("label", "Etiqueta (ej. Casa)")}
            {f("recipient_name", "Nombre de quien recibe", { autoComplete: "name" })}
            {f("phone", "Teléfono", { type: "tel", autoComplete: "tel" })}
            {f("line1", "Dirección, línea 1", { autoComplete: "address-line1", required: true })}
            {f("line2", "Dirección, línea 2", { autoComplete: "address-line2" })}
            {f("urbanization", "Urbanización")}
            {f("city", "Municipio / Ciudad", { autoComplete: "address-level2", required: true })}
            {f("state", "Estado", { maxLength: 2, autoComplete: "address-level1" })}
            {f("postal_code", "Zip code", { inputMode: "numeric", autoComplete: "postal-code", maxLength: 10, required: true })}
            <label className="flex items-center gap-2 text-sm sm:col-span-2"><input type="checkbox" className="size-4 accent-[var(--yb-brown)]" checked={edit.is_default} onChange={(e) => setEdit({ ...edit, is_default: e.target.checked })} /> Predeterminada para este tipo</label>
            <div className="flex justify-end gap-2 sm:col-span-2"><Button type="button" variant="ghost" onClick={() => setEdit(null)}>Cancelar</Button><Button type="submit">Guardar dirección</Button></div>
          </form>
        )}
      </Dialog>
    </>
  );
}
