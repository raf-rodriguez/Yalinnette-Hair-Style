"use client";
import { useEffect, useState } from "react";

// Parents remount this dialog with a `key` to reset its state for a new product.

import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Field, Input, Select } from "@/components/ui/input";
import { Alert } from "@/components/ui/misc";
import { api, ApiError, type Paginated } from "@/lib/api";
import { toast } from "@/stores/ui";

export const MOVEMENT_TYPES = [
  { value: "purchase_in", label: "Compra (entrada)" }, { value: "sale_in_person", label: "Venta en persona (salida)" },
  { value: "return_in", label: "Devolución de clienta (entrada)" },
  { value: "damage_out", label: "Daño (salida)" }, { value: "loss_out", label: "Pérdida (salida)" }, { value: "adjustment", label: "Ajuste autorizado (±)" },
];
type Prod = { id: string; name: string; sku: string; on_hand: number; available: number };

export function MovementDialog({ product, open, onClose, onSaved }: { product: Prod | null; open?: boolean; onClose: () => void; onSaved: () => void }) {
  const [p, setP] = useState<Prod | null>(product);
  const [search, setSearch] = useState("");
  const [options, setOptions] = useState<Prod[]>([]);
  const [f, setF] = useState({ type: "purchase_in", quantity: "", reason: "", reference: "", unit_cost: "" });
  const [busy, setBusy] = useState(false);
  const isOpen = !!product || !!open;
  useEffect(() => {
    if (!isOpen || product || search.length < 2) return;
    const t = setTimeout(() => api<Paginated<Prod>>(`/admin/inventory/?search=${encodeURIComponent(search)}`).then((r) => setOptions(r.results)).catch(() => undefined), 250);
    return () => clearTimeout(t);
  }, [search, isOpen, product]);
  const qty = Number(f.quantity);
  const delta = f.type === "adjustment" ? qty : ["purchase_in", "return_in"].includes(f.type) ? qty : -qty;
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!p) return;
    setBusy(true);
    try {
      await api("/admin/inventory/movements/", { method: "POST", body: { product_id: p.id, type: f.type, quantity: qty, reason: f.reason, reference: f.reference, unit_cost: f.type === "purchase_in" && f.unit_cost ? f.unit_cost : null } });
      toast.success("Movimiento registrado."); onSaved(); onClose();
    } catch (e2) { toast.error(e2 instanceof ApiError ? e2.message : "No se pudo registrar el movimiento."); } finally { setBusy(false); }
  }
  return (
    <Dialog open={isOpen} onOpenChange={(o) => !o && onClose()} title="Registrar movimiento de inventario" description="Los movimientos son permanentes; un error se corrige con otro movimiento.">
      <form onSubmit={submit} className="space-y-4">
        {!product && (
          <Field label="Producto" htmlFor="mp">
            {p ? <div className="flex items-center justify-between rounded-lg border border-border px-3 py-2 text-sm"><span>{p.name} · {p.sku}</span><button type="button" className="text-goldink" onClick={() => setP(null)}>Cambiar</button></div> : (
              <><Input id="mp" placeholder="Busca por nombre o SKU" value={search} onChange={(e) => setSearch(e.target.value)} />
                {options.length > 0 && <ul className="mt-1 max-h-40 overflow-y-auto rounded-lg border border-border">{options.map((o) => <li key={o.id}><button type="button" className="w-full px-3 py-2 text-left text-sm hover:bg-champagne" onClick={() => setP(o)}>{o.name} · {o.sku} ({o.on_hand} en existencia)</button></li>)}</ul>}</>
            )}
          </Field>
        )}
        {p && <Alert>{p.name}: {p.on_hand} en existencia · {p.available} disponibles</Alert>}
        <div className="grid grid-cols-2 gap-4">
          <Field label="Tipo" htmlFor="mt"><Select id="mt" value={f.type} onChange={(e) => setF({ ...f, type: e.target.value,
            reason: e.target.value === "sale_in_person" ? f.reason || "Venta en persona" : f.reason === "Venta en persona" ? "" : f.reason })}>{MOVEMENT_TYPES.map((t) => <option key={t.value} value={t.value}>{t.label}</option>)}</Select></Field>
          <Field label={f.type === "adjustment" ? "Cambio (+/−)" : "Cantidad"} htmlFor="mq"><Input id="mq" type="number" required min={f.type === "adjustment" ? undefined : 1} value={f.quantity} onChange={(e) => setF({ ...f, quantity: e.target.value })} /></Field>
        </div>
        {f.type === "purchase_in" && <Field label="Costo unitario (actualiza el costo del producto)" htmlFor="mc"><Input id="mc" inputMode="decimal" value={f.unit_cost} onChange={(e) => setF({ ...f, unit_cost: e.target.value })} /></Field>}
        {f.type === "sale_in_person" && <p className="text-sm text-muted">Descuenta las unidades. El dinero de esta venta no se suma a los reportes de ventas.</p>}
        <Field label="Motivo" htmlFor="mr"><Input id="mr" required maxLength={255} value={f.reason} onChange={(e) => setF({ ...f, reason: e.target.value })} /></Field>
        <Field label="Referencia (factura, orden de compra…)" htmlFor="mref"><Input id="mref" maxLength={80} value={f.reference} onChange={(e) => setF({ ...f, reference: e.target.value })} /></Field>
        {p && qty !== 0 && !Number.isNaN(qty) && <p className="text-sm text-muted">Resultado: {p.on_hand} → <strong>{p.on_hand + delta}</strong> en existencia</p>}
        <div className="flex justify-end gap-2"><Button type="button" variant="ghost" onClick={onClose}>Cancelar</Button><Button type="submit" loading={busy} disabled={!p}>Registrar movimiento</Button></div>
      </form>
    </Dialog>
  );
}
