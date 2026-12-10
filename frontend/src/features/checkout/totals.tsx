import { money } from "@/lib/utils";
import type { CartSummary } from "@/types";

export function CartTotals({ summary, estimate }: { summary: Pick<CartSummary, "subtotal" | "discount_total" | "shipping_total" | "tax_total" | "tax_rate_percent" | "total"> & { delivery_method?: string }; estimate?: boolean }) {
  const row = (label: string, value: string, strong = false) => (
    <div className={strong ? "flex justify-between border-t border-border pt-3 text-base font-semibold text-dark" : "flex justify-between text-sm text-dark/90"}>
      <dt>{label}</dt><dd className="tabular-nums">{value}</dd>
    </div>
  );
  return (
    <dl className="space-y-2">
      {row("Subtotal", money(summary.subtotal))}
      {Number(summary.discount_total) > 0 && row("Descuentos", `−${money(summary.discount_total)}`)}
      {row(summary.delivery_method === "shipping" ? "Envío" : "Recogido", Number(summary.shipping_total) > 0 ? money(summary.shipping_total) : "Gratis")}
      {row(`IVU (${Number(summary.tax_rate_percent)}%)`, money(summary.tax_total))}
      {row(estimate ? "Total estimado" : "Total", money(summary.total), true)}
    </dl>
  );
}
