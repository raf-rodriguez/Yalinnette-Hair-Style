"use client";
import { Bell, ShoppingCart } from "lucide-react";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { EmptyState, Skeleton } from "@/components/ui/misc";
import { AvailabilityBadge, ProductCard, QuantityStepper, useBuyActions } from "@/features/catalog/product-card";
import { api, ApiError } from "@/lib/api";
import { cn, money } from "@/lib/utils";
import type { ProductDetail } from "@/types";

export default function ProductPage() {
  const { slug } = useParams<{ slug: string }>();
  const [p, setP] = useState<ProductDetail | null | "missing">(null);
  const [img, setImg] = useState(0);
  const [qty, setQty] = useState(1);
  const [busy, setBusy] = useState(false);
  const { addToCart, requestProduct } = useBuyActions();
  useEffect(() => { api<ProductDetail>(`/catalog/products/${slug}/`).then(setP).catch((e) => setP(e instanceof ApiError && e.status === 404 ? "missing" : "missing")); }, [slug]);

  if (p === null) return <div className="grid gap-8 md:grid-cols-2"><Skeleton className="aspect-square" /><div className="space-y-3"><Skeleton className="h-8 w-2/3" /><Skeleton className="h-6 w-1/4" /><Skeleton className="h-32" /></div></div>;
  if (p === "missing") return <EmptyState title="Producto no disponible" description="Este producto no existe o ya no se ofrece." />;
  const soldOut = p.availability === "out_of_stock";
  const unavailable = p.availability === "unavailable";
  const images = p.images.length ? p.images : [];
  const current = images[img];

  return (
    <>
      <div className="grid gap-8 md:grid-cols-2">
        <div>
          <div className="aspect-square overflow-hidden rounded-2xl border border-border bg-champagne">
            {current ? (
              // eslint-disable-next-line @next/next/no-img-element
              <img src={current.url} alt={current.alt_text || p.name} className={cn("size-full object-cover", (soldOut || unavailable) && "img-soldout")} />
            ) : <span className="flex size-full items-center justify-center font-display text-7xl text-nude">Y</span>}
          </div>
          {images.length > 1 && (
            <div className="mt-3 flex gap-2 overflow-x-auto" role="list" aria-label="Fotos del producto">
              {images.map((im, i) => (
                <button key={im.id} onClick={() => setImg(i)} aria-label={`Ver foto ${i + 1}`} aria-current={i === img}
                  className={cn("size-16 shrink-0 overflow-hidden rounded-lg border-2", i === img ? "border-gold" : "border-transparent")}>
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img src={im.url} alt="" className={cn("size-full object-cover", soldOut && "img-soldout")} />
                </button>
              ))}
            </div>
          )}
        </div>
        <div>
          <p className="text-xs uppercase tracking-widest text-goldink">{p.brand} · {p.category}</p>
          <h1 className="mt-2 text-4xl text-brown">{p.name}</h1>
          <p className="mt-1 text-xs text-muted">SKU {p.sku}</p>
          <div className="mt-4 flex items-center gap-3"><span className="text-3xl font-semibold text-brown">{money(p.price)}</span><AvailabilityBadge a={p.availability} /></div>
          {p.availability === "low_stock" && <p className="mt-2 text-sm text-amber-800">Solo quedan {p.available_quantity} unidades.</p>}
          <div className="mt-6 flex flex-wrap items-center gap-3">
            {soldOut ? (
              <>
                <QuantityStepper value={qty} max={50} onChange={setQty} label="Cantidad solicitada" />
                <Button variant="secondary" size="lg" onClick={() => requestProduct(p, qty)}><Bell /> Solicitar producto</Button>
                <p className="w-full text-xs text-muted">Este producto está agotado. Solicitarlo no es una compra y no se cobra nada; te avisaremos por correo si vuelve.</p>
              </>
            ) : unavailable ? <Button size="lg" disabled>No disponible</Button> : (
              <>
                <QuantityStepper value={qty} max={Math.max(1, p.available_quantity)} onChange={setQty} label="Cantidad" />
                <Button size="lg" loading={busy} onClick={async () => { setBusy(true); await addToCart(p, qty); setBusy(false); }}><ShoppingCart /> Añadir al carrito</Button>
              </>
            )}
          </div>
          <div className="mt-8 border-t border-border pt-6">
            <h2 className="text-xl text-brown">Descripción</h2>
            <p className="mt-2 whitespace-pre-line text-sm leading-relaxed text-dark/90">{p.description || "Sin descripción."}</p>
          </div>
        </div>
      </div>
      {p.related.length > 0 && (
        <section className="mt-14" aria-labelledby="related">
          <h2 id="related" className="mb-4 text-2xl text-brown">También te puede gustar</h2>
          <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-4">{p.related.map((r) => <ProductCard key={r.id} p={r} />)}</div>
        </section>
      )}
    </>
  );
}
