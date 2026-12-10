"use client";
import { create } from "zustand";

import { api, ApiError } from "@/lib/api";
import type { Me } from "@/types";

type SessionState = {
  user: Me | null;
  status: "idle" | "loading" | "ready";
  load: (force?: boolean) => Promise<Me | null>;
  set: (user: Me | null) => void;
  logout: () => Promise<void>;
};

export const useSession = create<SessionState>((set, get) => ({
  user: null,
  status: "idle",
  async load(force = false) {
    if (!force && get().status === "ready") return get().user;
    set({ status: "loading" });
    try {
      const me = await api<Me>("/auth/me/");
      set({ user: me, status: "ready" });
      return me;
    } catch (e) {
      if (!(e instanceof ApiError)) console.error(e);
      set({ user: null, status: "ready" });
      return null;
    }
  },
  set: (user) => set({ user, status: "ready" }),
  async logout() {
    await api("/auth/logout/", { method: "POST" }).catch(() => undefined);
    set({ user: null, status: "ready" });
  },
}));
