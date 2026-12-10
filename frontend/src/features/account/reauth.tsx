"use client";
import { useState } from "react";
import { create } from "zustand";

import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Field, Input, PasswordInput } from "@/components/ui/input";
import { Alert } from "@/components/ui/misc";
import { api, ApiError } from "@/lib/api";

type Pending = { resolve: (ok: boolean) => void };
const useReauthStore = create<{ pending: Pending | null; ask: () => Promise<boolean>; close: (ok: boolean) => void }>((set, get) => ({
  pending: null,
  ask: () => new Promise<boolean>((resolve) => set({ pending: { resolve } })),
  close: (ok) => { get().pending?.resolve(ok); set({ pending: null }); },
}));

/** Runs a sensitive operation; if the API requires recent authentication, asks the user to confirm identity and retries once. */
export async function withReauth<T>(fn: () => Promise<T>): Promise<T> {
  try {
    return await fn();
  } catch (e) {
    if (e instanceof ApiError && e.code === "reauth_required") {
      const ok = await useReauthStore.getState().ask();
      if (ok) return fn();
      throw new ApiError(403, "reauth_cancelled", "Se canceló la confirmación de identidad.");
    }
    throw e;
  }
}

export function ReauthDialog() {
  const { pending, close } = useReauthStore();
  const [mode, setMode] = useState<"password" | "totp">("password");
  const [value, setValue] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await api("/auth/reauth/", { method: "POST", body: { [mode]: value } });
      setValue("");
      close(true);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "La verificación falló.");
    } finally {
      setBusy(false);
    }
  }
  return (
    <Dialog open={!!pending} onOpenChange={(o) => { if (!o) { setValue(""); close(false); } }} title="Confirma que eres tú" description="Por tu seguridad, confirma tu identidad para continuar.">
      <form onSubmit={submit} className="space-y-4">
        {error && <Alert tone="danger">{error}</Alert>}
        <Field label={mode === "password" ? "Contraseña" : "Código de autenticación"} htmlFor="reauth">
          {mode === "password" ? <PasswordInput id="reauth" autoComplete="current-password" value={value} onChange={(e) => setValue(e.target.value)} required autoFocus />
            : <Input id="reauth" inputMode="numeric" autoComplete="one-time-code" value={value} onChange={(e) => setValue(e.target.value)} required autoFocus />}
        </Field>
        <div className="flex items-center justify-between">
          <button type="button" className="text-sm text-goldink hover:underline" onClick={() => { setMode(mode === "password" ? "totp" : "password"); setValue(""); }}>
            {mode === "password" ? "Usar código de autenticación" : "Usar contraseña"}
          </button>
          <Button type="submit" loading={busy}>Confirmar</Button>
        </div>
      </form>
    </Dialog>
  );
}
