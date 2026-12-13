"use client";
import * as DM from "@radix-ui/react-dropdown-menu";
import * as Tip from "@radix-ui/react-tooltip";
import { Bell, ChevronRight, Lock, LogOut, Menu, PanelLeftClose, PanelLeftOpen, ShoppingBag, UserRound, X, type LucideIcon } from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import * as React from "react";

import { useIsClient } from "@/lib/hooks";
import { cn } from "@/lib/utils";
import { useCart } from "@/stores/cart";
import { useSession } from "@/stores/session";
import { useUi } from "@/stores/ui";

export type NavItem = { href: string; label: string; icon: LucideIcon; superOnly?: boolean; group?: "main" | "account"; locked?: boolean };
export type MenuLink = { href: string; label: string; icon: LucideIcon; superOnly?: boolean };

export function Logo({ portal, compact }: { portal: "customer" | "admin"; compact?: boolean }) {
  return (
    <span className="flex items-center gap-2.5">
      <span aria-hidden className="flex size-9 shrink-0 items-center justify-center rounded-full bg-brown font-display text-xl text-champagne">Y</span>
      {!compact && (
        <span className="leading-tight">
          <span className="block font-display text-lg text-brown">Yalinnette Beauty</span>
          <span className="block text-[10px] uppercase tracking-[0.18em] text-goldink">{portal === "admin" ? "Admin" : "Your Beauty. Your Essence."}</span>
        </span>
      )}
    </span>
  );
}

function SidebarLink({ item, active, collapsed, onNavigate }: { item: NavItem; active: boolean; collapsed: boolean; onNavigate?: () => void }) {
  const tip = item.locked ? `${item.label}: activa MFA para desbloquear` : item.label;
  const link = item.locked ? (
    <span aria-disabled="true" title={collapsed ? undefined : "Activa MFA para desbloquear"}
      className={cn("relative flex shrink-0 cursor-not-allowed items-center gap-3 rounded-lg px-3 py-2 [@media(max-height:760px)]:py-1.5 text-sm text-muted", collapsed && "justify-center px-0")}>
      <item.icon className="size-5 shrink-0 opacity-60" aria-hidden />
      <span className={cn("flex-1", collapsed && "sr-only")}>{item.label}<span className="sr-only"> (bloqueado hasta activar MFA)</span></span>
      {!collapsed && <Lock className="size-3.5 shrink-0" aria-hidden />}
    </span>
  ) : (
    <Link href={item.href} onClick={onNavigate} aria-current={active ? "page" : undefined}
      className={cn("group relative flex shrink-0 items-center gap-3 rounded-lg px-3 py-2 [@media(max-height:760px)]:py-1.5 text-sm transition-colors",
        active ? "bg-brown text-white" : "text-dark hover:bg-champagne", collapsed && "justify-center px-0")}>
      <item.icon className={cn("size-5 shrink-0", active ? "text-champagne" : "text-goldink")} aria-hidden />
      <span className={cn(collapsed && "sr-only")}>{item.label}</span>
    </Link>
  );
  if (!collapsed) return link;
  return (
    <Tip.Root delayDuration={150}>
      <Tip.Trigger asChild>{link}</Tip.Trigger>
      <Tip.Portal><Tip.Content side="right" sideOffset={8} className="z-50 rounded-md bg-dark px-2 py-1 text-xs text-white">{tip}</Tip.Content></Tip.Portal>
    </Tip.Root>
  );
}

function Breadcrumbs({ labels, rootLabel, rootHref }: { labels: Record<string, string>; rootLabel: string; rootHref: string }) {
  const pathname = usePathname();
  const parts = pathname.split("/").filter(Boolean).filter((p, i) => !(i === 0 && p === "admin"));
  const prefix = pathname.startsWith("/admin") ? "/admin" : "";
  const crumbs = parts.map((p, i) => ({
    href: `${prefix}/${parts.slice(0, i + 1).join("/")}`,
    label: labels[p] ?? (p.length > 20 || /^[0-9a-f-]{8,}$/.test(p) ? "Detalles" : decodeURIComponent(p).replace(/-/g, " ").replace(/\b\w/g, (c) => c.toUpperCase())),
  }));
  return (
    <nav aria-label="Ruta de navegación" className="border-b border-border bg-surface/70 px-4 py-2 text-sm sm:px-6">
      <ol className="flex flex-wrap items-center gap-1 text-muted">
        <li><Link href={rootHref} className="hover:text-brown">{rootLabel}</Link></li>
        {crumbs.map((c, i) => (
          <li key={c.href} className="flex items-center gap-1">
            <ChevronRight className="size-3.5" aria-hidden />
            {i === crumbs.length - 1 ? <span aria-current="page" className="font-medium text-brown">{c.label}</span> : <Link href={c.href} className="hover:text-brown">{c.label}</Link>}
          </li>
        ))}
      </ol>
    </nav>
  );
}

