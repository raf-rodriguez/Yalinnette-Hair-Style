"use client";
import { zodResolver } from "@hookform/resolvers/zod";
import { startAuthentication } from "@simplewebauthn/browser";
import { Fingerprint, KeyRound } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { Alert } from "@/components/ui/misc";
import { Button } from "@/components/ui/button";
import { Field, Input, PasswordInput } from "@/components/ui/input";
import { api, ApiError } from "@/lib/api";
import { useWebAuthnSupported } from "@/lib/hooks";
import { useSession } from "@/stores/session";
import type { Me } from "@/types";

const schema = z.object({
  email: z.string().email("Escribe un correo electrónico válido."),
  password: z.string().min(1, "Escribe tu contraseña."),
  remember_me: z.boolean(),
});
type Values = z.infer<typeof schema>;
type LoginResponse = { mfa_required: boolean; methods?: string[]; user?: Me; mfa_enrollment_required?: boolean };

function safeNext(next: string | null, portal: "customer" | "admin"): string {
  const fallback = portal === "admin" ? "/admin/dashboard" : "/dashboard";
  if (!next || !next.startsWith("/") || next.startsWith("//")) return fallback; // open-redirect protection
  if (portal === "admin" ? !next.startsWith("/admin") : next.startsWith("/admin")) return fallback;
  return next;
}

export function LoginForm({ portal }: { portal: "customer" | "admin" }) {
  const router = useRouter();
  const params = useSearchParams();
  const setUser = useSession((s) => s.set);
  const [error, setError] = useState<string | null>(null);
  const [mfa, setMfa] = useState<string[] | null>(null);
  const [method, setMethod] = useState<"totp" | "recovery_code">("totp");
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const webauthn = useWebAuthnSupported();
  const form = useForm<Values>({ resolver: zodResolver(schema), defaultValues: { email: "", password: "", remember_me: false } });

  function finish(user: Me | undefined, enrol?: boolean) {
    if (user) setUser(user);
    if (portal === "admin" && (enrol || (user && !user.mfa_enabled))) return router.replace("/admin/settings/security?enrol=1");
    router.replace(safeNext(params.get("next"), portal));
  }

  async function onSubmit(values: Values) {
    setError(null);
    try {
      const r = await api<LoginResponse>("/auth/login/", { method: "POST", body: { ...values, portal } });
      if (r.mfa_required) {
        setMfa(r.methods ?? []);
        setMethod(r.methods?.includes("totp") ? "totp" : "recovery_code");
        return;
      }
      finish(r.user, r.mfa_enrollment_required);
    } catch (e) {
      if (e instanceof ApiError && e.code === "email_not_verified") {
        setError("Primero verifica tu correo. Busca el enlace en tu bandeja de entrada.");
      } else setError(e instanceof ApiError ? e.message : "No se pudo iniciar sesión. Inténtalo de nuevo.");
    }
  }

  async function verifyCode(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const r = await api<{ user: Me }>("/auth/mfa/verify/", { method: "POST", body: { method, code } });
      finish(r.user);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "La verificación falló.");
      if (err instanceof ApiError && err.code === "mfa_expired") setMfa(null);
    } finally {
      setBusy(false);
    }
  }

  async function verifyWithKey() {
    setBusy(true);
    setError(null);
    try {
      const options = await api<Parameters<typeof startAuthentication>[0]["optionsJSON"]>("/auth/mfa/webauthn/begin/", { method: "POST" });
      const credential = await startAuthentication({ optionsJSON: options });
      const r = await api<{ user: Me }>("/auth/mfa/webauthn/complete/", { method: "POST", body: { credential } });
      finish(r.user);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "La verificación con la llave se canceló o falló.");
    } finally {
      setBusy(false);
    }
  }

  async function passkeySignIn() {
    setBusy(true);
    setError(null);
    try {
      const options = await api<Parameters<typeof startAuthentication>[0]["optionsJSON"]>("/auth/passkey/begin/", { method: "POST" });
      const credential = await startAuthentication({ optionsJSON: options });
      const r = await api<{ user: Me }>("/auth/passkey/complete/", { method: "POST", body: { credential, portal, remember_me: form.getValues("remember_me") } });
      finish(r.user);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "El acceso con llave se canceló o falló.");
    } finally {
      setBusy(false);
    }
  }

  if (mfa) {
    return (
      <div className="space-y-5">
        <Alert>Esta cuenta tiene verificación en dos pasos.</Alert>
        {error && <Alert tone="danger">{error}</Alert>}
        {mfa.includes("webauthn") && (
          <Button type="button" variant="secondary" className="w-full" onClick={verifyWithKey} loading={busy}>
            <Fingerprint /> Usar llave de acceso o de seguridad
          </Button>
        )}
        {(mfa.includes("totp") || mfa.includes("recovery_code")) && (
          <form onSubmit={verifyCode} className="space-y-4">
            <Field label={method === "totp" ? "Código de autenticación" : "Código de recuperación"} htmlFor="mfa-code">
              <Input id="mfa-code" value={code} onChange={(e) => setCode(e.target.value)} autoComplete="one-time-code"
                inputMode={method === "totp" ? "numeric" : "text"} placeholder={method === "totp" ? "123456" : "XXXXXX-XXXXXX"} required autoFocus />
            </Field>
            <Button type="submit" className="w-full" loading={busy}>Verificar</Button>
            <div className="flex justify-between text-sm">
              {mfa.includes("totp") && mfa.includes("recovery_code") && (
                <button type="button" className="text-goldink hover:underline" onClick={() => { setMethod(method === "totp" ? "recovery_code" : "totp"); setCode(""); }}>
                  {method === "totp" ? "Usar un código de recuperación" : "Usar app de autenticación"}
                </button>
              )}
              <button type="button" className="text-muted hover:underline" onClick={() => { setMfa(null); setCode(""); }}>Volver</button>
            </div>
          </form>
        )}
      </div>
    );
  }

  const { register, handleSubmit, formState } = form;
  return (
    <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
      {params.get("reset") === "1" && <Alert tone="success">Tu contraseña se cambió. Inicia sesión.</Alert>}
      {error && <Alert tone="danger">{error}</Alert>}
      <Field label="Correo electrónico" htmlFor="email" error={formState.errors.email?.message}>
        <Input id="email" type="email" autoComplete="username webauthn" aria-invalid={!!formState.errors.email} {...register("email")} />
      </Field>
      <Field label="Contraseña" htmlFor="password" error={formState.errors.password?.message}>
        <PasswordInput id="password" autoComplete="current-password" aria-invalid={!!formState.errors.password} {...register("password")} />
      </Field>
      <div className="flex items-center justify-between text-sm">
        <label className="flex items-center gap-2 text-dark">
          <input type="checkbox" className="size-4 accent-[var(--yb-brown)]" {...register("remember_me")} /> Recordarme
        </label>
        <Link href={portal === "admin" ? "/admin/forgot-password" : "/forgot-password"} className="text-goldink hover:underline">¿Olvidaste tu contraseña?</Link>
      </div>
      <Button type="submit" className="w-full" loading={formState.isSubmitting}>Iniciar sesión</Button>
      {webauthn && (
        <Button type="button" variant="outline" className="w-full" onClick={passkeySignIn} loading={busy}><KeyRound /> Entrar con llave de acceso</Button>
      )}
    </form>
  );
}
