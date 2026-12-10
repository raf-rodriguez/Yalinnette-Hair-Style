"use client";
import { X } from "lucide-react";

import { cn } from "@/lib/utils";
import { useToasts } from "@/stores/ui";

export function Toaster() {
  const { toasts, dismiss } = useToasts();
  return (
    <div aria-live="polite" className="pointer-events-none fixed bottom-4 right-4 z-[60] flex w-full max-w-sm flex-col gap-2">
      {toasts.map((t) => (
        <div key={t.id} role={t.kind === "error" ? "alert" : "status"}
          className={cn("pointer-events-auto flex items-start gap-3 rounded-lg border bg-surface px-4 py-3 text-sm shadow-lg",
            t.kind === "error" ? "border-danger/40 text-danger" : t.kind === "success" ? "border-success/40 text-success" : "border-border text-dark")}>
          <p className="flex-1">{t.message}</p>
          <button onClick={() => dismiss(t.id)} aria-label="Cerrar notificación" className="text-muted hover:text-dark"><X className="size-4" /></button>
        </div>
      ))}
    </div>
  );
}
