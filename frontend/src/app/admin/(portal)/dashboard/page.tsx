"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { Area, AreaChart, Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { Alert, Card, CardHeader, PageHeader, Skeleton, Stat } from "@/components/ui/misc";
import { Table, Td, Th } from "@/components/ui/table";
import { PeriodPicker, type PeriodValue } from "@/features/admin/period";
import { api } from "@/lib/api";
import { money, qs, titleCase } from "@/lib/utils";

type Kpis = Record<string, string | number | null>;
type Dash = {
  period: { label: string };
  kpis: Kpis;
  series: { bucket: string; sales: string; orders: number; gross_profit: string; expenses: string }[];
  sales_by_category: { category: string; units: number; sales: string }[];
  top_products: { name: string; sku: string; units: number; sales: string }[];
  bottom_products: { name: string; sku: string; units: number }[];
  popular_products: { name: string; sku: string; score: number; views: number; requests: number; units: number }[];
  orders_by_status: { status: string; count: number }[];
  inventory_evolution: { bucket: string; units_on_hand: number }[];
};

// Single-series charts: one brand hue, no legend (the card title names the series).
const MARK = "#65483E";
const GRID = "#EAD9D1";
const AXIS = { fontSize: 11, fill: "#7A6158" };

function ChartCard({ title, description, children }: { title: string; description?: string; children: React.ReactNode }) {
  return <Card><CardHeader title={title} description={description} /><div className="h-64 p-4">{children}</div></Card>;
}

