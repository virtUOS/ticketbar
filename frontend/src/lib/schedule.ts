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

/** Durations in minutes from one step up to `max_duration_minutes`. */
export function durationOptions(limits: ScheduleLimits): number[] {
  const out: number[] = [];
  for (let d = limits.step_minutes; d <= limits.max_duration_minutes; d += limits.step_minutes) out.push(d);
  return out;
}

/** 210 → "3:30". */
export function formatDuration(minutes: number): string {
  return `${Math.floor(minutes / 60)}:${pad(minutes % 60)}`;
}

/** End of a day; `nextDay` when it falls after midnight. */
export function endTime(day: Pick<DayForm, "start_time" | "duration_minutes">): { time: string; nextDay: boolean } {
  const total = toMinutes(day.start_time) + day.duration_minutes;
  return { time: hhmm(total % 1440), nextDay: total >= 1440 };
}

/** The day after the latest date, with start time and duration of the last day in the list. */
export function nextDay(days: DayForm[]): DayForm {
  const last = days[days.length - 1];
  const latest = days.reduce((a, d) => (d.date > a ? d.date : a), days[0].date);
  const [y, m, d] = latest.split("-").map(Number);
  const next = new Date(Date.UTC(y, m - 1, d + 1));
  const date = `${next.getUTCFullYear()}-${pad(next.getUTCMonth() + 1)}-${pad(next.getUTCDate())}`;
  return { date, start_time: last.start_time, duration_minutes: last.duration_minutes };
}

/** Tomorrow in the browser's local calendar, as YYYY-MM-DD. */
export function tomorrow(now: Date = new Date()): string {
  const d = new Date(now.getFullYear(), now.getMonth(), now.getDate() + 1);
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

/** Same codes as the backend, each at most once. */
export function validateDays(days: DayForm[], limits: ScheduleLimits): string[] {
  const codes = new Set<string>();
  if (days.length === 0) codes.add("required");
  if (days.length > limits.max_days) codes.add("too_many");
  if (new Set(days.map((d) => d.date)).size !== days.length) codes.add("duplicate_date");
  for (const d of days) {
    const start = toMinutes(d.start_time);
    if (Number.isNaN(start) || start % limits.step_minutes !== 0) codes.add("start_grid");
    else if (start < limits.start_hour_min * 60 || start > limits.start_hour_max * 60) codes.add("start_hours");
    if (d.duration_minutes % limits.step_minutes !== 0) codes.add("duration_grid");
    else if (d.duration_minutes < limits.step_minutes || d.duration_minutes > limits.max_duration_minutes) {
      codes.add("duration_range");
    }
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
