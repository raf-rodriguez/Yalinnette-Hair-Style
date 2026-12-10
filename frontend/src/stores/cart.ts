"use client";
import { create } from "zustand";

import { api } from "@/lib/api";
import type { Cart } from "@/types";

type CartState = {
  cart: Cart | null;
  count: number;
  refresh: () => Promise<void>;
  setCart: (c: Cart) => void;
  add: (productId: string, quantity: number) => Promise<Cart>;
  clearLocal: () => void;
};

/** Mirrors the server-side cart (persisted per account in PostgreSQL). Prices always come from the API. */
export const useCart = create<CartState>((set) => ({
  cart: null,
  count: 0,
  async refresh() {
    const cart = await api<Cart>("/cart/");
    set({ cart, count: cart.item_count });
  },
  setCart: (cart) => set({ cart, count: cart.item_count }),
  async add(productId, quantity) {
    const cart = await api<Cart>("/cart/items/", { method: "POST", body: { product_id: productId, quantity } });
    set({ cart, count: cart.item_count });
    return cart;
  },
  clearLocal: () => set({ cart: null, count: 0 }),
}));
