// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Short confirmation message (e.g. "Link copied."): `useToast()` holds the
 *  text and clears it after a moment, `<Toast>` shows it in a live region. */
import { useEffect, useState } from "react";

export const TOAST_MS = 2500;

export function useToast(): [string, (message: string) => void] {
  const [message, setMessage] = useState("");
  useEffect(() => {
    if (!message) return;
    const timer = window.setTimeout(() => setMessage(""), TOAST_MS);
    return () => window.clearTimeout(timer);
  }, [message]);
  return [message, setMessage];
}

export function Toast({ message }: { message: string }) {
  return (
    <div aria-live="polite" className="pointer-events-none fixed bottom-4 left-1/2 z-50 -translate-x-1/2">
      {message && (
        <p className="rounded-full bg-slate-900 px-4 py-2 text-sm text-white shadow-lg dark:bg-slate-100 dark:text-slate-900">
          {message}
        </p>
      )}
    </div>
  );
}
