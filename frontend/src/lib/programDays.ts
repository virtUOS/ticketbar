// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Program items placed on days an edit of the event's days takes away. */

/** Sum of the placed items on the dates of `oldDays` that `newDays` no longer has
 *  (a moved date counts as removed: its placements are lost). */
export function removedDatesWithItems(
  oldDays: { date: string }[],
  newDays: { date: string }[],
  placedByDate: Record<string, number>,
): number {
  const kept = new Set(newDays.map((d) => d.date));
  const removed = new Set(oldDays.map((d) => d.date).filter((date) => !kept.has(date)));
  let total = 0;
  for (const date of removed) total += placedByDate[date] ?? 0;
  return total;
}

/** Save-time check for an edit of the event's days: true when saving may go ahead.
 *  Only when dates are removed (or moved) are the current counts fetched from the server (the
 *  event held by the page can be stale: placements change in the Program tab) and, if items
 *  are placed on those dates, `ask` gets their number. A time-only change neither fetches nor asks. */
export async function confirmRemovedDays(
  oldDays: { date: string }[],
  newDays: { date: string }[],
  fetchCounts: () => Promise<Record<string, number>>,
  ask: (count: number) => Promise<boolean>,
): Promise<boolean> {
  const kept = new Set(newDays.map((d) => d.date));
  if (oldDays.every((d) => kept.has(d.date))) return true;
  const lost = removedDatesWithItems(oldDays, newDays, await fetchCounts());
  return lost > 0 ? ask(lost) : true;
}
