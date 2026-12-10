import Link from "next/link";

export default function NotFound() {
  return (
    <main className="flex min-h-screen flex-col items-center justify-center gap-4 p-6 text-center">
      <span className="flex size-14 items-center justify-center rounded-full bg-brown font-display text-3xl text-champagne">Y</span>
      <h1 className="text-4xl text-brown">Página no encontrada</h1>
      <p className="text-muted">La página que buscas no existe o se movió.</p>
      <Link href="/products" className="rounded-lg bg-brown px-5 py-2.5 text-sm text-white">Ver productos</Link>
    </main>
  );
}
