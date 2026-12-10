"use client";
import Link from "next/link";
import { useEffect, useState } from "react";

import { Input, Select } from "@/components/ui/input";
import { Badge, EmptyState, PageHeader, Skeleton } from "@/components/ui/misc";
import { Pagination, Table, Td, Th } from "@/components/ui/table";
import { api, type Paginated } from "@/lib/api";
import { type CustomerRow, statusTone } from "@/features/admin/customers";
import { dateOnly, dateTime, money, qs, titleCase } from "@/lib/utils";

export default function CustomersPage() {
  const [f, setF] = useState({ search: "", status: "", verified: "", page: 1 });
  const [data, setData] = useState<Paginated<CustomerRow> | null>(null);
  useEffect(() => { const t = setTimeout(() => api<Paginated<CustomerRow>>(`/admin/customers/${qs(f)}`).then(setData).catch(() => undefined), 250); return () => clearTimeout(t); }, [f]);
  return (
    <>
      <PageHeader title="Clientas" description="Directorio de clientas. Nunca se muestran contraseñas, secretos de MFA ni datos de tarjetas." />
      <div className="mb-4 grid gap-2 sm:grid-cols-3">
        <Input type="search" aria-label="Buscar" placeholder="Nombre, correo o teléfono" value={f.search} onChange={(e) => setF({ ...f, search: e.target.value, page: 1 })} />
        <Select aria-label="Estado" value={f.status} onChange={(e) => setF({ ...f, status: e.target.value, page: 1 })}><option value="">Cualquier estado</option><option value="active">Activa</option><option value="blocked">Bloqueada</option><option value="inactive">Inactiva</option></Select>
        <Select aria-label="Verificación de correo" value={f.verified} onChange={(e) => setF({ ...f, verified: e.target.value, page: 1 })}><option value="">Cualquier verificación</option><option value="1">Verificado</option><option value="0">Sin verificar</option></Select>
      </div>
      {!data ? <Skeleton className="h-64" /> : !data.results.length ? <EmptyState title="No se encontraron clientas" /> : (
        <>
          <Table>
            <thead><tr><Th>Clienta</Th><Th>Teléfono</Th><Th>Dirección postal</Th><Th>Registro</Th><Th>Último acceso</Th><Th className="text-right">Órdenes</Th><Th className="text-right">Gastado</Th><Th>Estado</Th></tr></thead>
            <tbody>{data.results.map((c) => (
              <tr key={c.id} className="hover:bg-champagne/30">
                <Td><Link href={`/admin/customers/${c.id}`} className="font-medium text-brown hover:underline">{c.first_name} {c.last_name}</Link><p className="text-xs text-muted">{c.email}</p></Td>
                <Td className="text-xs">{c.phone_primary || "—"}{c.phone_secondary && <><br />{c.phone_secondary}</>}</Td>
                <Td className="max-w-[220px] text-xs">{c.postal_address ? `${c.postal_address.line1}, ${c.postal_address.city} ${c.postal_address.postal_code}` : "—"}</Td>
                <Td className="text-xs">{dateOnly(c.created_at)}</Td><Td className="text-xs">{dateTime(c.last_login)}</Td>
                <Td className="text-right">{c.order_count}</Td><Td className="text-right">{money(c.total_spent)}</Td>
                <Td><Badge tone={statusTone[c.status as keyof typeof statusTone] ?? "neutral"}>{titleCase(c.status)}</Badge>{!c.email_verified && <Badge tone="warning" className="ml-1">sin verificar</Badge>}</Td>
              </tr>))}</tbody>
          </Table>
          <Pagination page={f.page} count={data.count} onPage={(page) => setF({ ...f, page })} />
        </>
      )}
    </>
  );
}
