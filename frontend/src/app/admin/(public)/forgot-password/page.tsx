import { ForgotPassword } from "@/features/auth/forgot-reset";

export const metadata = { title: "Restablecer contraseña de admin", robots: { index: false } };
export default function Page() {
  return <ForgotPassword portal="admin" />;
}
