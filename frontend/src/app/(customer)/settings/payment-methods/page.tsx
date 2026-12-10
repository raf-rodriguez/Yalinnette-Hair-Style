"use client";
import { PageHeader } from "@/components/ui/misc";
import { PaymentMethods } from "@/features/account/payment-methods";

export default function Page() {
  return <><PageHeader title="Métodos de pago" description="Nunca guardamos el número completo de la tarjeta ni el CVV." /><PaymentMethods /></>;
}
