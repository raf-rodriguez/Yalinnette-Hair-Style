"use client";
import { ShieldCheck, UserCog } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { Field, Input, Textarea } from "@/components/ui/input";
import { Alert, Badge, Card, CardHeader, PageHeader, Skeleton } from "@/components/ui/misc";
import { withReauth } from "@/features/account/reauth";
import { api, ApiError } from "@/lib/api";
import { useSession } from "@/stores/session";
import { toast } from "@/stores/ui";

type S = { store_name: string; support_email: string; support_phone: string; tax_enabled: boolean; tax_label: string; tax_rate_percent: string; tax_applies_to_shipping: boolean;
  pickup_enabled: boolean; pickup_instructions: string; shipping_enabled: boolean; shipping_flat_fee: string; free_shipping_threshold: string | null; low_stock_default: number;
  admin_notification_email: string; stripe: { mode: string; publishable_key_configured: boolean; webhook_secret_configured: boolean; live_mode_authorized: boolean } };

export default function StoreSettings() {
  const user = useSession((s) => s.user);
  const canEdit = user?.role === "SUPER_ADMIN";
  const [s, setS] = useState<S | null>(null);
  const [errors, setErrors] = useState<Record<string, string[]>>({});
  useEffect(() => { api<S>("/admin/settings/").then(setS).catch(() => undefined); }, []);
  if (!s) return <Skeleton className="h-96" />;
  const text = (k: keyof S, label: string, props: React.InputHTMLAttributes<HTMLInputElement> = {}) => (
    <Field label={label} htmlFor={k} error={errors[k]?.[0]}><Input id={k} disabled={!canEdit} value={String(s[k] ?? "")} onChange={(e) => setS({ ...s, [k]: e.target.value })} {...props} /></Field>);
  const check = (k: keyof S, label: string) => (
    <label className="flex items-center gap-2 text-sm"><input type="checkbox" disabled={!canEdit} className="size-4 accent-[var(--yb-brown)]" checked={Boolean(s[k])} onChange={(e) => setS({ ...s, [k]: e.target.checked })} />{label}</label>);
  async function save(e: React.FormEvent) {
    e.preventDefault();
    if (!s) return;
    const { stripe: _stripe, ...body } = s;
    void _stripe;
    setErrors({});
    try { setS(await withReauth(() => api<S>("/admin/settings/", { method: "PATCH", body: { ...body, free_shipping_threshold: body.free_shipping_threshold || null } }))); toast.success("Configuración guardada."); }
    catch (e2) { if (e2 instanceof ApiError) { setErrors(e2.fields); toast.error(e2.message); } }
  }
  return (
    <>
      <PageHeader title="Configuración" description={canEdit ? "Los cambios quedan auditados y requieren confirmar tu identidad." : "Solo lectura: únicamente un super administrador puede cambiar la configuración comercial."}
        actions={<><Button asChild variant="outline"><Link href="/admin/settings/security"><ShieldCheck /> Seguridad y MFA</Link></Button>{canEdit && <Button asChild variant="outline"><Link href="/admin/settings/users"><UserCog /> Usuarios administradores</Link></Button>}</>} />
      <form onSubmit={save} className="space-y-6">
        <Card><CardHeader title="Tienda" /><div className="grid gap-4 p-5 sm:grid-cols-2">{text("store_name", "Nombre de la tienda")}{text("support_email", "Correo de apoyo", { type: "email" })}{text("support_phone", "Teléfono de apoyo")}{text("admin_notification_email", "Correo para avisos administrativos", { type: "email" })}{text("low_stock_default", "Mínimo de existencias predeterminado", { type: "number", min: 0 })}</div></Card>
        <Card><CardHeader title="Impuesto sobre ventas (IVU)" description="La tasa configurada aplica a los productos que pagan IVU. Confírmala con tu contador antes de producción." />
          <div className="grid gap-4 p-5 sm:grid-cols-2">{check("tax_enabled", "Cobrar IVU")}{check("tax_applies_to_shipping", "El IVU aplica al envío")}{text("tax_label", "Etiqueta")}{text("tax_rate_percent", "Tasa (%)", { inputMode: "decimal" })}</div></Card>
        <Card><CardHeader title="Entrega" /><div className="grid gap-4 p-5 sm:grid-cols-2">{check("pickup_enabled", "Recogido en la tienda")}{check("shipping_enabled", "Envío")}
          <Field label="Instrucciones de recogido" htmlFor="pi" className="sm:col-span-2"><Textarea id="pi" disabled={!canEdit} value={s.pickup_instructions} onChange={(e) => setS({ ...s, pickup_instructions: e.target.value })} /></Field>
          {text("shipping_flat_fee", "Costo fijo de envío (USD)", { inputMode: "decimal" })}{text("free_shipping_threshold", "Envío gratis desde (USD, vacío = nunca)", { inputMode: "decimal" })}</div></Card>
        <Card><CardHeader title="Pagos (Stripe)" description="Las claves se guardan como secretos del servidor y nunca se muestran." />
          <div className="flex flex-wrap gap-3 p-5 text-sm">
            <Badge tone={s.stripe.mode === "live" ? "danger" : "gold"}>Modo: {s.stripe.mode === "live" ? "real" : s.stripe.mode === "test" ? "prueba" : "sin configurar"}</Badge>
            <Badge tone={s.stripe.publishable_key_configured ? "success" : "warning"}>Clave pública {s.stripe.publishable_key_configured ? "configurada" : "falta"}</Badge>
            <Badge tone={s.stripe.webhook_secret_configured ? "success" : "warning"}>Secreto del webhook {s.stripe.webhook_secret_configured ? "configurado" : "falta"}</Badge>
            <Badge tone={s.stripe.live_mode_authorized ? "danger" : "muted"}>Modo real {s.stripe.live_mode_authorized ? "autorizado" : "bloqueado"}</Badge>
          </div>
          {!s.stripe.live_mode_authorized && <div className="px-5 pb-5"><Alert>Los pagos reales siguen desactivados hasta que la dueña autorice producción.</Alert></div>}
        </Card>
        {canEdit && <Button type="submit" size="lg">Guardar configuración</Button>}
      </form>
    </>
  );
}
