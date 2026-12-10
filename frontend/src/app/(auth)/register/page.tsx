"use client";
import { zodResolver } from "@hookform/resolvers/zod";
import Link from "next/link";
import { useState } from "react";
import { useForm, useWatch } from "react-hook-form";
import { z } from "zod";

import { AuthCard } from "@/components/layout/auth-card";
import { Button } from "@/components/ui/button";
import { Field, Input, PasswordInput } from "@/components/ui/input";
import { Alert } from "@/components/ui/misc";
import { PasswordChecklist, passwordSchema } from "@/features/auth/password-rules";
import { api, ApiError } from "@/lib/api";

const schema = z.object({
  first_name: z.string().trim().min(1, "Escribe tu nombre.").max(80),
  last_name: z.string().trim().min(1, "Escribe tu apellido.").max(80),
  email: z.string().email("Escribe un correo electrónico válido."),
  password: passwordSchema,
  password_confirm: z.string(),
  accept_terms: z.boolean().refine((v) => v, "Debes aceptar los términos y la política de privacidad."),
  website: z.string().optional(),
}).refine((v) => v.password === v.password_confirm, { path: ["password_confirm"], message: "Las contraseñas no coinciden." });
type Values = z.infer<typeof schema>;

export default function RegisterPage() {
  const [done, setDone] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const { register, handleSubmit, control, setError: setFieldError, formState: { errors, isSubmitting } } = useForm<Values>({
    resolver: zodResolver(schema), defaultValues: { accept_terms: false, website: "" },
  });
  const password = useWatch({ control, name: "password" });

  async function onSubmit(v: Values) {
    setError(null);
    try {
      await api("/auth/register/", { method: "POST", body: v });
      setDone(true);
    } catch (e) {
      if (e instanceof ApiError) {
        for (const [k, msgs] of Object.entries(e.fields)) setFieldError(k as keyof Values, { message: msgs[0] });
        setError(e.message);
      } else setError("No se pudo completar el registro. Inténtalo de nuevo.");
    }
  }

  if (done) {
    return (
      <AuthCard title="Revisa tu correo" subtitle="Te enviamos un enlace para verificar tu correo electrónico.">
        <Alert tone="success">Si la información es válida, te llegará un correo de verificación. El enlace vence en 24 horas.</Alert>
        <Button asChild variant="outline" className="mt-5 w-full"><Link href="/login">Volver a iniciar sesión</Link></Button>
      </AuthCard>
    );
  }

  return (
    <AuthCard title="Crea tu cuenta" subtitle="Compra tus esenciales de belleza y sigue tus órdenes."
      footer={<>¿Ya tienes cuenta? <Link href="/login" className="font-medium text-goldink hover:underline">Iniciar sesión</Link></>}>
      <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
        {error && <Alert tone="danger">{error}</Alert>}
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Nombre" htmlFor="first_name" error={errors.first_name?.message}>
            <Input id="first_name" autoComplete="given-name" aria-invalid={!!errors.first_name} {...register("first_name")} />
          </Field>
          <Field label="Apellido" htmlFor="last_name" error={errors.last_name?.message}>
            <Input id="last_name" autoComplete="family-name" aria-invalid={!!errors.last_name} {...register("last_name")} />
          </Field>
        </div>
        <Field label="Correo electrónico" htmlFor="email" error={errors.email?.message}>
          <Input id="email" type="email" autoComplete="email" aria-invalid={!!errors.email} {...register("email")} />
        </Field>
        <Field label="Contraseña" htmlFor="password" error={errors.password?.message}>
          <PasswordInput id="password" autoComplete="new-password" aria-invalid={!!errors.password} {...register("password")} />
          <PasswordChecklist value={password ?? ""} />
        </Field>
        <Field label="Confirmar contraseña" htmlFor="password_confirm" error={errors.password_confirm?.message}>
          <PasswordInput id="password_confirm" autoComplete="new-password" aria-invalid={!!errors.password_confirm} {...register("password_confirm")} />
        </Field>
        <div aria-hidden className="absolute -left-[9999px]" >
          <label htmlFor="website">Sitio web</label><input id="website" tabIndex={-1} autoComplete="off" {...register("website")} />
        </div>
        <label className="flex items-start gap-2 text-sm text-dark">
          <input type="checkbox" className="mt-0.5 size-4 accent-[var(--yb-brown)]" {...register("accept_terms")} />
          <span>Acepto los <Link href="/terms" className="text-goldink underline" target="_blank">Términos y Condiciones</Link> y la <Link href="/privacy" className="text-goldink underline" target="_blank">Política de Privacidad</Link>.</span>
        </label>
        {errors.accept_terms && <p role="alert" className="text-xs text-danger">{errors.accept_terms.message}</p>}
        <Button type="submit" className="w-full" loading={isSubmitting}>Crear cuenta</Button>
      </form>
    </AuthCard>
  );
}
