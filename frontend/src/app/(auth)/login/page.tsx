import Link from "next/link";
import { Suspense } from "react";

import { AuthCard } from "@/components/layout/auth-card";
import { LoginForm } from "@/features/auth/login-form";

export const metadata = { title: "Iniciar sesión" };

export default function LoginPage() {
  return (
    <AuthCard title="Qué bueno verte" subtitle="Inicia sesión en tu cuenta de Yalinnette Beauty."
      footer={<>¿Primera vez aquí? <Link href="/register" className="font-medium text-goldink hover:underline">Crear una cuenta</Link></>}>
      <Suspense><LoginForm portal="customer" /></Suspense>
    </AuthCard>
  );
}
