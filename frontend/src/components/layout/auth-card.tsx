import Link from "next/link";

import { Logo } from "./app-shell";

export function AuthCard({ portal = "customer", title, subtitle, children, footer }: {
  portal?: "customer" | "admin"; title: string; subtitle?: string; children: React.ReactNode; footer?: React.ReactNode;
}) {
  return (
    <main className="flex min-h-screen items-center justify-center bg-gradient-to-br from-champagne via-cream to-white px-4 py-10">
      <div className="w-full max-w-md">
        <div className="mb-6 flex justify-center">
          <Link href={portal === "admin" ? "/admin/login" : "/products"}><Logo portal={portal} /></Link>
        </div>
        <div className="rounded-2xl border border-border bg-surface p-7 shadow-sm sm:p-8">
          <h1 className="text-3xl text-brown">{title}</h1>
          {subtitle && <p className="mt-1 text-sm text-muted">{subtitle}</p>}
          <div className="mt-6">{children}</div>
        </div>
        {footer && <div className="mt-5 text-center text-sm text-muted">{footer}</div>}
        {portal === "admin" && <p className="mt-6 text-center text-xs text-muted">Área restringida · Todo acceso queda registrado</p>}
      </div>
    </main>
  );
}
