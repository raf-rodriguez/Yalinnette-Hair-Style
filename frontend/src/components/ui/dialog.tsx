"use client";
import * as D from "@radix-ui/react-dialog";
import { X } from "lucide-react";
import * as React from "react";

export function Dialog({ open, onOpenChange, title, description, children, wide }: {
  open: boolean; onOpenChange: (v: boolean) => void; title: string; description?: string; children: React.ReactNode; wide?: boolean;
}) {
  return (
    <D.Root open={open} onOpenChange={onOpenChange}>
      <D.Portal>
        <D.Overlay className="fixed inset-0 z-50 bg-dark/40 backdrop-blur-[1px] data-[state=open]:animate-fade-in" />
        {/* Side panel: every dialog slides in from the right edge. */}
        <D.Content className={`fixed inset-y-0 right-0 z-50 h-dvh w-full ${wide ? "sm:max-w-2xl" : "sm:max-w-md"} overflow-y-auto border-l border-border bg-surface p-6 shadow-xl data-[state=open]:animate-sheet-in`}>
          <div className="mb-6 flex items-start justify-between gap-4 border-b border-border pb-4">
            <div>
              <D.Title className="text-xl text-brown">{title}</D.Title>
              {description ? <D.Description className="mt-1 text-sm text-muted">{description}</D.Description> : <D.Description className="sr-only">{title}</D.Description>}
            </div>
            <D.Close className="rounded-md p-1 text-muted hover:bg-champagne" aria-label="Cerrar"><X className="size-5" /></D.Close>
          </div>
          {children}
        </D.Content>
      </D.Portal>
    </D.Root>
  );
}
