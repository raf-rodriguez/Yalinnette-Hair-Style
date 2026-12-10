"use client";
import { Input, Select } from "@/components/ui/input";

export type PeriodValue = { period: string; date_from?: string; date_to?: string };
export function PeriodPicker({ value, onChange }: { value: PeriodValue; onChange: (v: PeriodValue) => void }) {
  return (
    <div className="flex flex-wrap items-center gap-2">
      <label htmlFor="period" className="sr-only">Período</label>
      <Select id="period" className="w-40" value={value.period} onChange={(e) => onChange({ period: e.target.value })}>
        <option value="day">Hoy</option><option value="week">Últimos 7 días</option><option value="month">Últimos 30 días</option>
        <option value="year">Últimos 12 meses</option><option value="custom">Fechas específicas</option>
      </Select>
      {value.period === "custom" && (
        <>
          <label htmlFor="df" className="sr-only">Desde</label><Input id="df" type="date" className="w-40" value={value.date_from ?? ""} onChange={(e) => onChange({ ...value, date_from: e.target.value })} />
          <label htmlFor="dt" className="sr-only">Hasta</label><Input id="dt" type="date" className="w-40" value={value.date_to ?? ""} onChange={(e) => onChange({ ...value, date_to: e.target.value })} />
        </>
      )}
    </div>
  );
}
