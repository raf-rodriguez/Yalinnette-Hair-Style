import Link from "next/link";

import { Logo } from "@/components/layout/app-shell";

export default function LegalLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="min-h-screen bg-cream">
      <header className="border-b border-border bg-surface"><div className="mx-auto flex h-16 max-w-3xl items-center px-4"><Link href="/products"><Logo portal="customer" /></Link></div></header>
      <main id="main" className="mx-auto max-w-3xl px-4 py-10">
        <div role="note" className="mb-6 rounded-lg border border-amber-300 bg-amber-50 px-4 py-3 text-sm text-amber-900">
          Borrador: pendiente de revisión legal por la dueña del negocio antes de producción. No constituye asesoría legal.
        </div>
        <article className="space-y-4 text-sm leading-relaxed text-dark [&_h1]:text-4xl [&_h1]:text-brown [&_h2]:mt-6 [&_h2]:text-2xl [&_h2]:text-brown">{children}</article>
        <nav className="mt-10 flex flex-wrap gap-4 border-t border-border pt-6 text-sm text-goldink" aria-label="Legal">
          <Link href="/terms">Términos</Link><Link href="/privacy">Privacidad</Link><Link href="/returns">Devoluciones</Link><Link href="/shipping">Envío</Link><Link href="/cookies">Cookies</Link><Link href="/contact">Contacto</Link>
        </nav>
      </main>
    </div>
  );
}
