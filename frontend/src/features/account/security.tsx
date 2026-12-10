"use client";
import { startRegistration } from "@simplewebauthn/browser";
import { Fingerprint, KeyRound, Laptop, ShieldCheck, Smartphone, Trash2 } from "lucide-react";
import { useCallback, useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Field, Input, PasswordInput } from "@/components/ui/input";
import { Alert, Badge, Card, CardHeader, Skeleton } from "@/components/ui/misc";
import { Table, Td, Th } from "@/components/ui/table";
import { PasswordChecklist, passwordRules } from "@/features/auth/password-rules";
import { ask } from "@/features/ui/ask";
import { api, ApiError } from "@/lib/api";
import { useWebAuthnSupported } from "@/lib/hooks";
import { dateTime, titleCase } from "@/lib/utils";
import { useSession } from "@/stores/session";
import { toast } from "@/stores/ui";

import { withReauth } from "./reauth";

type Cred = { id: string; name: string; device_type: string; backed_up: boolean; created_at: string; last_used_at: string | null };
type MfaStatus = { mfa_enabled: boolean; mfa_required: boolean; totp_enabled: boolean; recovery_codes_remaining: number; webauthn_credentials: Cred[] };
type Sess = { id: string; ip_address: string; user_agent: string; auth_method: string; created_at: string; last_seen_at: string; current: boolean };
type Hist = { timestamp: string; action: string; result: string; ip_address: string; user_agent: string };

const err = (e: unknown, f: string) => toast.error(e instanceof ApiError ? e.message : f);

function RecoveryCodes({ codes, onClose }: { codes: string[] | null; onClose: () => void }) {
  return (
    <Dialog open={!!codes} onOpenChange={(o) => !o && onClose()} title="Guarda tus códigos de recuperación" description="Cada código funciona una sola vez. Guárdalos en un lugar seguro; no se volverán a mostrar.">
      <ul className="grid grid-cols-2 gap-2 rounded-lg bg-champagne/60 p-4 font-mono text-sm">{codes?.map((c) => <li key={c}>{c}</li>)}</ul>
      <div className="mt-4 flex justify-end gap-2">
        <Button variant="outline" onClick={() => navigator.clipboard.writeText(codes?.join("\n") ?? "").then(() => toast.success("Copiado."))}>Copiar</Button>
        <Button onClick={onClose}>Ya los guardé</Button>
      </div>
    </Dialog>
  );
}

function ChangePassword() {
  const [f, setF] = useState({ current_password: "", new_password: "", new_password_confirm: "" });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const valid = passwordRules.every((r) => r.test(f.new_password)) && f.new_password === f.new_password_confirm && !!f.current_password;
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await api("/auth/password/change/", { method: "POST", body: f });
      setF({ current_password: "", new_password: "", new_password_confirm: "" });
      toast.success("Contraseña cambiada. Se cerraron las otras sesiones.");
    } catch (e2) {
      setError(e2 instanceof ApiError ? (Object.values(e2.fields)[0]?.[0] ?? e2.message) : "No se pudo cambiar la contraseña.");
    } finally {
      setBusy(false);
    }
  }
  return (
    <Card>
      <CardHeader title="Contraseña" description="Usa una contraseña única de al menos 12 caracteres." />
      <form onSubmit={submit} className="grid gap-4 p-5 md:grid-cols-2">
        {error && <Alert tone="danger" className="md:col-span-2">{error}</Alert>}
        <Field label="Contraseña actual" htmlFor="cp" className="md:col-span-2"><PasswordInput id="cp" autoComplete="current-password" value={f.current_password} onChange={(e) => setF({ ...f, current_password: e.target.value })} /></Field>
        <Field label="Contraseña nueva" htmlFor="np"><PasswordInput id="np" autoComplete="new-password" value={f.new_password} onChange={(e) => setF({ ...f, new_password: e.target.value })} /><PasswordChecklist value={f.new_password} /></Field>
        <Field label="Confirmar contraseña nueva" htmlFor="np2" error={f.new_password_confirm && f.new_password !== f.new_password_confirm ? "Las contraseñas no coinciden." : undefined}>
          <PasswordInput id="np2" autoComplete="new-password" value={f.new_password_confirm} onChange={(e) => setF({ ...f, new_password_confirm: e.target.value })} />
        </Field>
        <div className="md:col-span-2"><Button type="submit" disabled={!valid} loading={busy}>Cambiar contraseña</Button></div>
      </form>
    </Card>
  );
}

