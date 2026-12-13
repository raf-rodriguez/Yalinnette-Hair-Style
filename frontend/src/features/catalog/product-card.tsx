"use client";
import { Bell, Minus, Plus, ShoppingCart } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/misc";
import { ApiError, api } from "@/lib/api";
import { cn, money } from "@/lib/utils";
import { useCart } from "@/stores/cart";
import { useSession } from "@/stores/session";
import { toast } from "@/stores/ui";
import type { Availability, ProductCard as P } from "@/types";

export function AvailabilityBadge({ a }: { a: Availability }) {
  if (a === "in_stock") return <Badge tone="success">Disponible</Badge>;
  if (a === "low_stock") return <Badge tone="warning">Quedan pocos</Badge>;
  if (a === "out_of_stock") return <Badge tone="muted">Agotado</Badge>;
  return <Badge tone="muted">No disponible</Badge>;
}

export function QuantityStepper({ value, max, onChange, disabled, label }: { value: number; max: number; onChange: (n: number) => void; disabled?: boolean; label: string }) {
  return (
    <div className="inline-flex h-10 items-center rounded-lg border border-border bg-surface" role="group" aria-label={label}>
      <button type="button" className="flex size-10 items-center justify-center text-brown disabled:opacity-40" onClick={() => onChange(Math.max(1, value - 1))}
        disabled={disabled || value <= 1} aria-label="Reducir cantidad"><Minus className="size-4" /></button>
      <span className="w-8 text-center text-sm tabular-nums" aria-live="polite">{value}</span>
      <button type="button" className="flex size-10 items-center justify-center text-brown disabled:opacity-40" onClick={() => onChange(Math.min(max, value + 1))}
        disabled={disabled || value >= max} aria-label="Aumentar cantidad"><Plus className="size-4" /></button>
    </div>
  );
}

export function useBuyActions() {
  const user = useSession((s) => s.user);
  const add = useCart((s) => s.add);
  const router = useRouter();
  async function addToCart(p: P, qty: number) {
    if (!user) return router.push(`/login?next=${encodeURIComponent(`/products/${p.slug}`)}`);
    try {
      await add(p.id, qty);
      toast.success(`${p.name} se añadió a tu carrito.`);
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "No se pudo añadir al carrito.");
    }
  }
  async function requestProduct(p: P, qty = 1) {
    if (!user) return router.push(`/login?next=${encodeURIComponent(`/products/${p.slug}`)}`);
    try {
      await api("/product-requests/", { method: "POST", body: { product_id: p.id, quantity: qty } });
      toast.success("Solicitud guardada. Te avisaremos por correo si vuelve. Esto no es una compra.");
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "No se pudo guardar la solicitud.");
    }
  }
  return { addToCart, requestProduct };
}

/** Moves the holographic reflection with the mouse. */
function trackPointer(e: React.PointerEvent<HTMLElement>) {
  const box = e.currentTarget.getBoundingClientRect();
  e.currentTarget.style.setProperty("--holo-x", `${((e.clientX - box.left) / box.width) * 100}%`);
  e.currentTarget.style.setProperty("--holo-y", `${((e.clientY - box.top) / box.height) * 100}%`);
}

export function ProductCard({ p }: { p: P }) {
  const [qty, setQty] = useState(1);
  const [busy, setBusy] = useState(false);
  const { addToCart, requestProduct } = useBuyActions();
  const soldOut = p.availability === "out_of_stock";
  const unavailable = p.availability === "unavailable";
  return (
    <article className="holo-card group flex flex-col overflow-hidden rounded-2xl" onPointerMove={trackPointer}>
      <Link href={`/products/${p.slug}`} className="relative block aspect-square overflow-hidden bg-champagne">
        {p.image_url ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img src={p.image_url} alt={p.name} loading="lazy" className={cn("size-full object-cover transition-transform duration-300 group-hover:scale-[1.03]", (soldOut || unavailable) && "img-soldout")} />
        ) : <span className="flex size-full items-center justify-center font-display text-5xl text-nude">Y</span>}
        {!soldOut && !unavailable && <span className="holo-foil" aria-hidden="true" />}
        <span className="absolute left-3 top-3 inline-flex rounded-full bg-white"><AvailabilityBadge a={p.availability} /></span>
      </Link>
      {/* Split flat: solid blocks of colour with a slanted cut, no shadows or gradients on the text areas. */}
      <div className="split-top relative -mt-6 flex flex-col gap-1 bg-surface px-4 pb-3 pt-8">
        <p className="text-xs uppercase tracking-wide text-goldink">{p.brand || p.category}</p>
        <h3 className="line-clamp-2 font-sans text-base font-medium text-dark"><Link href={`/products/${p.slug}`} className="hover:underline">{p.name}</Link></h3>
        <p className="text-xs text-muted">{p.category}</p>
      </div>
      <div className="flex flex-1 flex-col bg-champagne">
        <p className="self-start rounded-br-2xl bg-brown px-4 py-1.5 text-lg font-semibold text-white">{money(p.price)}</p>
        <div className="mt-auto flex flex-wrap items-center gap-2 p-4 pt-3">
          {soldOut ? (
            <>
              <QuantityStepper value={1} max={1} onChange={() => undefined} disabled label={`Cantidad de ${p.name}`} />
              <Button variant="secondary" size="md" className="flex-1" onClick={() => requestProduct(p)}><Bell /> Solicitar producto</Button>
            </>
          ) : unavailable ? (
            <Button variant="outline" className="flex-1" disabled>No disponible</Button>
          ) : (
            <>
              <QuantityStepper value={qty} max={Math.max(1, p.available_quantity)} onChange={setQty} label={`Cantidad de ${p.name}`} />
              <Button className="flex-1" loading={busy} onClick={async () => { setBusy(true); await addToCart(p, qty); setBusy(false); }}>
                <ShoppingCart /> Añadir al carrito
              </Button>
            </>
          )}
          <Button asChild variant="link" size="sm" className="w-full justify-start"><Link href={`/products/${p.slug}`}>Ver detalles</Link></Button>
        </div>
      </div>
    </article>
  );
}

export function ProductGridSkeleton({ n = 8 }: { n?: number }) {
  return (
    <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4" aria-busy="true" aria-label="Cargando productos">
      {Array.from({ length: n }).map((_, i) => (
        <div key={i} className="overflow-hidden rounded-xl border border-border bg-surface">
          <div className="skeleton aspect-square" /><div className="space-y-2 p-4"><div className="skeleton h-3 w-1/3 rounded" /><div className="skeleton h-4 w-3/4 rounded" /><div className="skeleton h-5 w-1/4 rounded" /></div>
        </div>
      ))}
    </div>
  );
}
