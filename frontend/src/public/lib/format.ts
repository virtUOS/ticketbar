// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Date formatting in the events' time zone (Europe/Berlin), independent of
 *  the browser's zone. Built from `formatToParts`, so ICU separator changes
 *  cannot alter the output: de "12.02.2027, 14:00–17:00", en "12/02/2027, …";
 *  across days "12.02.2027, 14:00 – 13.02.2027, 17:00". */
export const TIME_ZONE = "Europe/Berlin";

const parts = new Intl.DateTimeFormat("en-GB", {
  timeZone: TIME_ZONE,
  year: "numeric",
  month: "2-digit",
  day: "2-digit",
  hour: "2-digit",
  minute: "2-digit",
  hourCycle: "h23",
});

function pieces(value: string | Date) {
  const map: Record<string, string> = {};
  for (const p of parts.formatToParts(new Date(value))) map[p.type] = p.value;
  return { day: map.day, month: map.month, year: map.year, time: `${map.hour}:${map.minute}` };
}

function dateOf(p: ReturnType<typeof pieces>, lang: string) {
  return lang.startsWith("en") ? `${p.day}/${p.month}/${p.year}` : `${p.day}.${p.month}.${p.year}`;
}

/** Date and time of one moment, e.g. "12.02.2027, 14:00". */
export function formatDateTime(value: string | Date, lang: string): string {
  const p = pieces(value);
  return `${dateOf(p, lang)}, ${p.time}`;
}

/** Start and end; on the same (Berlin) day the date is shown once. */
export function formatDateRange(starts: string | Date, ends: string | Date, lang: string): string {
  const a = pieces(starts);
  const b = pieces(ends);
  const startDate = dateOf(a, lang);
  const endDate = dateOf(b, lang);
  if (startDate === endDate) return `${startDate}, ${a.time}–${b.time}`;
  return `${startDate}, ${a.time} – ${endDate}, ${b.time}`;
}

/** The one place where an event's date is turned into display text. A
 *  follow-up will pass a list of days here instead of a single start/end. */
export function formatEventWhen(event: { starts_at: string; ends_at: string }, lang: string): string {
  return formatDateRange(event.starts_at, event.ends_at, lang);
}
