import { Suspense } from "react";

import { SetPassword } from "@/features/auth/forgot-reset";

export const metadata = { title: "Restablecer contraseña" };
export default function Page() {
  return <Suspense><SetPassword portal="customer" endpoint="/auth/password/reset/" title="Elige una contraseña nueva" subtitle="Se cerrarán todas tus otras sesiones." done="/login" /></Suspense>;
}
