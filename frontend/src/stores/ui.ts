"use client";
import { create } from "zustand";
import { persist } from "zustand/middleware";

/** UI preferences only (never credentials): sidebar state is persisted. */
export const useUi = create<{ collapsed: boolean; toggle: () => void; mobileOpen: boolean; setMobile: (v: boolean) => void }>()(
  persist(
    (set) => ({
      collapsed: false,
      toggle: () => set((s) => ({ collapsed: !s.collapsed })),
      mobileOpen: false,
      setMobile: (v) => set({ mobileOpen: v }),
    }),
    { name: "yb-ui", partialize: (s) => ({ collapsed: s.collapsed }) },
  ),
);

type Toast = { id: number; kind: "success" | "error" | "info"; message: string };
export const useToasts = create<{ toasts: Toast[]; push: (kind: Toast["kind"], message: string) => void; dismiss: (id: number) => void }>((set) => ({
  toasts: [],
  push(kind, message) {
    const id = Date.now() + Math.random();
    set((s) => ({ toasts: [...s.toasts, { id, kind, message }] }));
    setTimeout(() => set((s) => ({ toasts: s.toasts.filter((t) => t.id !== id) })), 5000);
  },
  dismiss: (id) => set((s) => ({ toasts: s.toasts.filter((t) => t.id !== id) })),
}));

export const toast = {
  success: (m: string) => useToasts.getState().push("success", m),
  error: (m: string) => useToasts.getState().push("error", m),
  info: (m: string) => useToasts.getState().push("info", m),
};
