"use client";
import { PageHeader } from "@/components/ui/misc";
import { ProfileEditor } from "@/features/account/profile";

export default function Page() {
  return <><PageHeader title="Perfil" description="Tu perfil de administrador." /><ProfileEditor admin /></>;
}
