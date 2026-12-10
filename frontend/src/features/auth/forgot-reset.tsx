"use client";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useRef, useState } from "react";

import { AuthCard } from "@/components/layout/auth-card";
import { Button } from "@/components/ui/button";
import { Field, Input, PasswordInput } from "@/components/ui/input";
import { Alert } from "@/components/ui/misc";
import { api, ApiError } from "@/lib/api";

import { PasswordChecklist, passwordRules } from "./password-rules";

export function ForgotPassword({ portal }: { portal: "customer" | "admin" }) {
  const [email, setEmail] = useState("");
  const [sent, setSent] = useState(false);
  const [busy, setBusy] = useState(false);
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    await api("/auth/password/forgot/", { method: "POST", body: { email } }).catch(() => undefined);
    setSent(true);
    setBusy(false);
  }
  const back = portal === "admin" ? "/admin/login" : "/login";
  return (
    <AuthCard portal={portal} title="¿Olvidaste tu contraseña?" subtitle="Te enviaremos un enlace seguro para cambiarla."
      footer={<Link href={back} className="text-goldink hover:underline">Volver a iniciar sesión</Link>}>
      {sent ? <Alert tone="success">Si existe una cuenta con ese correo, te llegará un enlace. Vence en 30 minutos y se usa una sola vez.</Alert> : (
        <form onSubmit={submit} className="space-y-4">
          <Field label="Correo electrónico" htmlFor="email"><Input id="email" type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} /></Field>
          <Button type="submit" className="w-full" loading={busy}>Enviar enlace</Button>
        </form>
      )}
    </AuthCard>
  );
}

export function SetPassword({ portal, endpoint, title, subtitle, done }: {
  portal: "customer" | "admin"; endpoint: string; title: string; subtitle: string; done: string;
}) {
  const params = useSearchParams();
  const router = useRouter();
  const token = params.get("token") ?? "";
  const [pw, setPw] = useState("");
  const [pw2, setPw2] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const valid = passwordRules.every((r) => r.test(pw)) && pw === pw2;
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await api(endpoint, { method: "POST", body: { token, password: pw, password_confirm: pw2 } });
      router.replace(`${done}?reset=1`);
    } catch (err) {
      setError(err instanceof ApiError ? (err.fields.password?.[0] ?? err.message) : "No se pudo guardar la contraseña.");
    } finally {
      setBusy(false);
    }
  }
  return (
    <AuthCard portal={portal} title={title} subtitle={subtitle}>
      {!token ? <Alert tone="danger">El enlace está incompleto. Pide uno nuevo.</Alert> : (
        <form onSubmit={submit} className="space-y-4">
          {error && <Alert tone="danger">{error}</Alert>}
          <Field label="Contraseña nueva" htmlFor="pw"><PasswordInput id="pw" autoComplete="new-password" value={pw} onChange={(e) => setPw(e.target.value)} required />
            <PasswordChecklist value={pw} /></Field>
          <Field label="Confirmar contraseña nueva" htmlFor="pw2" error={pw2 && pw !== pw2 ? "Las contraseñas no coinciden." : undefined}>
            <PasswordInput id="pw2" autoComplete="new-password" value={pw2} onChange={(e) => setPw2(e.target.value)} required />
          </Field>
          <Button type="submit" className="w-full" disabled={!valid} loading={busy}>Guardar contraseña</Button>
        </form>
      )}
    </AuthCard>
  );
}

export function VerifyEmail() {
  const params = useSearchParams();
  const token = params.get("token") ?? "";
  const isChange = params.get("type") === "email_change";
  const [state, setState] = useState<"working" | "ok" | "error">(token ? "working" : "error");
  const [message, setMessage] = useState(token ? "" : "El enlace de verificación está incompleto.");
  const [email, setEmail] = useState("");
  const [resent, setResent] = useState(false);
  const ran = useRef(false);
  useEffect(() => {
    if (ran.current) return; // single-use token: never submit twice (React strict mode)
    ran.current = true;
    if (!token) return;
    api<{ detail: string }>(isChange ? "/account/email/confirm/" : "/auth/verify-email/", { method: "POST", body: { token } })
      .then((r) => { setState("ok"); setMessage(r.detail); })
      .catch((e) => { setState("error"); setMessage(e instanceof ApiError ? (e.fields.token?.[0] ?? e.message) : "La verificación falló."); });
  }, [token, isChange]);
  return (
    <AuthCard title={isChange ? "Confirmar cambio de correo" : "Verifica tu correo"}>
      {state === "working" && <p className="text-sm text-muted" role="status">Verificando…</p>}
      {state === "ok" && (<><Alert tone="success">{message}</Alert><Button asChild className="mt-5 w-full"><Link href="/login">Iniciar sesión</Link></Button></>)}
      {state === "error" && (
        <div className="space-y-4">
          <Alert tone="danger">{message}</Alert>
          {!isChange && (resent ? <Alert tone="success">Si la cuenta necesita verificación, enviamos un enlace nuevo.</Alert> : (
            <form className="space-y-3" onSubmit={async (e) => { e.preventDefault(); await api("/auth/resend-verification/", { method: "POST", body: { email } }).catch(() => undefined); setResent(true); }}>
              <Field label="Enviar un enlace nuevo a" htmlFor="email"><Input id="email" type="email" required value={email} onChange={(e) => setEmail(e.target.value)} /></Field>
              <Button type="submit" variant="outline" className="w-full">Reenviar correo de verificación</Button>
            </form>
          ))}
        </div>
      )}
    </AuthCard>
  );
}
