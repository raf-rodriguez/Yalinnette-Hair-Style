"use client";
import { BarChart3, Boxes, ClipboardList, FileClock, LayoutDashboard, Package, Receipt, Settings, ShieldCheck, ShoppingBag, UserCog, UserRound, Users, Wallet } from "lucide-react";
import { usePathname, useRouter } from "next/navigation";
import { useEffect } from "react";

import { AppShell, type MenuLink, type NavItem } from "@/components/layout/app-shell";
import { Skeleton } from "@/components/ui/misc";
import { useSession } from "@/stores/session";

const NAV: NavItem[] = [
  { href: "/admin/dashboard", label: "Panel principal", icon: LayoutDashboard },
  { href: "/admin/products", label: "Productos", icon: Package },
  { href: "/admin/orders", label: "Órdenes", icon: ShoppingBag },
  { href: "/admin/inventory", label: "Inventario", icon: Boxes },
  { href: "/admin/inventory/movements", label: "Movimientos de inventario", icon: ClipboardList },
  { href: "/admin/reports", label: "Reportes", icon: BarChart3 },
  { href: "/admin/expenses", label: "Gastos", icon: Wallet },
  { href: "/admin/customers", label: "Clientas", icon: Users },
  { href: "/admin/requests", label: "Solicitudes de productos", icon: Receipt },
  { href: "/admin/audit", label: "Auditoría", icon: FileClock, superOnly: true },
];
const MENU: MenuLink[] = [
  { href: "/admin/profile", label: "Perfil", icon: UserRound },
  { href: "/admin/settings/security", label: "Seguridad y MFA", icon: ShieldCheck },
  { href: "/admin/settings", label: "Configuración de la tienda", icon: Settings },
  { href: "/admin/settings/users", label: "Usuarios y permisos", icon: UserCog, superOnly: true },
];
const LABELS: Record<string, string> = {
  dashboard: "Panel principal", orders: "Órdenes", products: "Productos", categories: "Categorías", inventory: "Inventario", movements: "Movimientos",
  requests: "Solicitudes de productos", customers: "Clientas", expenses: "Gastos", reports: "Reportes", settings: "Configuración", users: "Usuarios y permisos",
  security: "Seguridad", audit: "Auditoría", profile: "Perfil",
};

export default function AdminLayout({ children }: { children: React.ReactNode }) {
  const { user, status, load } = useSession();
  const router = useRouter();
  const pathname = usePathname();
  const staff = user && (user.role === "ADMIN" || user.role === "SUPER_ADMIN");
  const needsMfa = !!staff && !user.mfa_enabled;
  const onSecurity = pathname.startsWith("/admin/settings/security");

  useEffect(() => { load(true); }, [load]);
  useEffect(() => {
    if (status !== "ready") return;
    if (!user) router.replace(`/admin/login?next=${encodeURIComponent(pathname)}`);
    else if (!staff) router.replace("/dashboard");
    else if (needsMfa && !onSecurity) router.replace("/admin/settings/security?enrol=1");
  }, [status, user, staff, needsMfa, onSecurity, pathname, router]);

  const ready = status === "ready" && staff && (!needsMfa || onSecurity);
  return (
    <AppShell portal="admin" nav={needsMfa ? NAV.map((n) => ({ ...n, locked: n.href !== "/admin/settings/security" })) : NAV} menu={MENU} labels={LABELS}>
      {ready ? children : <div className="space-y-4" aria-busy="true"><Skeleton className="h-9 w-64" /><Skeleton className="h-64" /></div>}
    </AppShell>
  );
}
