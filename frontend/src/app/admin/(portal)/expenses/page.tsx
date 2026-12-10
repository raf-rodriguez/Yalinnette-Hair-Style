"use client";
import { Paperclip, Plus, Undo2 } from "lucide-react";
import { useCallback, useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Field, Input, Select, Textarea } from "@/components/ui/input";
import { Alert, Badge, EmptyState, PageHeader, Skeleton, Stat } from "@/components/ui/misc";
import { Pagination, Table, Td, Th } from "@/components/ui/table";
import { api, ApiError, download, type Paginated } from "@/lib/api";
import { businessToday, cn, dateOnly, money, qs } from "@/lib/utils";
import { toast } from "@/stores/ui";

type Expense = { id: string; concept: string; category: string; category_label: string; amount: string; date: string; reference: string; description: string;
  has_attachment: boolean; created_by: string; created_at: string; voided_at: string | null; void_reason: string; corrects_id: string | null };
type ExpCat = { value: string; label: string; operating: boolean };
const blank = { concept: "", category: "other", amount: "", date: businessToday(), reference: "", description: "" };

export default function ExpensesPage() {
  const [f, setF] = useState({ search: "", category: "", date_from: "", date_to: "", include_voided: "", page: 1 });
  const [data, setData] = useState<(Paginated<Expense> & { total_amount: string }) | null>(null);
  const [cats, setCats] = useState<ExpCat[]>([]);
  const [form, setForm] = useState<typeof blank | null>(null);
  const [file, setFile] = useState<File | null>(null);
  const [correct, setCorrect] = useState<{ e: Expense; reason: string; replace: boolean; data: typeof blank } | null>(null);
  const [errors, setErrors] = useState<Record<string, string[]>>({});
  const load = useCallback(() => api<Paginated<Expense> & { total_amount: string }>(`/admin/expenses/${qs(f)}`).then(setData).catch(() => undefined), [f]);
  useEffect(() => { const t = setTimeout(load, 250); return () => clearTimeout(t); }, [load]);
  useEffect(() => { api<ExpCat[]>("/admin/expenses/categories/").then(setCats).catch(() => undefined); }, []);

  async function create(e: React.FormEvent) {
    e.preventDefault();
    if (!form) return;
    const fd = new FormData();
    Object.entries(form).forEach(([k, v]) => fd.append(k, v));
    if (file) fd.append("attachment", file);
    setErrors({});
    try { await api("/admin/expenses/", { method: "POST", body: fd }); toast.success("Gasto registrado."); setForm(null); setFile(null); load(); }
    catch (e2) { if (e2 instanceof ApiError) { setErrors(e2.fields); toast.error(e2.message); } }
  }
  async function submitCorrection(e: React.FormEvent) {
    e.preventDefault();
    if (!correct) return;
    try {
      await api(`/admin/expenses/${correct.e.id}/correct/`, { method: "POST", body: { reason: correct.reason, replacement: correct.replace ? correct.data : null } });
      toast.success("Gasto anulado" + (correct.replace ? " y reemplazado." : ".")); setCorrect(null); load();
    } catch (e2) { toast.error(e2 instanceof ApiError ? e2.message : "No se pudo completar."); }
  }
  const fields = (v: typeof blank, set: (x: typeof blank) => void, p: string) => (
    <>
      <Field label="Concepto" htmlFor={`${p}c`} error={errors.concept?.[0]}><Input id={`${p}c`} required maxLength={160} value={v.concept} onChange={(e) => set({ ...v, concept: e.target.value })} /></Field>
      <Field label="Categoría" htmlFor={`${p}k`}><Select id={`${p}k`} value={v.category} onChange={(e) => set({ ...v, category: e.target.value })}>{cats.map((c) => <option key={c.value} value={c.value}>{c.label}{!c.operating && " (inventario; no es gasto operacional)"}</option>)}</Select></Field>
      <Field label="Cantidad (USD)" htmlFor={`${p}a`} error={errors.amount?.[0]}><Input id={`${p}a`} required inputMode="decimal" value={v.amount} onChange={(e) => set({ ...v, amount: e.target.value })} /></Field>
      <Field label="Fecha" htmlFor={`${p}d`} error={errors.date?.[0]}><Input id={`${p}d`} type="date" required value={v.date} onChange={(e) => set({ ...v, date: e.target.value })} /></Field>
      <Field label="Referencia / factura" htmlFor={`${p}r`}><Input id={`${p}r`} maxLength={80} value={v.reference} onChange={(e) => set({ ...v, reference: e.target.value })} /></Field>
      <Field label="Descripción" htmlFor={`${p}x`} className="sm:col-span-2"><Textarea id={`${p}x`} value={v.description} onChange={(e) => set({ ...v, description: e.target.value })} /></Field>
    </>
  );

  return (
    <>
      <PageHeader title="Gastos" description="Los gastos operacionales afectan el resultado. Nunca se borran: las correcciones anulan y reemplazan." actions={<Button onClick={() => { setErrors({}); setForm({ ...blank, date: businessToday() }); }}><Plus /> Nuevo gasto</Button>} />
      {data && <div className="mb-4 grid gap-4 sm:grid-cols-3"><Stat label="Total (filtrado, sin anulados)" value={money(data.total_amount)} /></div>}
      <div className="mb-4 grid gap-2 sm:grid-cols-2 lg:grid-cols-5">
        <Input type="search" aria-label="Buscar" placeholder="Concepto o referencia" value={f.search} onChange={(e) => setF({ ...f, search: e.target.value, page: 1 })} />
        <Select aria-label="Categoría" value={f.category} onChange={(e) => setF({ ...f, category: e.target.value, page: 1 })}><option value="">Todas las categorías</option>{cats.map((c) => <option key={c.value} value={c.value}>{c.label}</option>)}</Select>
        <Input type="date" aria-label="Desde" value={f.date_from} onChange={(e) => setF({ ...f, date_from: e.target.value, page: 1 })} />
        <Input type="date" aria-label="Hasta" value={f.date_to} onChange={(e) => setF({ ...f, date_to: e.target.value, page: 1 })} />
        <label className="flex items-center gap-2 text-sm"><input type="checkbox" className="size-4 accent-[var(--yb-brown)]" checked={f.include_voided === "1"} onChange={(e) => setF({ ...f, include_voided: e.target.checked ? "1" : "", page: 1 })} /> Mostrar anulados</label>
      </div>
      {!data ? <Skeleton className="h-64" /> : !data.results.length ? <EmptyState title="No hay gastos" /> : (
        <>
          <Table>
            <thead><tr><Th>Fecha</Th><Th>Concepto</Th><Th>Categoría</Th><Th>Referencia</Th><Th className="text-right">Cantidad</Th><Th>Por</Th><Th /></tr></thead>
            <tbody>{data.results.map((x) => (
              <tr key={x.id} className={cn(x.voided_at && "opacity-60")}>
                <Td>{dateOnly(x.date + "T12:00:00")}</Td><Td><p className={cn(x.voided_at && "line-through")}>{x.concept}</p>{x.voided_at && <p className="text-xs text-danger">Anulado: {x.void_reason}</p>}{x.corrects_id && <Badge tone="gold">Corrección</Badge>}</Td>
                <Td>{x.category_label}</Td><Td className="text-xs">{x.reference}</Td><Td className="text-right tabular-nums">{money(x.amount)}</Td><Td className="text-xs">{x.created_by}</Td>
                <Td className="whitespace-nowrap text-right">
                  {x.has_attachment && <Button variant="ghost" size="icon" aria-label="Descargar adjunto" onClick={() => download(`/admin/expenses/${x.id}/attachment/`, "attachment").catch(() => toast.error("No disponible."))}><Paperclip /></Button>}
                  {!x.voided_at && <Button variant="ghost" size="icon" aria-label={`Corregir ${x.concept}`} onClick={() => setCorrect({ e: x, reason: "", replace: true, data: { concept: x.concept, category: x.category, amount: x.amount, date: x.date, reference: x.reference, description: x.description } })}><Undo2 /></Button>}
                </Td>
              </tr>))}</tbody>
          </Table>
          <Pagination page={f.page} count={data.count} onPage={(page) => setF({ ...f, page })} />
        </>
      )}
      <Dialog open={!!form} onOpenChange={(o) => !o && setForm(null)} title="Nuevo gasto" wide>
        {form && <form onSubmit={create} className="grid gap-4 sm:grid-cols-2">{fields(form, setForm, "n")}
          <Field label="Recibo (PDF o imagen, opcional)" htmlFor="nf" className="sm:col-span-2"><Input id="nf" type="file" accept="application/pdf,image/jpeg,image/png,image/webp" onChange={(e) => setFile(e.target.files?.[0] ?? null)} /></Field>
          <div className="flex justify-end gap-2 sm:col-span-2"><Button type="button" variant="ghost" onClick={() => setForm(null)}>Cancelar</Button><Button type="submit">Guardar gasto</Button></div></form>}
      </Dialog>
      <Dialog open={!!correct} onOpenChange={(o) => !o && setCorrect(null)} title="Corregir gasto" description="El original se anula (se conserva para auditoría) y puedes reemplazarlo." wide>
        {correct && <form onSubmit={submitCorrection} className="grid gap-4 sm:grid-cols-2">
          <Alert tone="warning" className="sm:col-span-2">Anulando: {correct.e.concept} · {money(correct.e.amount)}</Alert>
          <Field label="Motivo" htmlFor="cr" className="sm:col-span-2"><Input id="cr" required value={correct.reason} onChange={(e) => setCorrect({ ...correct, reason: e.target.value })} /></Field>
          <label className="flex items-center gap-2 text-sm sm:col-span-2"><input type="checkbox" className="size-4 accent-[var(--yb-brown)]" checked={correct.replace} onChange={(e) => setCorrect({ ...correct, replace: e.target.checked })} /> Crear un reemplazo corregido</label>
          {correct.replace && fields(correct.data, (d) => setCorrect({ ...correct, data: d }), "c")}
          <div className="flex justify-end sm:col-span-2"><Button type="submit" variant="danger">Anular{correct.replace ? " y reemplazar" : ""}</Button></div></form>}
      </Dialog>
    </>
  );
}
