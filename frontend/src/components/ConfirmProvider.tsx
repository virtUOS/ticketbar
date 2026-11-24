// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)
// Kopiert aus kalkulierBAR (frontend/src/components/ConfirmProvider.tsx), Kandidat für @basicbar/ui.

/**
 * Promise-based replacement for window.confirm: `const confirm = useConfirm(); if (!(await confirm({...}))) return;`.
 * Mounted once in main.tsx; renders the in-page Dialog. Concurrent requests are queued, one dialog at a time.
 */
import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { useLocation } from "react-router-dom";
import { answerEntry, cancelAll, enqueue, shared, type QueueEntry } from "../confirmQueue";
import { Dialog } from "./Dialog";
import { Button } from "./ui";

export type ConfirmOptions = {
  title: string;
  body?: ReactNode;
  confirmLabel?: string;
  cancelLabel?: string;
  /** Red confirm button; focus starts on Cancel. */
  destructive?: boolean;
};
type Pending = ConfirmOptions & QueueEntry;
type Confirm = (options: ConfirmOptions) => Promise<boolean>;

const ConfirmContext = createContext<Confirm | null>(null);

export function useConfirm(): Confirm {
  const confirm = useContext(ConfirmContext);
  if (!confirm) throw new Error("useConfirm needs a ConfirmProvider");
  return confirm;
}

export function ConfirmProvider({ children }: { children: ReactNode }) {
  const [queue, setQueue] = useState<Pending[]>([]);
  const nextId = useRef(0);
  const { pathname } = useLocation();
  const pending = useRef(new Map<string, Promise<boolean>>());
  const confirm = useCallback<Confirm>((options) => {
    const create = () => new Promise<boolean>((resolve) => setQueue((q) => enqueue(q, { ...options, id: nextId.current++, resolve })));
    // Same title and (string) body as an open or queued request: reuse it. Non-string bodies are never merged.
    if (options.body != null && typeof options.body !== "string") return create();
    return shared(pending.current, `${options.title}\u0000${options.body ?? ""}`, create);
  }, []);
  // A question about the page you just left is void: answer it as cancelled.
  useEffect(() => () => setQueue((q) => (q.length ? cancelAll(q) : q)), [pathname]);
  const current = queue[0];
  return (
    <ConfirmContext.Provider value={confirm}>
      {children}
      {current && <ConfirmDialog key={current.id} {...current} onAnswer={(ok) => setQueue((q) => answerEntry(q, current.id, ok))} />}
    </ConfirmContext.Provider>
  );
}

function ConfirmDialog({ title, body, confirmLabel, cancelLabel, destructive, onAnswer }: ConfirmOptions & { onAnswer: (ok: boolean) => void }) {
  const { t } = useTranslation();
  const cancel = useRef<HTMLButtonElement>(null);
  // Runs after Dialog's own focus effect: every question starts on Cancel, so a held or double Enter on the
  // triggering button cannot confirm by accident. Colour (destructive) is independent of focus.
  useEffect(() => { cancel.current?.focus(); }, []);
  // A held key repeats keydown; it must not activate a button.
  const noRepeat = (e: React.KeyboardEvent) => { if (e.repeat) e.preventDefault(); };
  return (
    <Dialog title={title} onClose={() => onAnswer(false)}>
      {body != null && body !== "" && <div className="mb-4 text-sm">{body}</div>}
      <div className="flex flex-wrap justify-end gap-2" onKeyDown={noRepeat}>
        <Button ref={cancel} onClick={() => onAnswer(false)}>{cancelLabel ?? t("Cancel")}</Button>
        <Button variant={destructive ? "destructive" : "primary"} onClick={() => onAnswer(true)}>
          {confirmLabel ?? t("Confirm")}
        </Button>
      </div>
    </Dialog>
  );
}
