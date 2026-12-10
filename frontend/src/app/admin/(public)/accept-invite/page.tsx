import { Suspense } from "react";

import { SetPassword } from "@/features/auth/forgot-reset";

export const metadata = { title: "Aceptar invitación", robots: { index: false } };
export default function Page() {
  return <Suspense><SetPassword portal="admin" endpoint="/auth/invite/accept/" title="Bienvenida al equipo" subtitle="Crea tu contraseña. Después activarás una llave de acceso o una app de autenticación." done="/admin/login" /></Suspense>;
}
