import { Suspense } from "react";

import { SetPassword } from "@/features/auth/forgot-reset";

export const metadata = { title: "Restablecer contraseña de admin", robots: { index: false } };
export default function Page() {
  return <Suspense><SetPassword portal="admin" endpoint="/auth/password/reset/" title="Elige una contraseña nueva" subtitle="El MFA se seguirá pidiendo después del cambio." done="/admin/login" /></Suspense>;
}