function Totp({ status, reload, onCodes }: { status: MfaStatus; reload: () => void; onCodes: (c: string[] | null) => void }) {
  const [setup, setSetup] = useState<{ secret: string; qr_svg_data_uri: string } | null>(null);
  const [code, setCode] = useState("");
  const [disableCode, setDisableCode] = useState("");
  const [busy, setBusy] = useState(false);
  async function begin() {
    try { setSetup(await withReauth(() => api<{ secret: string; qr_svg_data_uri: string }>("/security/totp/setup/", { method: "POST" }))); } catch (e) { err(e, "No se pudo iniciar la configuración."); }
  }
  async function confirm(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    try {
      const r = await api<{ recovery_codes: string[] | null }>("/security/totp/confirm/", { method: "POST", body: { code } });
      setSetup(null); setCode(""); toast.success("App de autenticación activada."); onCodes(r.recovery_codes); reload(); useSession.getState().load(true);
    } catch (e2) { err(e2, "Código incorrecto."); } finally { setBusy(false); }
  }
  async function disable(e: React.FormEvent) {
    e.preventDefault();
    try { await withReauth(() => api("/security/totp/disable/", { method: "POST", body: { code: disableCode } })); setDisableCode(""); toast.success("App de autenticación eliminada."); reload(); useSession.getState().load(true); }
    catch (e2) { err(e2, "No se pudo eliminar."); }
  }
  return (
    <Card>
      <CardHeader title="App de autenticación (TOTP)" description="Google Authenticator, Microsoft Authenticator, 1Password, Authy…"
        action={status.totp_enabled ? <Badge tone="success">Activado</Badge> : <Badge tone="muted">Desactivada</Badge>} />
      <div className="p-5">
        {status.totp_enabled ? (
          <form onSubmit={disable} className="flex flex-wrap items-end gap-3">
            <Field label="Código actual para eliminarla" htmlFor="dis"><Input id="dis" inputMode="numeric" autoComplete="one-time-code" className="w-40" value={disableCode} onChange={(e) => setDisableCode(e.target.value)} /></Field>
            <Button type="submit" variant="outline" disabled={disableCode.length < 6}>Eliminar app de autenticación</Button>
          </form>
        ) : <Button onClick={begin}><Smartphone /> Configurar app de autenticación</Button>}
      </div>
      <Dialog open={!!setup} onOpenChange={(o) => { if (!o) { setSetup(null); setCode(""); } }} title="Configurar app de autenticación"
        description="Escanea el código QR con Google Authenticator, Microsoft Authenticator, 1Password o Authy.">
        {setup && (
          <form onSubmit={confirm} className="space-y-5">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={setup.qr_svg_data_uri} alt="Código QR para tu app de autenticación" className="mx-auto size-52 rounded-lg border border-border bg-white p-2" />
            <div className="space-y-2">
              <p className="text-sm">¿No puedes escanearlo? Escribe esta clave:</p>
              <code className="block break-all rounded bg-champagne px-3 py-2 text-xs">{setup.secret}</code>
            </div>
            <Field label="Código de 6 dígitos de la app" htmlFor="totp"><Input id="totp" inputMode="numeric" autoComplete="one-time-code" className="w-40" value={code} onChange={(e) => setCode(e.target.value)} /></Field>
            <div className="flex gap-2"><Button type="submit" loading={busy} disabled={code.length < 6}>Verificar y activar</Button><Button type="button" variant="ghost" onClick={() => { setSetup(null); setCode(""); }}>Cancelar</Button></div>
          </form>
        )}
      </Dialog>
    </Card>
  );
}

