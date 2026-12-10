"use client";
import { useSearchParams } from "next/navigation";
import { Suspense } from "react";

import { PageHeader } from "@/components/ui/misc";
import { SecurityCenter } from "@/features/account/security";

function Security() {
  const enrol = useSearchParams().get("enrol") === "1";
  return <><PageHeader title="Seguridad y MFA" description="Los administradores deben mantener al menos un método de MFA. Se recomiendan las llaves de acceso FIDO2." /><SecurityCenter enrol={enrol} /></>;
}
export default function Page() { return <Suspense><Security /></Suspense>; }
