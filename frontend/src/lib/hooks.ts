"use client";
import { browserSupportsWebAuthn } from "@simplewebauthn/browser";
import { useSyncExternalStore } from "react";

const noop = () => () => undefined;

/** true after hydration on the client, false during SSR — without setState-in-effect. */
export function useIsClient(): boolean {
  return useSyncExternalStore(noop, () => true, () => false);
}

export function useWebAuthnSupported(): boolean {
  return useSyncExternalStore(noop, () => browserSupportsWebAuthn(), () => false);
}
