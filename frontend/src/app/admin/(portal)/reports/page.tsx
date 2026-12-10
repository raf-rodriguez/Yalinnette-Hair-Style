"use client";
import { Download, FileSpreadsheet } from "lucide-react";
import { useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { Select } from "@/components/ui/input";
import { Card, EmptyState, PageHeader, Skeleton } from "@/components/ui/misc";
import { Table, Td, Th } from "@/components/ui/table";
import { PeriodPicker, type PeriodValue } from "@/features/admin/period";
import { api, ApiError, download } from "@/lib/api";
import { money, qs, titleCase } from "@/lib/utils";
import { toast } from "@/stores/ui";

type Col = { key: string; label: string; type: string };
type Report = { key: string; title: string; period: string; columns: Col[]; rows: Record<string, unknown>[]; totals: Record<string, unknown>; kpis: Record<string, unknown>; row_count: number };
type Meta = { key: string; title: string; filters: string[] };

function fmt(v: unknown, type: string) {
  if (v === null || v === undefined || v === "") return "—";
  if (type === "money") return money(String(v));
  if (type === "percent") return `${v}%`;
  return String(v);
}
const KPI_MONEY = /sales|revenue|refund|cogs|profit|fees|expenses|result|tax|shipping|discount|value|order_value/;

export default function ReportsPage() {
  const [list, setList] = useState<Meta[]>([]);
  const [key, setKey] = useState("sales");
  const [period, setPeriod] = useState<PeriodValue>({ period: "month" });
  const [report, setReport] = useState<Report | null>(null);
  const [cats, setCats] = useState<{ id: number; name: string }[]>([]);
  const [category, setCategory] = useState("");
  useEffect(() => { api<Meta[]>("/admin/reports/").then(setList).catch(() => undefined); api<{ id: number; name: string }[]>("/admin/categories/").then(setCats).catch(() => undefined); }, []);
  const meta = list.find((m) => m.key === key);
  const params = { ...period, category: meta?.filters.includes("category") ? category : undefined };
  useEffect(() => {
    if (period.period === "custom" && (!period.date_from || !period.date_to)) return;
    api<Report>(`/admin/reports/${key}/${qs(params)}`).then(setReport).catch((e) => toast.error(e instanceof ApiError ? e.message : "No se pudo generar el reporte."));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, period, category]);
  async function exp(format: "pdf" | "xlsx") {
    try { await download(`/admin/reports/${key}/export/${qs({ ...params, format })}`, `${key}.${format}`); } catch (e) { toast.error(e instanceof ApiError ? e.message : "No se pudo exportar."); }
  }
  const kpis = Object.entries(report?.kpis ?? {}).filter(([, v]) => typeof v !== "object");
  return (
    <>
      <PageHeader title="Reportes" description="Calculado con datos actuales. Las descargas quedan auditadas." actions={<>
        <Button variant="outline" onClick={() => exp("pdf")} disabled={!report}><Download /> PDF</Button>
        <Button variant="outline" onClick={() => exp("xlsx")} disabled={!report}><FileSpreadsheet /> Excel</Button></>} />
      <div className="mb-6 flex flex-wrap gap-2">
        <label htmlFor="rk" className="sr-only">Reporte</label>
        <Select id="rk" className="w-64" value={key} onChange={(e) => setKey(e.target.value)}>{list.map((m) => <option key={m.key} value={m.key}>{m.title}</option>)}</Select>
        {meta?.filters.includes("period") !== false && <PeriodPicker value={period} onChange={setPeriod} />}
        {meta?.filters.includes("category") && <Select aria-label="Categoría" className="w-48" value={category} onChange={(e) => setCategory(e.target.value)}><option value="">Todas las categorías</option>{cats.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</Select>}
      </div>
      {!report ? <Skeleton className="h-72" /> : (
        <div className="space-y-6">
          {kpis.length > 0 && <Card className="grid gap-x-6 gap-y-3 p-5 sm:grid-cols-3 lg:grid-cols-5">{kpis.map(([k, v]) => (
            <div key={k}><p className="text-xs uppercase tracking-wide text-muted">{titleCase(k)}</p><p className="font-semibold">{v !== null && KPI_MONEY.test(k) && !k.endsWith("_count") && !Number.isNaN(Number(v)) ? money(String(v)) : String(v ?? "—")}</p></div>))}</Card>}
          <p className="text-sm text-muted">{report.title} · {report.period} · {report.row_count} filas</p>
          {!report.rows.length ? <EmptyState title="No hay datos en este período" /> : (
            <Table>
              <thead><tr>{report.columns.map((c) => <Th key={c.key} className={c.type !== "text" ? "text-right" : undefined}>{c.label}</Th>)}</tr></thead>
              <tbody>{report.rows.slice(0, 500).map((r, i) => <tr key={i}>{report.columns.map((c) => <Td key={c.key} className={c.type !== "text" ? "text-right tabular-nums" : undefined}>{fmt(r[c.key], c.type)}</Td>)}</tr>)}</tbody>
              {Object.keys(report.totals).length > 0 && <tfoot><tr className="bg-champagne/50 font-semibold">{report.columns.map((c, i) => <Td key={c.key} className={c.type !== "text" ? "text-right" : undefined}>{i === 0 ? "Total" : fmt(report.totals[c.key], c.type)}</Td>)}</tr></tfoot>}
            </Table>
          )}
          {report.rows.length > 500 && <p className="text-xs text-muted">Se muestran las primeras 500 filas. Descarga el reporte para verlo completo.</p>}
        </div>
      )}
    </>
  );
}
