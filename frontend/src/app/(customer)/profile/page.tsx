"use client";
import { PageHeader } from "@/components/ui/misc";
import { AddressBook } from "@/features/account/addresses";
import { ProfileEditor } from "@/features/account/profile";

export default function Page() {
  return (
    <>
      <PageHeader title="Perfil" description="Tu información personal." />
      <ProfileEditor />
      <section id="addresses" aria-labelledby="addresses-title" className="mt-10 scroll-mt-24">
        <h2 id="addresses-title" className="font-display text-2xl text-dark">Dirección postal</h2>
        <p className="mb-4 text-sm text-muted">Tu dirección para el correo. Añade también una dirección de envío si quieres recibir tus órdenes en otro lugar.</p>
        <AddressBook defaultKind="postal" />
      </section>
    </>
  );
}
