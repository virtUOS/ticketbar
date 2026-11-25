// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { useEffect, useRef } from "react";
import { scrollParentTo } from "../embed";
import { useT } from "../layout";
import { resultMessage, type RegisterResult } from "../lib/form";

/** Replaces the form after a successful registration; takes the focus. */
export function ResultPanel({ result, embed }: { result: RegisterResult; embed: boolean }) {
  const t = useT();
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    el.focus();
    if (embed) scrollParentTo(el.getBoundingClientRect().top + window.scrollY);
  }, [embed]);
  const message = resultMessage(result.status, result.email_verification_required);
  return (
    <div
      ref={ref}
      tabIndex={-1}
      role="status"
      className="mt-6 rounded-md border border-green-700 bg-green-50 p-4 text-green-900 dark:border-green-500 dark:bg-green-950 dark:text-green-100"
    >
      <h2 className="text-lg font-semibold">{t(message.title)}</h2>
      <p className="mt-1">{t(message.body)}</p>
    </div>
  );
}
