"use client";
import Link from "next/link";
import { useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { EmptyState, PageHeader, Skeleton } from "@/components/ui/misc";
import { Pagination, Table, Td, Th } from "@/components/ui/table";
import { StatusBadge } from "@/features/orders/status";
import { api, type Paginated } from "@/lib/api";
import { dateTime, money, titleCase } from "@/lib/utils";
import type { OrderListItem } from "@/types";

export default function OrdersPage() {
  const [page, setPage] = useState(1);
  const [data, setData] = useState<Paginated<OrderListItem> | null>(null);
  useEffect(() => { api<Paginated<OrderListItem>>(`/orders/?page=${page}`).then(setData).catch(() => setData({ count: 0, next: null, previous: null, results: [] })); }, [page]);
  return (
    <>
      <PageHeader title="Mis órdenes" description="Tu historial de compras y el estado de tus órdenes." />
      {!data ? <Skeleton className="h-64" /> : !data.results.length ? (
        <EmptyState title="Todavía no tienes órdenes" description="Cuando hagas una orden aparecerá aquí." action={<Button asChild><Link href="/products">Empezar a comprar</Link></Button>} />
      ) : (
        <>
          <Table>
            <thead><tr><Th>Orden</Th><Th>Fecha</Th><Th>Artículos</Th><Th>Entrega</Th><Th>Estado</Th><Th className="text-right">Total</Th></tr></thead>
            <tbody>{data.results.map((o) => (
              <tr key={o.id} className="hover:bg-champagne/30">
                <Td><Link href={`/orders/${o.id}`} className="font-medium text-brown hover:underline">{o.number}</Link></Td>
                <Td>{dateTime(o.created_at)}</Td><Td>{o.item_count}</Td><Td>{titleCase(o.delivery_method)}</Td>
                <Td><StatusBadge status={o.display_status} /></Td><Td className="text-right tabular-nums">{money(o.total)}</Td>
              </tr>))}
            </tbody>
          </Table>
          <Pagination page={page} count={data.count} onPage={setPage} />
        </>
      )}
    </>
  );
}
