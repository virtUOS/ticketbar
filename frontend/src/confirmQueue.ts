// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)
// Kopiert aus kalkulierBAR (frontend/src/confirmQueue.ts), Kandidat für @basicbar/ui.

/** Pure queue logic of ConfirmProvider: one request is shown at a time, each answered exactly once. */
export type QueueEntry = { id: number; resolve: (ok: boolean) => void };

export function enqueue<T extends QueueEntry>(queue: T[], entry: T): T[] {
  return [...queue, entry];
}

/** Removes the request with this id and resolves it; a repeated or unknown id changes nothing. */
export function answerEntry<T extends QueueEntry>(queue: T[], id: number, ok: boolean): T[] {
  const entry = queue.find((e) => e.id === id);
  if (!entry) return queue;
  entry.resolve(ok);
  return queue.filter((e) => e.id !== id);
}

/** Resolves every pending request as cancelled (e.g. on a route change). */
export function cancelAll<T extends QueueEntry>(queue: T[]): T[] {
  queue.forEach((e) => e.resolve(false));
  return [];
}

/** Identical requests (same title and body) share one promise while pending, so a double-click on a delete button
 *  opens one dialog and runs the action once. `pending` is cleared when the promise settles. */
export function shared(pending: Map<string, Promise<boolean>>, key: string, create: () => Promise<boolean>): Promise<boolean> {
  const existing = pending.get(key);
  if (existing) return existing;
  const p = create().finally(() => pending.delete(key));
  pending.set(key, p);
  return p;
}
