import { ForgotPassword } from "@/features/auth/forgot-reset";

export const metadata = { title: "Olvidé mi contraseña" };
export default function Page() {
  return <ForgotPassword portal="customer" />;
}
