"use client";
import Link from "next/link";
import { useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { EmptyState, PageHeader, Skeleton } from "@/components/ui/misc";
import { Table, Td, Th } from "@/components/ui/table";
import { StatusBadge } from "@/features/orders/status";
import { api, ApiError, type Paginated } from "@/lib/api";
import { dateTime } from "@/lib/utils";
import { toast } from "@/stores/ui";

type Req = { id: number; product_name: string; product_slug: string; quantity: number; status: string; availability: string; created_at: string };

export default function RequestsPage() {
  const [rows, setRows] = useState<Req[] | null>(null);
  const load = () => api<Paginated<Req> | Req[]>("/product-requests/").then((r) => setRows(Array.isArray(r) ? r : r.results)).catch(() => setRows([]));
  useEffect(() => { load(); }, []);
  return (
    <>
      <PageHeader title="Solicitudes de productos" description="Productos agotados sobre los que pediste aviso. Las solicitudes no son compras." />
      {!rows ? <Skeleton className="h-48" /> : !rows.length ? <EmptyState title="No hay solicitudes" description="Usa “Solicitar producto” en cualquier artículo agotado." action={<Button asChild><Link href="/products">Ver productos</Link></Button>} /> : (
        <Table>
          <thead><tr><Th>Producto</Th><Th>Cant.</Th><Th>Estado</Th><Th>Solicitado</Th><Th /></tr></thead>
          <tbody>{rows.map((r) => (
            <tr key={r.id}><Td><Link href={`/products/${r.product_slug}`} className="hover:underline">{r.product_name}</Link></Td><Td>{r.quantity}</Td>
              <Td><StatusBadge status={r.status} /></Td><Td>{dateTime(r.created_at)}</Td>
              <Td className="text-right">{["pending", "available", "notified"].includes(r.status) && (
                <Button variant="ghost" size="sm" onClick={async () => { try { await api(`/product-requests/${r.id}/cancel/`, { method: "POST" }); load(); } catch (e) { toast.error(e instanceof ApiError ? e.message : "No se pudo cancelar."); } }}>Cancelar</Button>)}</Td></tr>))}
          </tbody>
        </Table>
      )}
    </>
  );
}