function Passkeys({ status, reload, onCodes }: { status: MfaStatus; reload: () => void; onCodes: (c: string[] | null) => void }) {
  const supported = useWebAuthnSupported();
  const [name, setName] = useState("");
  const [busy, setBusy] = useState(false);
  async function add() {
    setBusy(true);
    try {
      const options = await withReauth(() => api<Parameters<typeof startRegistration>[0]["optionsJSON"]>("/security/webauthn/register/begin/", { method: "POST" }));
      const credential = await startRegistration({ optionsJSON: options });
      const r = await api<{ recovery_codes: string[] | null }>("/security/webauthn/register/complete/", { method: "POST", body: { credential, name: name || "Llave de acceso" } });
      setName(""); toast.success("Llave de acceso añadida."); onCodes(r.recovery_codes); reload(); useSession.getState().load(true);
    } catch (e) { err(e, "El registro de la llave de acceso se canceló o falló."); } finally { setBusy(false); }
  }
  async function remove(c: Cred) {
    if ((await ask({ title: "Eliminar llave de acceso", message: `¿Eliminar “${c.name}”? Ya no podrás usarla para iniciar sesión.`, confirmLabel: "Eliminar", danger: true })) === null) return;
    try { await withReauth(() => api(`/security/webauthn/credentials/${c.id}/`, { method: "DELETE" })); toast.success("Eliminada."); reload(); useSession.getState().load(true); }
    catch (e) { err(e, "No se pudo eliminar."); }
  }
  return (
    <Card>
      <CardHeader title="Llaves de acceso y de seguridad (FIDO2)" description="Face ID, Touch ID, Windows Hello, YubiKey y otras llaves FIDO2. Resisten el phishing." />
      <div className="space-y-4 p-5">
        {status.webauthn_credentials.length > 0 && (
          <ul className="divide-y divide-border rounded-lg border border-border">
            {status.webauthn_credentials.map((c) => (
              <li key={c.id} className="flex items-center gap-3 px-4 py-3 text-sm">
                <Fingerprint className="size-5 text-goldink" aria-hidden />
                <div className="flex-1"><p className="font-medium">{c.name}</p><p className="text-xs text-muted">Añadida {dateTime(c.created_at)} · Último uso {dateTime(c.last_used_at)}{c.backed_up && " · Llave sincronizada"}</p></div>
                <Button variant="ghost" size="icon" aria-label={`Eliminar ${c.name}`} onClick={() => remove(c)}><Trash2 /></Button>
              </li>
            ))}
          </ul>
        )}
        {supported ? (
          <div className="flex flex-wrap items-end gap-3">
            <Field label="Nombre (opcional)" htmlFor="pkname"><Input id="pkname" className="w-60" placeholder="ej. iPhone, YubiKey" value={name} onChange={(e) => setName(e.target.value)} maxLength={60} /></Field>
            <Button onClick={add} loading={busy}><KeyRound /> Añadir llave de acceso</Button>
          </div>
        ) : <Alert tone="warning">Este navegador no admite llaves de acceso.</Alert>}
      </div>
    </Card>
  );
}

