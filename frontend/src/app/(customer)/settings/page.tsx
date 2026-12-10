import { ChevronRight, CreditCard, ShieldCheck, UserRound } from "lucide-react";
import Link from "next/link";

import { Card, PageHeader } from "@/components/ui/misc";

const items = [
  { href: "/profile", icon: UserRound, title: "Perfil", text: "Nombre, teléfono, foto, correo y dirección postal" },
  { href: "/settings/security", icon: ShieldCheck, title: "Seguridad", text: "Contraseña, llaves de acceso y verificación en dos pasos" },
  { href: "/settings/payment-methods", icon: CreditCard, title: "Métodos de pago", text: "Tarjetas guardadas de forma segura con Stripe" },
];
export default function SettingsPage() {
  return (
    <>
      <PageHeader title="Configuración" />
      <div className="grid gap-4 md:grid-cols-2">{items.map((i) => (
        <Link key={i.href} href={i.href}><Card className="flex items-center gap-4 p-5 transition-colors hover:border-gold">
          <i.icon className="size-6 text-goldink" aria-hidden /><div className="flex-1"><p className="font-medium text-dark">{i.title}</p><p className="text-sm text-muted">{i.text}</p></div><ChevronRight className="size-5 text-muted" aria-hidden />
        </Card></Link>))}
      </div>
    </>
  );
}