export default function AdminDashboard() {
  const [period, setPeriod] = useState<PeriodValue>({ period: "month" });
  const [d, setD] = useState<Dash | null>(null);
  useEffect(() => {
    if (period.period === "custom" && (!period.date_from || !period.date_to)) return;
    api<Dash>(`/admin/dashboard/${qs(period)}`).then(setD).catch(() => undefined);
  }, [period]);
  const k = d?.kpis ?? {};
  const series = (d?.series ?? []).map((s) => ({ ...s, sales: Number(s.sales) }));

  return (
    <>
      <PageHeader title="Panel principal" description={d ? `Período: ${d.period.label} · hora de Puerto Rico` : "Cargando…"} actions={<PeriodPicker value={period} onChange={setPeriod} />} />
      {!d ? <div className="grid gap-4 md:grid-cols-4">{Array.from({ length: 8 }).map((_, i) => <Skeleton key={i} className="h-24" />)}</div> : (
        <div className="space-y-6">
          {(Number(k.orders_needing_attention) > 0 || Number(k.products_out_of_stock) > 0) && (
            <Alert tone="warning">
              {Number(k.orders_needing_attention) > 0 && <><Link href="/admin/orders?attention=1" className="underline">{k.orders_needing_attention} orden(es) requieren atención</Link>. </>}
              {Number(k.products_out_of_stock) > 0 && <><Link href="/admin/inventory?state=out_of_stock" className="underline">{k.products_out_of_stock} producto(s) agotado(s)</Link>.</>}
            </Alert>
          )}
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Stat label="Ventas netas" value={money(k.net_sales as string)} hint={`Brutas ${money(k.gross_sales as string)} · reembolsos ${money(k.refunds_total as string)}`} />
            <Stat label="Ganancia bruta" value={money(k.gross_profit as string)} hint={k.gross_margin_percent !== null ? `Margen ${k.gross_margin_percent}%` : "Margen —"} />
            <Stat label="Resultado operacional" value={money(k.operating_result as string)} tone={Number(k.operating_result) < 0 ? "danger" : undefined} hint={`Gastos ${money(k.operating_expenses as string)} · comisiones ${money(k.processing_fees as string)}`} />
            <Stat label="IVU cobrado" value={money(k.tax_collected as string)} hint="Se le debe a Hacienda; no es ingreso" />
            <Stat label="Órdenes" value={k.orders} hint={`Promedio ${money(k.average_order_value as string)} · ${k.units_sold} unidades`} />
            <Stat label="Clientas" value={k.customers_total} hint={`${k.customers_new} nuevas en el período`} />
            <Stat label="Productos activos" value={k.products_active} hint={`${k.products_low_stock} con pocos · ${k.products_out_of_stock} agotados`} />
            <Stat label="Solicitudes pendientes" value={k.requests_pending} hint="Solicitudes de productos agotados" />
          </div>
          <div className="grid gap-6 lg:grid-cols-2">
            <ChartCard title="Ventas netas" description="Por período, USD">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={series} margin={{ left: 0, right: 8, top: 8 }}>
                  <CartesianGrid stroke={GRID} vertical={false} />
                  <XAxis dataKey="bucket" tick={AXIS} tickLine={false} axisLine={{ stroke: GRID }} minTickGap={24} />
                  <YAxis tick={AXIS} tickLine={false} axisLine={false} width={56} tickFormatter={(v) => `$${v}`} />
                  <Tooltip formatter={(v) => [money(Number(v)), "Ventas"]} cursor={{ stroke: MARK, strokeDasharray: "3 3" }} />
                  <Area type="monotone" dataKey="sales" stroke={MARK} strokeWidth={2} fill={MARK} fillOpacity={0.12} activeDot={{ r: 4 }} />
                </AreaChart>
              </ResponsiveContainer>
            </ChartCard>
            <ChartCard title="Órdenes" description="Órdenes pagadas por período">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={series} margin={{ left: 0, right: 8, top: 8 }}>
                  <CartesianGrid stroke={GRID} vertical={false} />
                  <XAxis dataKey="bucket" tick={AXIS} tickLine={false} axisLine={{ stroke: GRID }} minTickGap={24} />
                  <YAxis tick={AXIS} tickLine={false} axisLine={false} width={40} allowDecimals={false} />
                  <Tooltip cursor={{ fill: "#F5E9E4" }} />
                  <Bar dataKey="orders" name="Orders" fill={MARK} radius={[4, 4, 0, 0]} maxBarSize={28} />
                </BarChart>
              </ResponsiveContainer>
            </ChartCard>
            <ChartCard title="Ventas por categoría" description="USD en el período">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={d.sales_by_category.map((c) => ({ ...c, sales: Number(c.sales) }))} layout="vertical" margin={{ left: 8, right: 16 }}>
                  <CartesianGrid stroke={GRID} horizontal={false} />
                  <XAxis type="number" tick={AXIS} tickLine={false} axisLine={false} tickFormatter={(v) => `$${v}`} />
                  <YAxis type="category" dataKey="category" tick={AXIS} tickLine={false} axisLine={false} width={110} />
                  <Tooltip formatter={(v) => [money(Number(v)), "Ventas"]} cursor={{ fill: "#F5E9E4" }} />
                  <Bar dataKey="sales" fill={MARK} radius={[0, 4, 4, 0]} maxBarSize={22} />
                </BarChart>
              </ResponsiveContainer>
            </ChartCard>
            <ChartCard title="Unidades en existencia" description="Evolución del inventario según los movimientos registrados">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={d.inventory_evolution} margin={{ left: 0, right: 8, top: 8 }}>
                  <CartesianGrid stroke={GRID} vertical={false} />
                  <XAxis dataKey="bucket" tick={AXIS} tickLine={false} axisLine={{ stroke: GRID }} minTickGap={24} />
                  <YAxis tick={AXIS} tickLine={false} axisLine={false} width={44} allowDecimals={false} />
                  <Tooltip formatter={(v) => [v, "Unidades"]} cursor={{ stroke: MARK, strokeDasharray: "3 3" }} />
                  <Area type="stepAfter" dataKey="units_on_hand" stroke={MARK} strokeWidth={2} fill={MARK} fillOpacity={0.08} />
                </AreaChart>
              </ResponsiveContainer>
            </ChartCard>
          </div>
          <div className="grid gap-6 lg:grid-cols-3">
            <Card><CardHeader title="Más vendidos" />
              <div className="p-3"><Table className="border-0"><thead><tr><Th>Producto</Th><Th className="text-right">Unidades</Th><Th className="text-right">Ventas</Th></tr></thead>
                <tbody>{d.top_products.length ? d.top_products.map((p) => <tr key={p.sku}><Td>{p.name}</Td><Td className="text-right">{p.units}</Td><Td className="text-right">{money(p.sales)}</Td></tr>) : <tr><Td colSpan={3} className="text-muted">No hubo ventas en el período.</Td></tr>}</tbody></Table></div></Card>
            <Card><CardHeader title="Menos vendidos" description="Productos publicados" />
              <div className="p-3"><Table className="border-0"><thead><tr><Th>Producto</Th><Th className="text-right">Unidades</Th></tr></thead>
                <tbody>{d.bottom_products.map((p) => <tr key={p.sku}><Td>{p.name}</Td><Td className="text-right">{p.units}</Td></tr>)}</tbody></Table></div></Card>
            <Card><CardHeader title="Órdenes por estado de pago" />
              <div className="p-3"><Table className="border-0"><thead><tr><Th>Estado</Th><Th className="text-right">Órdenes</Th></tr></thead>
                <tbody>{d.orders_by_status.length ? d.orders_by_status.map((o) => <tr key={o.status}><Td>{titleCase(o.status)}</Td><Td className="text-right">{o.count}</Td></tr>) : <tr><Td colSpan={2} className="text-muted">No hay órdenes.</Td></tr>}</tbody></Table></div></Card>
          </div>
        </div>
      )}
    </>
  );
}
