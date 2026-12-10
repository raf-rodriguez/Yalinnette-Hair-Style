import { Suspense } from "react";

import { VerifyEmail } from "@/features/auth/forgot-reset";

export const metadata = { title: "Verificar correo" };
export default function Page() {
  return <Suspense><VerifyEmail /></Suspense>;
}
