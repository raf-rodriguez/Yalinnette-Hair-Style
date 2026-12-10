"use client";
import { Elements, PaymentElement, useElements, useStripe } from "@stripe/react-stripe-js";
import { loadStripe, type Stripe } from "@stripe/stripe-js";
import { CreditCard, Lock, MapPin, Store, Truck } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { Alert, Card, EmptyState, PageHeader, Skeleton } from "@/components/ui/misc";
import { CartTotals } from "@/features/checkout/totals";
import { api, ApiError } from "@/lib/api";
import { cn, money } from "@/lib/utils";
import { useCart } from "@/stores/cart";
import type { Address, Cart, OrderDetail } from "@/types";

type StoreInfo = { pickup_enabled: boolean; pickup_instructions?: string; shipping_enabled: boolean; tax_label?: string };
type SavedCard = { id: string; brand: string; last4: string; exp_month: number; exp_year: number; is_default: boolean };
type CheckoutResult = { order: OrderDetail; client_secret: string; publishable_key: string; reservation_minutes: number };

let stripePromise: Promise<Stripe | null> | null = null;
function getStripe(key: string) {
  stripePromise ??= loadStripe(key);
  return stripePromise;
}

function PayStep({ result, cards }: { result: CheckoutResult; cards: SavedCard[] }) {
  const stripe = useStripe();
  const elements = useElements();
  const router = useRouter();
  const [card, setCard] = useState<string>(cards.find((c) => c.is_default)?.id ?? cards[0]?.id ?? "new");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const returnUrl = `${window.location.origin}/orders/${result.order.id}?checkout=1`;

  async function pay() {
    if (!stripe || !elements) return;
    setBusy(true);
    setError(null);
    // The order is marked paid ONLY by the verified Stripe webhook on the server — never by this page.
    const res = card === "new"
      ? await stripe.confirmPayment({ elements, confirmParams: { return_url: returnUrl }, redirect: "if_required" })
      : await stripe.confirmCardPayment(result.client_secret, { payment_method: card, return_url: returnUrl });
    if (res.error) {
      setError(res.error.message ?? "No se pudo completar el pago.");
      setBusy(false);
      return;
    }
    router.replace(`/orders/${result.order.id}?checkout=1`);
  }

  return (
    <div className="space-y-4">
      {cards.length > 0 && (
        <fieldset className="space-y-2">
          <legend className="mb-1 text-sm font-medium text-dark">Método de pago</legend>
          {cards.map((c) => (
            <label key={c.id} className={cn("flex cursor-pointer items-center gap-3 rounded-lg border px-4 py-3 text-sm", card === c.id ? "border-gold bg-champagne/50" : "border-border")}>
              <input type="radio" name="card" value={c.id} checked={card === c.id} onChange={() => setCard(c.id)} className="accent-[var(--yb-brown)]" />
              <CreditCard className="size-4 text-goldink" aria-hidden />
              <span className="capitalize">{c.brand}</span> •••• {c.last4}<span className="text-muted">vence {String(c.exp_month).padStart(2, "0")}/{c.exp_year}</span>
              {c.is_default && <span className="ml-auto text-xs text-goldink">Preferida</span>}
            </label>
          ))}
          <label className={cn("flex cursor-pointer items-center gap-3 rounded-lg border px-4 py-3 text-sm", card === "new" ? "border-gold bg-champagne/50" : "border-border")}>
            <input type="radio" name="card" value="new" checked={card === "new"} onChange={() => setCard("new")} className="accent-[var(--yb-brown)]" />
            Usar otra tarjeta o billetera digital
          </label>
        </fieldset>
      )}
      <div className={card === "new" ? "" : "hidden"}><PaymentElement options={{ layout: "tabs" }} /></div>
      {error && <Alert tone="danger">{error}</Alert>}
      <Button size="lg" className="w-full" onClick={pay} loading={busy} disabled={!stripe}><Lock /> Pagar {money(result.order.total)}</Button>
      <p className="text-center text-xs text-muted">Los pagos se procesan de forma segura con Stripe. Yalinnette Beauty nunca guarda el número de tu tarjeta ni el CVV.</p>
    </div>
  );
}

