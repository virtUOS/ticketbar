// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Ignores calls while a previous run is still pending (double click / Enter
 *  twice before the disabled state has rendered). The guard is released when
 *  the run settles, also on error. */
export function createSubmitGuard() {
  let pending = false;
  return {
    get pending() {
      return pending;
    },
    /** Runs `fn` unless a run is pending; resolves to `ran: false` when ignored. */
    async run<T>(fn: () => Promise<T>): Promise<{ ran: true; value: T } | { ran: false }> {
      if (pending) return { ran: false };
      pending = true;
      try {
        return { ran: true, value: await fn() };
      } finally {
        pending = false;
      }
    },
  };
}
