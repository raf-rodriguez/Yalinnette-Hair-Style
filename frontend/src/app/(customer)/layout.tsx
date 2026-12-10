"use client";
import { CreditCard, Heart, Home, Package, Settings, Sparkles, UserRound } from "lucide-react";
import { usePathname, useRouter } from "next/navigation";
import { useEffect } from "react";

import { AppShell, type MenuLink, type NavItem } from "@/components/layout/app-shell";
import { Skeleton } from "@/components/ui/misc";
import { useCart } from "@/stores/cart";
import { useSession } from "@/stores/session";

const NAV: NavItem[] = [
  { href: "/dashboard", label: "Inicio", icon: Home },
  { href: "/products", label: "Productos", icon: Sparkles },
  { href: "/orders", label: "Mis órdenes", icon: Package },
  { href: "/requests", label: "Solicitudes de productos", icon: Heart },
];
const MENU: MenuLink[] = [
  { href: "/profile", label: "Perfil", icon: UserRound },
  { href: "/settings", label: "Configuración", icon: Settings },
  { href: "/settings/payment-methods", label: "Métodos de pago", icon: CreditCard },
];
const LABELS: Record<string, string> = {
  dashboard: "Inicio", products: "Productos", cart: "Carrito", checkout: "Pagar", orders: "Órdenes", profile: "Perfil",
  settings: "Configuración", security: "Seguridad", "payment-methods": "Métodos de pago", addresses: "Direcciones", requests: "Solicitudes de productos",
};
const PUBLIC = [/^\/products(\/|$)/];

export default function CustomerLayout({ children }: { children: React.ReactNode }) {
  const { user, status, load } = useSession();
  const refreshCart = useCart((s) => s.refresh);
  const pathname = usePathname();
  const router = useRouter();
  const isPublic = PUBLIC.some((r) => r.test(pathname));

  useEffect(() => { load(); }, [load]);
  useEffect(() => {
    if (status !== "ready") return;
    if (user && user.role !== "CUSTOMER") { router.replace("/admin/dashboard"); return; }
    if (!user && !isPublic) router.replace(`/login?next=${encodeURIComponent(pathname)}`);
    if (user) refreshCart().catch(() => undefined);
  }, [status, user, isPublic, pathname, router, refreshCart]);

  const ready = status === "ready" && (user?.role === "CUSTOMER" || (!user && isPublic));
  return (
    <AppShell portal="customer" nav={NAV} menu={MENU} labels={LABELS}>
      {ready ? children : (
        <div className="space-y-4" aria-busy="true" aria-label="Cargando"><Skeleton className="h-9 w-64" /><Skeleton className="h-40 w-full" /><Skeleton className="h-40 w-full" /></div>
      )}
    </AppShell>
  );
}