export default function CheckoutPage() {
  const cart = useCart((s) => s.cart);
  const refresh = useCart((s) => s.refresh);
  const [store, setStore] = useState<StoreInfo | null>(null);
  const [addresses, setAddresses] = useState<Address[]>([]);
  const [cards, setCards] = useState<SavedCard[]>([]);
  const [method, setMethod] = useState<"pickup" | "shipping">("pickup");
  const [addressId, setAddressId] = useState<number | null>(null);
  const [quote, setQuote] = useState<Cart | null>(null);
  const [result, setResult] = useState<CheckoutResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    refresh().catch(() => undefined);
    api<StoreInfo>("/store/info/").then((s) => { setStore(s); if (!s.pickup_enabled && s.shipping_enabled) setMethod("shipping"); }).catch(() => setStore({ pickup_enabled: true, shipping_enabled: true }));
    api<Address[] | { results: Address[] }>("/account/addresses/").then((a) => {
      const list = (Array.isArray(a) ? a : a.results).filter((x) => x.kind === "shipping" || x.kind === "physical");
      setAddresses(list);
      setAddressId((list.find((x) => x.is_default && x.kind === "shipping") ?? list[0])?.id ?? null);
    }).catch(() => undefined);
    api<{ payment_methods: SavedCard[] }>("/payments/methods/").then((r) => setCards(r.payment_methods)).catch(() => undefined);
  }, [refresh]);

  useEffect(() => { api<Cart>(`/cart/?delivery_method=${method}`).then(setQuote).catch(() => undefined); }, [method, cart?.item_count]);

  const stripe = result?.publishable_key ? getStripe(result.publishable_key) : null;

  async function placeOrder() {
    setBusy(true);
    setError(null);
    try {
      setResult(await api<CheckoutResult>("/checkout/", { method: "POST", body: { delivery_method: method, address_id: method === "shipping" ? addressId : null } }));
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "No se pudo procesar la orden. Inténtalo de nuevo.");
    } finally {
      setBusy(false);
    }
  }

  if (!cart || !quote || !store) return <div className="space-y-3"><Skeleton className="h-9 w-48" /><Skeleton className="h-60" /></div>;
  if (!cart.items.length && !result) return <EmptyState title="Tu carrito está vacío" action={<Button asChild><Link href="/products">Ver productos</Link></Button>} />;

  return (
    <>
      <PageHeader title="Pagar" description="Los totales, impuestos y disponibilidad se calculan y verifican en nuestro servidor." />
      <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_380px]">
        <div className="space-y-6">
          <Card className="p-5">
            <h2 className="mb-3 text-xl text-brown">1. Entrega</h2>
            <div className="grid gap-3 sm:grid-cols-2" role="radiogroup" aria-label="Método de entrega">
              {store.pickup_enabled && (
                <button type="button" role="radio" aria-checked={method === "pickup"} disabled={!!result} onClick={() => setMethod("pickup")}
                  className={cn("flex items-start gap-3 rounded-lg border p-4 text-left", method === "pickup" ? "border-gold bg-champagne/50" : "border-border")}>
                  <Store className="mt-0.5 size-5 shrink-0 text-goldink" aria-hidden /><span><span className="block font-medium">Recogido en la tienda</span><span className="text-xs text-muted">{store.pickup_instructions || "Te avisaremos por correo cuando esté lista."}</span></span>
                </button>
              )}
              {store.shipping_enabled && (
                <button type="button" role="radio" aria-checked={method === "shipping"} disabled={!!result} onClick={() => setMethod("shipping")}
                  className={cn("flex items-start gap-3 rounded-lg border p-4 text-left", method === "shipping" ? "border-gold bg-champagne/50" : "border-border")}>
                  <Truck className="mt-0.5 size-5 shrink-0 text-goldink" aria-hidden /><span><span className="block font-medium">Envío</span><span className="text-xs text-muted">Direcciones en Puerto Rico y Estados Unidos</span></span>
                </button>
              )}
            </div>
            {method === "shipping" && (
              <div className="mt-4">
                {addresses.length === 0 ? (
                  <Alert tone="warning">Primero añade una dirección de envío. <Link href="/profile#addresses" className="underline">Administrar direcciones</Link></Alert>
                ) : (
                  <fieldset className="space-y-2">
                    <legend className="mb-1 text-sm font-medium">Enviar a</legend>
                    {addresses.map((a) => (
                      <label key={a.id} className={cn("flex cursor-pointer gap-3 rounded-lg border p-3 text-sm", addressId === a.id ? "border-gold bg-champagne/50" : "border-border")}>
                        <input type="radio" name="addr" checked={addressId === a.id} disabled={!!result} onChange={() => setAddressId(a.id)} className="mt-1 accent-[var(--yb-brown)]" />
                        <MapPin className="mt-0.5 size-4 shrink-0 text-goldink" aria-hidden />
                        <span><span className="font-medium">{a.recipient_name || a.label}</span><br />{a.line1}{a.line2 && `, ${a.line2}`}{a.urbanization && `, Urb. ${a.urbanization}`}<br />{a.city}, {a.state} {a.postal_code}</span>
                      </label>
                    ))}
                  </fieldset>
                )}
              </div>
            )}
          </Card>
          <Card className="p-5">
            <h2 className="mb-3 text-xl text-brown">2. Pago</h2>
            {!result ? (
              <>
                {error && <Alert tone="danger" className="mb-3">{error}</Alert>}
                {quote.summary.problems.length > 0 && <Alert tone="danger" className="mb-3">{quote.summary.problems.join(" ")}</Alert>}
                <Button size="lg" className="w-full" onClick={placeOrder} loading={busy}
                  disabled={quote.summary.problems.length > 0 || (method === "shipping" && !addressId)}>Continuar al pago</Button>
                <p className="mt-2 text-xs text-muted">Tus artículos quedan reservados mientras pagas. Al continuar aceptas nuestros <Link href="/terms" className="underline">Términos</Link> y <Link href="/returns" className="underline">Política de Devoluciones</Link>.</p>
              </>
            ) : stripe ? (
              <>
                <Alert className="mb-4">Orden {result.order.number} creada. Los artículos están reservados por {result.reservation_minutes} minutos.</Alert>
                <Elements stripe={stripe} options={{ clientSecret: result.client_secret, appearance: { theme: "stripe", variables: { colorPrimary: "#65483E", colorText: "#49342B", borderRadius: "8px" } } }}>
                  <PayStep result={result} cards={cards} />
                </Elements>
              </>
            ) : <Alert tone="danger">Los pagos no están configurados. Comunícate con la tienda.</Alert>}
          </Card>
        </div>
        <Card className="h-fit p-5 lg:sticky lg:top-24">
          <h2 className="mb-3 text-xl text-brown">Resumen</h2>
          <ul className="mb-4 space-y-2 text-sm">
            {(result?.order.items ?? quote.items.map((i) => ({ id: i.id, product_name: i.product.name, quantity: i.quantity, line_subtotal: i.line_subtotal }))).map((i) => (
              <li key={i.id} className="flex justify-between gap-3"><span className="text-dark/90">{i.product_name} × {i.quantity}</span><span className="tabular-nums">{money(i.line_subtotal)}</span></li>
            ))}
          </ul>
          <CartTotals summary={result ? { ...result.order, delivery_method: result.order.delivery_method } : quote.summary} />
        </Card>
      </div>
    </>
  );
}