export function AppShell({ portal, nav, menu, labels, children }: {
  portal: "customer" | "admin"; nav: NavItem[]; menu: MenuLink[]; labels: Record<string, string>; children: React.ReactNode;
}) {
  const pathname = usePathname();
  const router = useRouter();
  const { collapsed, toggle, mobileOpen, setMobile } = useUi();
  const { user, logout } = useSession();
  const count = useCart((s) => s.count);
  const hydrated = useIsClient();
  const isCollapsed = hydrated && collapsed;
  const items = nav.filter((n) => !n.superOnly || user?.role === "SUPER_ADMIN");
  // The most specific matching entry is the active one (e.g. /admin/settings/users beats /admin/settings).
  const activeHref = items.map((n) => n.href)
    .filter((h) => pathname === h || (h !== "/admin/dashboard" && h !== "/dashboard" && pathname.startsWith(h + "/")))
    .sort((a, b) => b.length - a.length)[0];
  const isActive = (href: string) => href === activeHref;

  React.useEffect(() => setMobile(false), [pathname, setMobile]);

  async function signOut() {
    await logout();
    useCart.getState().clearLocal();
    router.replace(portal === "admin" ? "/admin/login" : "/login");
  }

  const sidebar = (mobile: boolean) => {
    const collapsedNow = !mobile && isCollapsed;
    const nav = (n: NavItem) => (
      <SidebarLink key={n.href} item={n} active={isActive(n.href)} collapsed={collapsedNow} onNavigate={mobile ? () => setMobile(false) : undefined} />
    );
    const main = items.filter((n) => n.group !== "account");
    const account = items.filter((n) => n.group === "account");
    return (
      <nav aria-label={portal === "admin" ? "Administración" : "Principal"} className="flex flex-col gap-0.5 px-3 py-2">
        {main.map(nav)}
        {/* The admin portal has no account section: those pages and sign-out live in the top-right menu. */}
        {account.length > 0 && (
          <>
            <hr className="my-1.5 border-border" />
            {account.map(nav)}
            <button type="button" onClick={signOut}
              className={cn("relative flex shrink-0 items-center gap-3 rounded-lg px-3 py-2 [@media(max-height:760px)]:py-1.5 text-left text-sm text-danger hover:bg-champagne", collapsedNow && "justify-center px-0")}>
              <LogOut className="size-5 shrink-0" aria-hidden /><span className={cn(collapsedNow && "sr-only")}>Cerrar sesión</span>
            </button>
          </>
        )}
      </nav>
    );
  };

  return (
    <Tip.Provider>
      <a href="#main" className="sr-only focus:not-sr-only focus:fixed focus:left-2 focus:top-2 focus:z-[70] focus:rounded focus:bg-brown focus:px-3 focus:py-2 focus:text-white">Saltar al contenido</a>
      <div className="flex min-h-screen">
        <aside className={cn("sticky top-0 hidden h-dvh shrink-0 flex-col border-r border-border bg-surface transition-[width] duration-200 lg:flex", isCollapsed ? "w-[72px]" : "w-64")}>
          <div className={cn("flex h-16 shrink-0 items-center border-b border-border px-4", isCollapsed && "justify-center px-0")}>
            <Link href={portal === "admin" ? "/admin/dashboard" : "/dashboard"} aria-label={isCollapsed ? "Inicio de Yalinnette Beauty" : undefined}><Logo portal={portal} compact={isCollapsed} /></Link>
          </div>
          <div className="relative min-h-0 flex-1 overflow-y-auto overscroll-contain [scrollbar-width:thin]">{sidebar(false)}</div>
        </aside>

        {mobileOpen && (
          <div className="fixed inset-0 z-50 lg:hidden" role="dialog" aria-modal="true" aria-label="Menú de navegación">
            <div className="absolute inset-0 bg-dark/40" onClick={() => setMobile(false)} />
            <aside className="absolute inset-y-0 left-0 w-72 overflow-y-auto bg-surface shadow-xl">
              <div className="flex h-16 items-center justify-between border-b border-border px-4">
                <Logo portal={portal} />
                <button onClick={() => setMobile(false)} aria-label="Cerrar menú" className="rounded-md p-1 hover:bg-champagne"><X className="size-5" /></button>
              </div>
              {sidebar(true)}
            </aside>
          </div>
        )}

        <div className="flex min-w-0 flex-1 flex-col">
          <header className="sticky top-0 z-40 flex h-16 items-center gap-2 border-b border-border bg-surface/95 px-3 backdrop-blur sm:px-5">
            <button onClick={() => setMobile(true)} className="rounded-lg p-2 text-brown hover:bg-champagne lg:hidden" aria-label="Abrir menú"><Menu className="size-5" /></button>
            <button onClick={toggle} className="hidden rounded-lg p-2 text-brown hover:bg-champagne lg:inline-flex" aria-label={isCollapsed ? "Expandir menú lateral" : "Contraer menú lateral"} aria-expanded={!isCollapsed}>
              {isCollapsed ? <PanelLeftOpen className="size-5" /> : <PanelLeftClose className="size-5" />}
            </button>
            <span className="lg:hidden"><Logo portal={portal} compact /></span>
            <span className="ml-1 hidden rounded-full bg-champagne px-3 py-1 text-xs font-medium text-brown sm:inline">
              {portal === "admin" ? "Yalinnette Beauty Admin" : "Yalinnette Beauty"}
            </span>
            <div className="ml-auto flex items-center gap-1">
              {portal === "customer" && user && (
                <>
                  <Link href="/orders" className="rounded-lg p-2 text-brown hover:bg-champagne" aria-label="Mis órdenes"><ShoppingBag className="size-5" /></Link>
                  <Link href="/cart" className="relative rounded-lg p-2 text-brown hover:bg-champagne" aria-label={`Carrito, ${count} artículo${count === 1 ? "" : "s"}`}>
                    <svg viewBox="0 0 24 24" className="size-5" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden><path d="M3 4h2l2.4 11.2a2 2 0 0 0 2 1.6h7.7a2 2 0 0 0 2-1.5L21 8H6" /><circle cx="10" cy="20" r="1.3" /><circle cx="17" cy="20" r="1.3" /></svg>
                    {count > 0 && <span className="absolute -right-0.5 -top-0.5 flex min-w-5 items-center justify-center rounded-full bg-brown px-1 text-[11px] font-semibold text-white">{count > 99 ? "99+" : count}</span>}
                  </Link>
                </>
              )}
              {portal === "admin" && (
                <Link href="/admin/requests" className="rounded-lg p-2 text-brown hover:bg-champagne" aria-label="Notificaciones: solicitudes de productos"><Bell className="size-5" /></Link>
              )}
              {user ? (
                <DM.Root>
                  <DM.Trigger className="flex items-center gap-2 rounded-full p-1 pr-2 hover:bg-champagne" aria-label="Menú de la cuenta">
                    {user.avatar_url ? <span aria-hidden className="size-8 rounded-full bg-cover bg-center" style={{ backgroundImage: `url(${JSON.stringify(user.avatar_url)})` }} />
                      : <span className="flex size-8 items-center justify-center rounded-full bg-nude text-sm font-semibold text-dark">{user.first_name.charAt(0)}</span>}
                    <span className="hidden text-sm text-dark md:inline">{user.first_name}</span>
                  </DM.Trigger>
                  <DM.Portal>
                    <DM.Content align="end" sideOffset={8} className="z-50 min-w-56 rounded-xl border border-border bg-surface p-1.5 shadow-lg">
                      <div className="px-3 py-2 text-xs text-muted">{user.email}</div>
                      <DM.Separator className="my-1 h-px bg-border" />
                      {menu.filter((m) => !m.superOnly || user?.role === "SUPER_ADMIN").map((m) => (
                        <DM.Item key={m.href} asChild>
                          <Link href={m.href} className="flex items-center gap-2 rounded-md px-3 py-2 text-sm text-dark outline-none data-[highlighted]:bg-champagne">
                            <m.icon className="size-4 text-goldink" aria-hidden />{m.label}
                          </Link>
                        </DM.Item>
                      ))}
                      <DM.Separator className="my-1 h-px bg-border" />
                      <DM.Item onSelect={signOut} className="flex cursor-pointer items-center gap-2 rounded-md px-3 py-2 text-sm text-danger outline-none data-[highlighted]:bg-danger/5">
                        <LogOut className="size-4" aria-hidden />Cerrar sesión
                      </DM.Item>
                    </DM.Content>
                  </DM.Portal>
                </DM.Root>
              ) : (
                <Link href="/login" className="flex items-center gap-2 rounded-lg px-3 py-2 text-sm text-brown hover:bg-champagne"><UserRound className="size-4" />Iniciar sesión</Link>
              )}
            </div>
          </header>
          <Breadcrumbs labels={labels} rootLabel={portal === "admin" ? "Administración" : "Inicio"} rootHref={portal === "admin" ? "/admin/dashboard" : "/dashboard"} />
          <main id="main" className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-6 lg:py-8">{children}</main>
        </div>
      </div>
    </Tip.Provider>
  );
}
