"use client";
import { PageHeader } from "@/components/ui/misc";
import { SecurityCenter } from "@/features/account/security";

export default function Page() {
  return <><PageHeader title="Seguridad" description="Protege tu cuenta con llaves de acceso y verificación en dos pasos." /><SecurityCenter showSessions={false} /></>;
}
