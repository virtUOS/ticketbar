// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Pure logic of the days editor: option grids, end time, next day and the same
 *  validation codes as the backend (`events/schedule.py`), for immediate feedback.
 *  Dates are plain "YYYY-MM-DD" calendar dates (Europe/Berlin), never instants. */
import type { ScheduleLimits } from "../api/types";

export type DayForm = {
  /** YYYY-MM-DD */
  date: string;
  /** HH:MM */
  start_time: string;
  duration_minutes: number;
};

const pad = (n: number) => String(n).padStart(2, "0");

export const hhmm = (minutes: number) => `${pad(Math.floor(minutes / 60))}:${pad(minutes % 60)}`;

/** "HH:MM" → minutes since midnight; NaN when malformed. */
export function toMinutes(time: string): number {
  const m = /^(\d{1,2}):(\d{2})/.exec(time);
  return m ? Number(m[1]) * 60 + Number(m[2]) : NaN;
}

/** Start times on the grid from `start_hour_min`:00 to `start_hour_max`:00 inclusive. */
export function timeOptions(limits: ScheduleLimits): string[] {
  const out: string[] = [];
  for (let m = limits.start_hour_min * 60; m <= limits.start_hour_max * 60; m += limits.step_minutes) out.push(hhmm(m));
  return out;
}

/** Whole hours from 0 up to `max_duration_minutes` (0…12 today). */
export function hourOptions(limits: ScheduleLimits): number[] {
  return Array.from({ length: Math.floor(limits.max_duration_minutes / 60) + 1 }, (_, h) => h);
}

/** Minutes (multiples of the step, below 60) that make an allowed duration with `hours`. */
export function minuteOptions(limits: ScheduleLimits, hours: number): number[] {
  const out: number[] = [];
  for (let m = 0; m < 60; m += limits.step_minutes) {
    const total = hours * 60 + m;
    if (total >= limits.step_minutes && total <= limits.max_duration_minutes) out.push(m);
  }
  return out;
}

/** Hours and minutes → duration, snapped to the grid and clamped to [step, max]. */
export function combineDuration(limits: ScheduleLimits, hours: number, minutes: number): number {
  const snapped = Math.round((hours * 60 + minutes) / limits.step_minutes) * limits.step_minutes;
  return Math.min(Math.max(snapped, limits.step_minutes), limits.max_duration_minutes);
}

/** 210 → "3:30". */
export function formatDuration(minutes: number): string {
  return `${Math.floor(minutes / 60)}:${pad(minutes % 60)}`;
}

const berlinFmt = new Intl.DateTimeFormat("en-GB", {
  timeZone: "Europe/Berlin", year: "numeric", month: "2-digit", day: "2-digit",
  hour: "2-digit", minute: "2-digit", hourCycle: "h23",
});

/** Berlin wall-clock fields of an instant. */
function berlinFields(ms: number) {
  const m: Record<string, number> = {};
  for (const p of berlinFmt.formatToParts(new Date(ms))) if (p.type !== "literal") m[p.type] = Number(p.value);
  return m;
}

/** Berlin wall-clock minus UTC wall-clock at an instant, in ms. */
function berlinOffset(ms: number): number {
  const f = berlinFields(ms);
  return Date.UTC(f.year, f.month - 1, f.day, f.hour, f.minute) - Math.floor(ms / 60000) * 60000;
}

/** The instant of a Berlin wall-clock date and time ("YYYY-MM-DD", minutes since midnight). */
function berlinInstant(date: string, minutes: number): number {
  const [y, m, d] = date.split("-").map(Number);
  const guess = Date.UTC(y, m - 1, d, 0, minutes);
  const first = guess - berlinOffset(guess);
  return guess - berlinOffset(first);
}

/** End of a day; `nextDay` when it falls on a later Berlin date. Computed on real
 *  instants (like the backend), so a day crossing a DST change ends at the right
 *  wall-clock time. Without a valid date it falls back to plain clock arithmetic. */
export function endTime(
  day: Pick<DayForm, "start_time" | "duration_minutes"> & { date?: string },
): { time: string; nextDay: boolean } {
  const start = toMinutes(day.start_time);
  if (day.date && /^\d{4}-\d{2}-\d{2}$/.test(day.date) && !Number.isNaN(start)) {
    const end = berlinFields(berlinInstant(day.date, start) + day.duration_minutes * 60000);
    const endDate = `${end.year}-${pad(end.month)}-${pad(end.day)}`;
    return { time: `${pad(end.hour)}:${pad(end.minute)}`, nextDay: endDate > day.date };
  }
  const total = start + day.duration_minutes;
  return { time: hhmm(total % 1440), nextDay: total >= 1440 };
}

/** The day after the latest date, with start time and duration of the last day in the list. */
export function nextDay(days: DayForm[], now: Date = new Date()): DayForm {
  if (days.length === 0) return { date: tomorrow(now), start_time: "10:00", duration_minutes: 120 };
  const last = days[days.length - 1];
  const latest = days.reduce((a, d) => (d.date > a ? d.date : a), days[0].date);
  const [y, m, d] = latest.split("-").map(Number);
  const next = new Date(Date.UTC(y, m - 1, d + 1));
  const date = `${next.getUTCFullYear()}-${pad(next.getUTCMonth() + 1)}-${pad(next.getUTCDate())}`;
  return { date, start_time: last.start_time, duration_minutes: last.duration_minutes };
}

/** Tomorrow in Europe/Berlin (the events' zone), as YYYY-MM-DD. */
export function tomorrow(now: Date = new Date()): string {
  const f = berlinFields(now.getTime());
  const next = new Date(Date.UTC(f.year, f.month - 1, f.day + 1));
  return `${next.getUTCFullYear()}-${pad(next.getUTCMonth() + 1)}-${pad(next.getUTCDate())}`;
}

export const MIN_DATE = "2000-01-01";
export const MAX_DATE = "2100-12-31";

/** Same codes as the backend (an empty date counts as `required`), each at most once. */
export function validateDays(days: DayForm[], limits: ScheduleLimits): string[] {
  const codes = new Set<string>();
  if (days.length === 0 || days.some((d) => !d.date)) codes.add("required");
  if (days.length > limits.max_days) codes.add("too_many");
  if (days.some((d) => d.date && (d.date < MIN_DATE || d.date > MAX_DATE))) codes.add("date_range");
  if (new Set(days.map((d) => d.date)).size !== days.length) codes.add("duplicate_date");
  for (const d of days) {
    const start = toMinutes(d.start_time);
    if (Number.isNaN(start) || start % limits.step_minutes !== 0) codes.add("start_grid");
    if (!Number.isNaN(start) && (start < limits.start_hour_min * 60 || start > limits.start_hour_max * 60)) {
      codes.add("start_hours");
    }
    if (d.duration_minutes % limits.step_minutes !== 0) codes.add("duration_grid");
    if (d.duration_minutes <= 0 || d.duration_minutes > limits.max_duration_minutes) codes.add("duration_range");
  }
  return [...codes];
}

/** Same days (order-sensitive; the API returns them sorted). */
export function sameDays(a: DayForm[], b: DayForm[]): boolean {
  return a.length === b.length
    && a.every((d, i) => d.date === b[i].date && d.start_time === b[i].start_time
      && d.duration_minutes === b[i].duration_minutes);
}

/** Interpolation values for the `days:start_hours` error text. */
export const daysParams = (limits: ScheduleLimits) => ({ min: limits.start_hour_min, max: limits.start_hour_max });
