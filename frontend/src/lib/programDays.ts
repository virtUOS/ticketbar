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
