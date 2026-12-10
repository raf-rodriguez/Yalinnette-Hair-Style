"use client";
import { Elements, PaymentElement, useElements, useStripe } from "@stripe/react-stripe-js";
import { loadStripe, type Stripe } from "@stripe/stripe-js";
import { CreditCard, Plus, Star, Trash2 } from "lucide-react";
import { useCallback, useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Alert, Badge, Card, EmptyState, Skeleton } from "@/components/ui/misc";
import { ask } from "@/features/ui/ask";
import { api, ApiError } from "@/lib/api";
import { toast } from "@/stores/ui";

type PM = { id: string; brand: string; last4: string; exp_month: number; exp_year: number; wallet: string | null; is_default: boolean };
let stripePromise: Promise<Stripe | null> | null = null;

function AddCardForm({ onDone }: { onDone: () => void }) {
  const stripe = useStripe();
  const elements = useElements();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!stripe || !elements) return;
    setBusy(true); setError(null);
    const r = await stripe.confirmSetup({ elements, confirmParams: { return_url: `${window.location.origin}/settings/payment-methods` }, redirect: "if_required" });
    setBusy(false);
    if (r.error) return setError(r.error.message ?? "No se pudo guardar la tarjeta.");
    toast.success("Tarjeta guardada de forma segura con Stripe.");
    onDone();
  }
  return (
    <form onSubmit={submit} className="space-y-4">
      <PaymentElement options={{ layout: "tabs", wallets: { applePay: "never", googlePay: "never" } }} />
      {error && <Alert tone="danger">{error}</Alert>}
      <Button type="submit" className="w-full" loading={busy} disabled={!stripe}>Guardar tarjeta</Button>
      <p className="text-center text-xs text-muted">Los datos de la tarjeta van directo a Stripe. Solo guardamos la marca, los últimos 4 dígitos y el vencimiento.</p>
    </form>
  );
}

export function PaymentMethods() {
  const [rows, setRows] = useState<PM[] | null>(null);
  const [setup, setSetup] = useState<{ client_secret: string; publishable_key: string } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const load = useCallback(() => api<{ payment_methods: PM[] }>("/payments/methods/").then((r) => setRows(r.payment_methods)).catch((e) => { setRows([]); setError(e instanceof ApiError ? e.message : null); }), []);
  useEffect(() => { load(); }, [load]);
  async function add() {
    try {
      const s = await api<{ client_secret: string; publishable_key: string }>("/payments/methods/setup-intent/", { method: "POST" });
      if (!s.publishable_key) return toast.error("Los pagos todavía no están configurados.");
      stripePromise ??= loadStripe(s.publishable_key);
      setSetup(s);
    } catch (e) { toast.error(e instanceof ApiError ? e.message : "Los pagos no están disponibles en este momento."); }
  }
  return (
    <>
      <div className="mb-4 flex justify-end"><Button onClick={add}><Plus /> Añadir tarjeta</Button></div>
      {error && <Alert tone="warning" className="mb-4">{error}</Alert>}
      {!rows ? <Skeleton className="h-32" /> : !rows.length ? <EmptyState title="No hay tarjetas guardadas" description="Guarda una tarjeta para pagar más rápido. Apple Pay y Google Pay aparecen al pagar cuando están disponibles." icon={<CreditCard className="size-6" />} /> : (
        <ul className="grid gap-3 md:grid-cols-2">{rows.map((m) => (
          <li key={m.id}><Card className="flex items-center gap-4 p-4">
            <CreditCard className="size-8 text-goldink" aria-hidden />
            <div className="flex-1 text-sm"><p className="font-medium capitalize">{m.brand} •••• {m.last4}</p><p className="text-xs text-muted">Vence {String(m.exp_month).padStart(2, "0")}/{m.exp_year}{m.wallet && ` · ${m.wallet}`}</p></div>
            {m.is_default ? <Badge tone="gold">Preferida</Badge> : <Button variant="ghost" size="sm" onClick={async () => { await api(`/payments/methods/${m.id}/default/`, { method: "POST" }).catch(() => toast.error("No se pudo completar.")); load(); }}><Star /> Usar como preferida</Button>}
            <Button variant="ghost" size="icon" aria-label={`Eliminar tarjeta terminada en ${m.last4}`} onClick={async () => { if ((await ask({ title: "Eliminar tarjeta", message: "¿Eliminar esta tarjeta guardada?", confirmLabel: "Eliminar", danger: true })) !== null) { await api(`/payments/methods/${m.id}/`, { method: "DELETE" }).catch(() => toast.error("No se pudo completar.")); load(); } }}><Trash2 /></Button>
          </Card></li>))}
        </ul>
      )}
      <Dialog open={!!setup} onOpenChange={(o) => !o && setSetup(null)} title="Añadir una tarjeta">
        {setup && stripePromise && (
          <Elements stripe={stripePromise} options={{ clientSecret: setup.client_secret, appearance: { variables: { colorPrimary: "#65483E", borderRadius: "8px" } } }}>
            <AddCardForm onDone={() => { setSetup(null); load(); }} />
          </Elements>
        )}
      </Dialog>
    </>
  );
}
