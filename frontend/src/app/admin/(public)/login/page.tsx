import { Suspense } from "react";

import { AuthCard } from "@/components/layout/auth-card";
import { LoginForm } from "@/features/auth/login-form";

export const metadata = { title: "Acceso de administración", robots: { index: false, follow: false } };
export default function AdminLoginPage() {
  return (
    <AuthCard portal="admin" title="Yalinnette Beauty Admin" subtitle="Acceso para administradores. Requiere autenticación de múltiples factores.">
      <Suspense><LoginForm portal="admin" /></Suspense>
    </AuthCard>
  );
}
