// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { useEffect, useRef, type ReactNode } from "react";
import { useT } from "../layout";

/** Small confirmation dialog on a native `<dialog>` (modal: focus is trapped,
 *  Escape closes). Initial focus is on the safe choice; the caller restores
 *  focus to its trigger in `onClose`. Rendered only while open. */
export function ConfirmDialog({
  title,
  children,
  confirmLabel,
  safeLabel,
  busy,
  onConfirm,
  onClose,
}: {
  title: string;
  children: ReactNode;
  confirmLabel: string;
  /** The harmless choice ("Do not cancel"); gets the initial focus. */
  safeLabel: string;
  busy: boolean;
  onConfirm: () => void;
  onClose: () => void;
}) {
  const t = useT();
  const dialog = useRef<HTMLDialogElement>(null);
  const safe = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    const el = dialog.current;
    if (el && !el.open) el.showModal();
    safe.current?.focus();
  }, []);
  return (
    <dialog
      ref={dialog}
      aria-labelledby="confirm-h"
      onClose={onClose}
      onCancel={(e) => {
        if (busy) e.preventDefault();
      }}
      className="w-[min(28rem,calc(100vw-2rem))] rounded-md border border-slate-400 bg-white p-5 text-slate-900 backdrop:bg-slate-900/60 dark:border-slate-500 dark:bg-slate-900 dark:text-slate-100"
    >
      <h2 id="confirm-h" className="text-lg font-semibold">{title}</h2>
      <div className="mt-2">{children}</div>
      <div className="mt-5 flex flex-wrap gap-3">
        <button
          ref={safe}
          type="button"
          onClick={onClose}
          disabled={busy}
          className="rounded-md bg-brand-600 px-4 py-2 font-semibold text-white hover:bg-brand-700 disabled:opacity-60"
        >
          {safeLabel}
        </button>
        <button
          type="button"
          onClick={onConfirm}
          disabled={busy}
          className="rounded-md border border-red-700 px-4 py-2 font-semibold text-red-800 hover:bg-red-50 disabled:opacity-60 dark:border-red-400 dark:text-red-200 dark:hover:bg-red-950"
        >
          {busy ? t("Sending …") : confirmLabel}
        </button>
      </div>
    </dialog>
  );
}
