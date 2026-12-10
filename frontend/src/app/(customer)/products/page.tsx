"use client";
import { Search } from "lucide-react";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";

import { Input, Select } from "@/components/ui/input";
import { EmptyState, PageHeader } from "@/components/ui/misc";
import { Pagination } from "@/components/ui/table";
import { ProductCard, ProductGridSkeleton } from "@/features/catalog/product-card";
import { api, type Paginated } from "@/lib/api";
import { qs } from "@/lib/utils";
import type { Category, ProductCard as P } from "@/types";

function Catalog() {
  const params = useSearchParams();
  const router = useRouter();
  const search = params.get("search") ?? "";
  const category = params.get("category") ?? "";
  const page = Number(params.get("page") ?? 1);
  const [term, setTerm] = useState(search);
  const [data, setData] = useState<Paginated<P> | null>(null);
  const [cats, setCats] = useState<Category[]>([]);

  useEffect(() => { api<Category[]>("/catalog/categories/").then(setCats).catch(() => undefined); }, []);
  useEffect(() => {
    const ctrl = new AbortController();
    api<Paginated<P>>(`/catalog/products/${qs({ search, category, page })}`, { signal: ctrl.signal }).then(setData).catch(() => undefined);
    return () => ctrl.abort();
  }, [search, category, page]);
  useEffect(() => {
    const t = setTimeout(() => { if (term !== search) router.replace(`/products${qs({ search: term, category })}`); }, 350);
    return () => clearTimeout(t);
  }, [term, search, category, router]);

  return (
    <>
      <PageHeader title="Productos" description="Todos los productos, de la A a la Z. Puedes solicitar los agotados." />
      <div className="mb-6 flex flex-col gap-3 sm:flex-row">
        <div className="relative flex-1">
          <label htmlFor="q" className="sr-only">Buscar productos</label>
          <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted" aria-hidden />
          <Input id="q" type="search" placeholder="Busca por nombre, marca, SKU o categoría" className="pl-9" value={term} onChange={(e) => setTerm(e.target.value)} />
        </div>
        <label htmlFor="cat" className="sr-only">Categoría</label>
        <Select id="cat" className="sm:w-60" value={category} onChange={(e) => router.replace(`/products${qs({ search, category: e.target.value })}`)}>
          <option value="">Todas las categorías</option>
          {cats.map((c) => <option key={c.id} value={c.slug}>{c.name}</option>)}
        </Select>
      </div>
      {!data ? <ProductGridSkeleton /> : data.results.length === 0 ? (
        <EmptyState title="No se encontraron productos" description={search ? `Nada coincide con “${search}”. Prueba otra búsqueda.` : "Todavía no hay productos en esta categoría."} />
      ) : (
        <>
          <p className="mb-3 text-sm text-muted" role="status">{data.count} producto{data.count === 1 ? "" : "s"}</p>
          <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">{data.results.map((p) => <ProductCard key={p.id} p={p} />)}</div>
          <Pagination page={page} count={data.count} onPage={(p) => router.push(`/products${qs({ search, category, page: p })}`)} />
        </>
      )}
    </>
  );
}

export default function ProductsPage() {
  return <Suspense fallback={<ProductGridSkeleton />}><Catalog /></Suspense>;
}