function Sessions() {
  const [rows, setRows] = useState<Sess[] | null>(null);
  const [hist, setHist] = useState<Hist[] | null>(null);
  const load = useCallback(() => {
    api<Sess[]>("/account/sessions/").then(setRows).catch(() => setRows([]));
    api<Hist[]>("/account/security-history/").then(setHist).catch(() => setHist([]));
  }, []);
  useEffect(() => { load(); }, [load]);
  return (
    <>
      <Card>
        <CardHeader title="Sesiones activas" description="Equipos con tu cuenta abierta ahora."
          action={<Button variant="outline" size="sm" onClick={async () => { try { await api("/account/sessions/revoke-others/", { method: "POST" }); toast.success("Se cerraron las otras sesiones."); load(); } catch (e) { err(e, "No se pudo completar."); } }}>Cerrar las otras sesiones</Button>} />
        <div className="p-5">
          {!rows ? <Skeleton className="h-24" /> : (
            <ul className="space-y-2">{rows.map((s) => (
              <li key={s.id} className="flex items-center gap-3 rounded-lg border border-border px-4 py-3 text-sm">
                <Laptop className="size-5 text-goldink" aria-hidden />
                <div className="min-w-0 flex-1"><p className="truncate">{s.user_agent || "Equipo desconocido"}</p><p className="text-xs text-muted">{s.ip_address} · {titleCase(s.auth_method)} · última actividad {dateTime(s.last_seen_at)}</p></div>
                {s.current ? <Badge tone="success">Este equipo</Badge> : (
                  <Button variant="ghost" size="sm" onClick={async () => { try { await api(`/account/sessions/${s.id}/`, { method: "DELETE" }); load(); } catch (e) { err(e, "No se pudo completar."); } }}>Cerrar sesión</Button>)}
              </li>))}</ul>
          )}
        </div>
      </Card>
      <Card>
        <CardHeader title="Actividad de seguridad" description="Accesos y cambios de seguridad recientes." />
        <div className="p-5">
          {!hist ? <Skeleton className="h-24" /> : !hist.length ? <p className="text-sm text-muted">Todavía no hay actividad.</p> : (
            <Table><thead><tr><Th>Cuándo</Th><Th>Evento</Th><Th>Resultado</Th><Th>IP</Th></tr></thead>
              <tbody>{hist.slice(0, 25).map((h, i) => (<tr key={i}><Td>{dateTime(h.timestamp)}</Td><Td>{titleCase(h.action.split(".").slice(1).join(" "))}</Td>
                <Td><Badge tone={h.result === "success" ? "success" : "danger"}>{titleCase(h.result)}</Badge></Td><Td className="text-muted">{h.ip_address}</Td></tr>))}</tbody></Table>
          )}
        </div>
      </Card>
    </>
  );
}

export function SecurityCenter({ enrol, showSessions = true }: { enrol?: boolean; showSessions?: boolean }) {
  const [status, setStatus] = useState<MfaStatus | null>(null);
  const [codes, setCodes] = useState<string[] | null>(null);
  const reload = useCallback(() => { api<MfaStatus>("/security/mfa/").then(setStatus).catch(() => undefined); }, []);
  useEffect(() => { reload(); }, [reload]);
  if (!status) return <Skeleton className="h-96" />;
  return (
    <div className="space-y-6">
      {status.mfa_required && !status.mfa_enabled && (
        <Alert tone="warning"><strong>La autenticación de múltiples factores es obligatoria para administradores.</strong> Añade una llave de acceso (recomendado) o una app de autenticación para desbloquear el portal.</Alert>
      )}
      {enrol && status.mfa_enabled && <Alert tone="success">MFA activado. Ya tienes acceso completo al portal de administración.</Alert>}
      <Card className="flex flex-wrap items-center gap-4 p-5">
        <ShieldCheck className={status.mfa_enabled ? "size-8 text-success" : "size-8 text-muted"} aria-hidden />
        <div className="flex-1"><p className="font-medium">La verificación en dos pasos está {status.mfa_enabled ? "activada" : "desactivada"}</p>
          <p className="text-sm text-muted">{status.mfa_enabled ? `Te quedan ${status.recovery_codes_remaining} códigos de recuperación.` : "Protege tu cuenta con una llave de acceso o una app de autenticación."}</p></div>
        {status.mfa_enabled && <Button variant="outline" onClick={async () => { try { const r = await withReauth(() => api<{ recovery_codes: string[] }>("/security/recovery-codes/", { method: "POST" })); setCodes(r.recovery_codes); reload(); } catch (e) { err(e, "No se pudo completar."); } }}>Generar nuevos códigos de recuperación</Button>}
      </Card>
      <Passkeys status={status} reload={reload} onCodes={setCodes} />
      <Totp status={status} reload={reload} onCodes={setCodes} />
      <ChangePassword />
      {showSessions && <Sessions />}
      <RecoveryCodes codes={codes} onClose={() => setCodes(null)} />
    </div>
  );
}
