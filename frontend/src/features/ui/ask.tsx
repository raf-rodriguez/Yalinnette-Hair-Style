"use client";
import { useState } from "react";
import { create } from "zustand";

import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Field, Textarea } from "@/components/ui/input";

type Options = {
  title: string;
  message: string;
  confirmLabel: string;
  danger?: boolean;
  /** Ask for a written reason before confirming. */
  input?: { label: string; required?: boolean };
};
type Pending = Options & { resolve: (value: string | null) => void };

const useAskStore = create<{ pending: Pending | null; close: (value: string | null) => void }>((set, get) => ({
  pending: null,
  close: (value) => {
    get().pending?.resolve(value);
    set({ pending: null });
  },
}));

/** Side-panel replacement for window.confirm/prompt. Resolves null when cancelled, otherwise the typed text ("" if none). */
export function ask(options: Options): Promise<string | null> {
  useAskStore.getState().pending?.resolve(null);
  return new Promise((resolve) => useAskStore.setState({ pending: { ...options, resolve } }));
}

function AskForm({ pending, close }: { pending: Pending; close: (value: string | null) => void }) {
  const [text, setText] = useState("");
  const missing = !!pending.input?.required && !text.trim();
  return (
    <form
      className="space-y-5"
      onSubmit={(e) => {
        e.preventDefault();
        if (!missing) close(text.trim());
      }}
    >
      <p className="text-sm">{pending.message}</p>
      {pending.input && (
        <Field label={pending.input.label} htmlFor="ask-text">
          <Textarea id="ask-text" rows={3} maxLength={500} required={pending.input.required} value={text} onChange={(e) => setText(e.target.value)} />
        </Field>
      )}
      <div className="flex justify-end gap-2">
        <Button type="button" variant="ghost" onClick={() => close(null)}>Cancelar</Button>
        <Button type="submit" variant={pending.danger ? "danger" : "primary"} disabled={missing}>{pending.confirmLabel}</Button>
      </div>
    </form>
  );
}

export function AskDialog() {
  const { pending, close } = useAskStore();
  return (
    <Dialog open={!!pending} onOpenChange={(o) => !o && close(null)} title={pending?.title ?? ""}>
      {pending && <AskForm pending={pending} close={close} />}
    </Dialog>
  );
}
