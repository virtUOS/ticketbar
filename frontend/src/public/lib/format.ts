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

export type EventDay = { starts_at: string; ends_at: string };
type When = { starts_at: string | null; ends_at: string | null; days?: EventDay[] | null };

const weekdayFmt = (lang: string) =>
  new Intl.DateTimeFormat(lang.startsWith("en") ? "en-GB" : "de-DE", { timeZone: TIME_ZONE, weekday: "short" });
const weekdayFmts: Record<string, Intl.DateTimeFormat> = {};

/** Short weekday in Berlin ("Di", "Tue"); the German abbreviation's dot is dropped. */
function weekday(value: string, lang: string): string {
  const key = lang.startsWith("en") ? "en" : "de";
  const fmt = (weekdayFmts[key] ??= weekdayFmt(key));
  return fmt.format(new Date(value)).replace(/\.$/, "");
}

function dayLine(day: EventDay, lang: string): string {
  const a = pieces(day.starts_at);
  const b = pieces(day.ends_at);
  const startDate = `${weekday(day.starts_at, lang)}, ${dateOf(a, lang)}`;
  if (dateOf(a, lang) === dateOf(b, lang)) return `${startDate}, ${a.time}–${b.time}`;
  return `${startDate}, ${a.time} – ${weekday(day.ends_at, lang)}, ${dateOf(b, lang)}, ${b.time}`;
}

/** One line per day, e.g. "Di, 02.12.2026, 09:00–12:30". */
export function formatDays(days: EventDay[], lang: string): string[] {
  return days.map((d) => dayLine(d, lang));
}

/** Days of an event; an answer without `days` (old API) counts as one day. */
function daysOf(event: When): EventDay[] {
  if (event.days?.length) return event.days;
  // A draft may not have dates yet: no days at all, not a bogus 1970 date.
  if (!event.starts_at || !event.ends_at) return [];
  return [{ starts_at: event.starts_at, ends_at: event.ends_at }];
}

/** The one place where an event's date is turned into display text: one line
 *  for a single day (as before), one line per day otherwise; no lines at all while the event has no dates. */
export function formatEventWhen(event: When, lang: string): string[] {
  const days = daysOf(event);
  if (days.length === 0) return [];
  if (days.length === 1) return [formatDateRange(days[0].starts_at, days[0].ends_at, lang)];
  return formatDays(days, lang);
}

/** Compact date for lists: a single day as before; several days as a date
 *  range plus the number of days, e.g. "02.–03.12.2026 (2 Tage)". */
export function formatEventShort(event: When, lang: string): string {
  const days = daysOf(event);
  if (days.length === 0) return "";
  if (days.length === 1) return formatDateRange(days[0].starts_at, days[0].ends_at, lang);
  const a = pieces(days[0].starts_at);
  // The range ends on the last day's start date: a night running past midnight must not extend it.
  const b = pieces(days[days.length - 1].starts_at);
  const en = lang.startsWith("en");
  let range: string;
  if (en || a.year !== b.year) range = `${dateOf(a, lang)}–${dateOf(b, lang)}`;
  else if (a.month !== b.month) range = `${a.day}.${a.month}.–${b.day}.${b.month}.${b.year}`;
  else range = `${a.day}.–${b.day}.${b.month}.${b.year}`;
  return `${range} (${days.length} ${en ? "days" : "Tage"})`;
}
