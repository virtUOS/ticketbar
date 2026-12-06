// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** "ticketBAR" with the accent colour on BAR (no whitespace: accessible name stays "ticketBAR"). */
export function Logo() {
  return (
    <span>
      ticket<span className="text-brand-600 dark:text-brand-400">BAR</span>
    </span>
  );
}
