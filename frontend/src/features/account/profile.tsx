"use client";
import { Camera } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { Button } from "@/components/ui/button";
import { Field, Input, PasswordInput } from "@/components/ui/input";
import { Alert, Card, CardHeader, Skeleton } from "@/components/ui/misc";
import { api, ApiError } from "@/lib/api";
import { useSession } from "@/stores/session";
import { toast } from "@/stores/ui";

type Profile = { first_name: string; last_name: string; email: string; phone_primary: string; phone_secondary: string; avatar_url: string | null };

export function ProfileEditor({ admin }: { admin?: boolean }) {
  const [p, setP] = useState<Profile | null>(null);
  const [errors, setErrors] = useState<Record<string, string[]>>({});
  const [busy, setBusy] = useState(false);
  const [email, setEmail] = useState({ new_email: "", password: "" });
  const [emailSent, setEmailSent] = useState(false);
  const fileRef = useRef<HTMLInputElement>(null);
  const reloadMe = () => useSession.getState().load(true);
  useEffect(() => { api<Profile>("/account/profile/").then(setP).catch(() => undefined); }, []);
  if (!p) return <Skeleton className="h-80" />;

  async function save(e: React.FormEvent) {
    e.preventDefault();
    if (!p) return;
    setBusy(true); setErrors({});
    try { setP(await api<Profile>("/account/profile/", { method: "PATCH", body: { first_name: p.first_name, last_name: p.last_name, phone_primary: p.phone_primary, phone_secondary: p.phone_secondary } })); toast.success("Perfil guardado."); reloadMe(); }
    catch (e2) { if (e2 instanceof ApiError) { setErrors(e2.fields); toast.error(e2.message); } } finally { setBusy(false); }
  }
  async function upload(f: File) {
    const fd = new FormData(); fd.append("avatar", f);
    try { const r = await api<{ avatar_url: string }>("/account/avatar/", { method: "POST", body: fd }); setP((x) => x && { ...x, avatar_url: r.avatar_url }); toast.success("Foto actualizada."); reloadMe(); }
    catch (e) { toast.error(e instanceof ApiError ? e.message : "No se pudo subir."); }
  }

  return (
    <div className="space-y-6">
      <Card>
        <CardHeader title="Información personal" />
        <form onSubmit={save} className="grid gap-5 p-5 md:grid-cols-[140px_1fr]">
          <div className="flex flex-col items-center gap-2">
            {p.avatar_url ? (
              // eslint-disable-next-line @next/next/no-img-element
              <img src={p.avatar_url} alt="Foto de perfil" className="size-28 rounded-full object-cover" />
            ) : <span className="flex size-28 items-center justify-center rounded-full bg-nude font-display text-4xl text-brown">{p.first_name.charAt(0)}</span>}
            <input ref={fileRef} type="file" accept="image/jpeg,image/png,image/webp" className="sr-only" id="avatar" onChange={(e) => e.target.files?.[0] && upload(e.target.files[0])} />
            <Button type="button" variant="outline" size="sm" onClick={() => fileRef.current?.click()}><Camera /> Cambiar foto</Button>
            <p className="text-center text-[11px] text-muted">JPG, PNG o WEBP · máx. 5 MB</p>
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Nombre" htmlFor="fn" error={errors.first_name?.[0]}><Input id="fn" autoComplete="given-name" value={p.first_name} onChange={(e) => setP({ ...p, first_name: e.target.value })} /></Field>
            <Field label="Apellido" htmlFor="ln" error={errors.last_name?.[0]}><Input id="ln" autoComplete="family-name" value={p.last_name} onChange={(e) => setP({ ...p, last_name: e.target.value })} /></Field>
            <Field label="Correo electrónico" htmlFor="em" hint="Cámbialo abajo; tendrás que confirmar el correo nuevo."><Input id="em" value={p.email} disabled /></Field>
            <Field label={admin ? "Teléfono" : "Teléfono principal"} htmlFor="ph1" error={errors.phone_primary?.[0]}><Input id="ph1" type="tel" autoComplete="tel" placeholder="(787) 555-0123" value={p.phone_primary} onChange={(e) => setP({ ...p, phone_primary: e.target.value })} /></Field>
            {!admin && <Field label="Teléfono secundario" htmlFor="ph2" error={errors.phone_secondary?.[0]}><Input id="ph2" type="tel" value={p.phone_secondary} onChange={(e) => setP({ ...p, phone_secondary: e.target.value })} /></Field>}
            <div className="sm:col-span-2"><Button type="submit" loading={busy}>Guardar cambios</Button></div>
          </div>
        </form>
      </Card>
      <Card>
        <CardHeader title="Cambiar correo" description="Enviaremos un enlace de confirmación al correo nuevo y avisaremos al actual." />
        {emailSent ? <div className="p-5"><Alert tone="success">Revisa el correo nuevo para confirmar el cambio.</Alert></div> : (
          <form className="grid gap-4 p-5 sm:grid-cols-3 sm:items-end" onSubmit={async (e) => { e.preventDefault(); try { await api("/account/email/change/", { method: "POST", body: email }); setEmailSent(true); } catch (e2) { toast.error(e2 instanceof ApiError ? (Object.values(e2.fields)[0]?.[0] ?? e2.message) : "No se pudo completar."); } }}>
            <Field label="Correo nuevo" htmlFor="ne"><Input id="ne" type="email" value={email.new_email} onChange={(e) => setEmail({ ...email, new_email: e.target.value })} required /></Field>
            <Field label="Contraseña actual" htmlFor="ep"><PasswordInput id="ep" autoComplete="current-password" value={email.password} onChange={(e) => setEmail({ ...email, password: e.target.value })} required /></Field>
            <Button type="submit" variant="outline">Enviar confirmación</Button>
          </form>
        )}
      </Card>
    </div>
  );
}
