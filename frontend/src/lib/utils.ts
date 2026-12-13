import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

const usd = new Intl.NumberFormat("es-PR", { style: "currency", currency: "USD" });
/** Money arrives from the API as decimal strings; formatting only — never used for calculations. */
export function money(value: string | number | null | undefined): string {
  if (value === null || value === undefined || value === "") return "—";
  return usd.format(Number(value));
}

const PR_TZ = "America/Puerto_Rico";
export function dateTime(value: string | null | undefined): string {
  if (!value) return "—";
  return new Intl.DateTimeFormat("es-PR", { timeZone: PR_TZ, dateStyle: "medium", timeStyle: "short" }).format(new Date(value));
}
/** Today's calendar date in Puerto Rico as YYYY-MM-DD (never the UTC date). */
export function businessToday(): string {
  return new Intl.DateTimeFormat("en-CA", { timeZone: PR_TZ, year: "numeric", month: "2-digit", day: "2-digit" }).format(new Date());
}
export function dateOnly(value: string | null | undefined): string {
  if (!value) return "—";
  return new Intl.DateTimeFormat("es-PR", { timeZone: PR_TZ, dateStyle: "medium" }).format(new Date(value));
}

/** Spanish (Puerto Rico) labels for the codes the API returns. */
const LABELS_ES: Record<string, string> = {
  "gross_sales": "Ventas brutas",
  "net_sales": "Ventas netas",
  "revenue": "Ingresos",
  "gross_profit": "Ganancia bruta",
  "gross_margin_percent": "Margen bruto %",
  "operating_expenses": "Gastos operacionales",
  "processing_fees": "Comisiones",
  "operating_result": "Resultado operacional",
  "tax_collected": "IVU cobrado",
  "orders": "Órdenes",
  "units_sold": "Unidades vendidas",
  "refunds_total": "Total reembolsado",
  "refund_count": "Cantidad de reembolsos",
  "refunds": "Reembolsos (sin IVU)",
  "discounts": "Descuentos",
  "cogs": "Costo de ventas",
  "average_order_value": "Promedio por orden",
  "customers_new": "Clientas nuevas",
  "customers_total": "Clientas",
  "products_active": "Productos activos",
  "products_low_stock": "Quedan pocos",
  "products_out_of_stock": "Agotados",
  "pending_requests": "Solicitudes pendientes",
  "orders_needing_attention": "Órdenes que requieren atención",
  "inventory_value": "Valor del inventario",
  "pending": "Pendiente",
  "pending_payment": "Pago pendiente",
  "processing": "En proceso",
  "paid": "Pagada",
  "failed": "Fallido",
  "cancelled": "Cancelada",
  "canceled": "Cancelada",
  "refunded": "Reembolsada",
  "partially_refunded": "Reembolso parcial",
  "unfulfilled": "Sin preparar",
  "ready_for_pickup": "Lista para recoger",
  "shipped": "Enviada",
  "delivered": "Entregada",
  "succeeded": "Completado",
  "draft": "Borrador",
  "published": "Publicado",
  "blocked": "Bloqueado",
  "archived": "Archivado",
  "available": "Disponible",
  "notified": "Notificada",
  "closed": "Cerrada",
  "pickup": "Recogido en la tienda",
  "shipping": "Envío",
  "postal": "Postal",
  "physical": "Física",
  "payment_status": "Pago",
  "fulfillment_status": "Entrega",
  "payment": "Pago",
  "fulfillment": "Entrega",
  "purchase_in": "Compra",
  "sale_out": "Venta",
  "sale_in_person": "Venta en persona",
  "return_in": "Devolución",
  "damage_out": "Daño",
  "loss_out": "Pérdida",
  "adjustment": "Ajuste",
  "reservation": "Reserva",
  "reservation_release": "Reserva liberada",
  "release": "Reserva liberada",
  "password": "Contraseña",
  "passkey": "Llave de acceso",
  "totp": "App de autenticación",
  "webauthn": "Llave de seguridad",
  "recovery_code": "Código de recuperación",
  "success": "Exitoso",
  "failure": "Falló",
  "denied": "Denegado",
  "login": "Inicio de sesión",
  "logout": "Cierre de sesión",
  "login failed": "Inicio de sesión fallido",
  "login denied": "Inicio de sesión denegado",
  "system": "Sistema",
  "active": "Activa",
  "customer": "Clienta",
  "low_stock": "Quedan pocos",
  "out_of_stock": "Agotado",
  "inactive": "Inactiva",
  "admin": "Admin",
};

export function titleCase(s: string): string {
  return LABELS_ES[s.toLowerCase()] ?? s.replace(/_/g, " ").replace(/^\w/, (c) => c.toUpperCase());
}

export function qs(params: Record<string, string | number | undefined | null>): string {
  const p = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) if (v !== undefined && v !== null && v !== "") p.set(k, String(v));
  const s = p.toString();
  return s ? `?${s}` : "";
}
