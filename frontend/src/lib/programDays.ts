// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Program items placed on days an edit of the event's days takes away. */

/** Sum of the placed items on dates (keys of the fresh `placedByDate`) that `newDays` no longer
 *  has (a moved date counts as removed: its placements are lost). */
export function removedDatesWithItems(newDays: { date: string }[], placedByDate: Record<string, number>): number {
  const kept = new Set(newDays.map((d) => d.date));
  let total = 0;
  for (const [date, count] of Object.entries(placedByDate)) if (!kept.has(date)) total += count;
  return total;
}

/** Save-time check for an edit of the event's days: true when saving may go ahead.
 *  The current counts are always fetched from the server: the days and placements the page
 *  holds can be stale (placements change in the Program tab, days in another tab), so the
 *  removed dates are the fetched dates the new days lack. If items are placed there, `ask` gets
 *  their number. */
export async function confirmRemovedDays(
  newDays: { date: string }[],
  fetchCounts: () => Promise<Record<string, number>>,
  ask: (count: number) => Promise<boolean>,
): Promise<boolean> {
  const lost = removedDatesWithItems(newDays, await fetchCounts());
  return lost > 0 ? ask(lost) : true;
}
