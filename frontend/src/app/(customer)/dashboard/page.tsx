"use client";
import Link from "next/link";
import { useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/misc";
import { ProductCard, ProductGridSkeleton } from "@/features/catalog/product-card";
import { api } from "@/lib/api";
import { useSession } from "@/stores/session";
import type { Category, ProductCard as P } from "@/types";

type Home = { best_sellers: P[]; popular: P[]; new_arrivals: P[]; categories: Category[]; definitions: Record<string, string> };

function Section({ title, hint, items }: { title: string; hint?: string; items: P[] }) {
  if (!items.length) return null;
  return (
    <section className="mt-10" aria-labelledby={title}>
      <div className="mb-4 flex items-end justify-between gap-3">
        <div><h2 id={title} className="text-2xl text-brown">{title}</h2>{hint && <p className="text-xs text-muted">{hint}</p>}</div>
        <Link href="/products" className="text-sm text-goldink hover:underline">Ver todo</Link>
      </div>
      <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">{items.slice(0, 8).map((p) => <ProductCard key={p.id} p={p} />)}</div>
    </section>
  );
}

export default function DashboardPage() {
  const user = useSession((s) => s.user);
  const [data, setData] = useState<Home | null>(null);
  useEffect(() => { api<Home>("/catalog/home/").then(setData).catch(() => setData({ best_sellers: [], popular: [], new_arrivals: [], categories: [], definitions: {} })); }, []);
  return (
    <>
      <section className="overflow-hidden rounded-2xl bg-gradient-to-br from-champagne via-[#f2ddd4] to-nude/60 px-6 py-10 sm:px-10">
        <p className="text-xs uppercase tracking-[0.25em] text-goldink">Your Beauty. Your Essence.</p>
        <h1 className="mt-2 text-4xl text-brown sm:text-5xl">Hola{user ? `, ${user.first_name}` : ""}</h1>
        <p className="mt-3 max-w-xl text-dark/80">Cuidado del cabello y la piel, cosméticos y accesorios seleccionados por Yalinnette Beauty, con envío en Puerto Rico o recogido en la tienda.</p>
        <div className="mt-6 flex flex-wrap gap-3"><Button asChild size="lg"><Link href="/products">Comprar productos</Link></Button><Button asChild variant="outline" size="lg"><Link href="/orders">Mis órdenes</Link></Button></div>
      </section>
      {!data ? <div className="mt-10"><ProductGridSkeleton /></div> : (
        <>
          {data.categories.length > 0 && (
            <section className="mt-10" aria-labelledby="cats">
              <h2 id="cats" className="mb-4 text-2xl text-brown">Compra por categoría</h2>
              <div className="flex flex-wrap gap-2">{data.categories.map((c) => (
                <Link key={c.id} href={`/products?category=${c.slug}`} className="rounded-full border border-border bg-surface px-4 py-2 text-sm text-dark hover:border-gold hover:bg-champagne">
                  {c.name}{c.product_count !== null && <span className="ml-1 text-muted">({c.product_count})</span>}
                </Link>))}
              </div>
            </section>
          )}
          <Section title="Los más vendidos" hint={data.definitions.best_sellers} items={data.best_sellers} />
          <Section title="Populares ahora" hint={data.definitions.popular} items={data.popular} />
          <Section title="Recién llegados" items={data.new_arrivals} />
          {!data.new_arrivals.length && <div className="mt-10"><EmptyState title="Nuestro catálogo llega pronto" description="Los productos aparecerán aquí tan pronto se publiquen." /></div>}
        </>
      )}
    </>
  );
}
