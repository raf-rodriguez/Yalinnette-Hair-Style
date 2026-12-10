import { Badge } from "@/components/ui/misc";
import { titleCase } from "@/lib/utils";

const tones: Record<string, "success" | "danger" | "warning" | "muted" | "neutral" | "gold"> = {
  paid: "success", delivered: "success", ready_for_pickup: "gold", shipped: "gold", processing: "warning", pending: "warning",
  pending_payment: "warning", failed: "danger", cancelled: "muted", refunded: "muted", partially_refunded: "warning", unfulfilled: "neutral",
};
export function StatusBadge({ status }: { status: string }) {
  return <Badge tone={tones[status] ?? "neutral"}>{titleCase(status)}</Badge>;
}
