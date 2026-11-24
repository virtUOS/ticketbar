// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** `<input type="datetime-local">` values ("YYYY-MM-DDTHH:mm") read as
 *  Europe/Berlin wall time, independent of the browser's time zone.
 *
 *  DST: a wall time that does not exist (spring gap, 02:00–02:59) moves
 *  forward by the gap; a wall time that happens twice (autumn, 02:00–02:59)
 *  means the first occurrence (still summer time). */
import { TIME_ZONE } from "./format";

const parts = new Intl.DateTimeFormat("en-GB", {
  timeZone: TIME_ZONE,
  year: "numeric",
  month: "2-digit",
  day: "2-digit",
  hour: "2-digit",
  minute: "2-digit",
  second: "2-digit",
  hourCycle: "h23",
});

/** Berlin wall time of an instant as epoch-ms of the same fields in UTC. */
function wallClock(ms: number): number {
  const p: Record<string, string> = {};
  for (const x of parts.formatToParts(new Date(ms))) p[x.type] = x.value;
  return Date.UTC(+p.year, +p.month - 1, +p.day, +p.hour, +p.minute, +p.second);
}

/** UTC offset (ms) of Berlin at the instant `ms`. */
const offsetAt = (ms: number) => wallClock(ms - (ms % 1000)) - (ms - (ms % 1000));

const pad = (n: number) => String(n).padStart(2, "0");

/** ISO instant (or null) → "YYYY-MM-DDTHH:mm" in Berlin, "" when empty/invalid. */
export function toLocalInput(iso: string | null | undefined): string {
  if (!iso) return "";
  const ms = Date.parse(iso);
  if (Number.isNaN(ms)) return "";
  const d = new Date(wallClock(ms));
  return `${d.getUTCFullYear()}-${pad(d.getUTCMonth() + 1)}-${pad(d.getUTCDate())}T${pad(d.getUTCHours())}:${pad(d.getUTCMinutes())}`;
}

const LOCAL = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})(?::(\d{2}))?$/;
const HOUR = 3_600_000;

/** "YYYY-MM-DDTHH:mm[:ss]" Berlin wall time → ISO instant (UTC), null when empty/invalid. */
export function fromLocalInput(value: string): string | null {
  const m = LOCAL.exec(value);
  if (!m) return null;
  const wall = Date.UTC(+m[1], +m[2] - 1, +m[3], +m[4], +m[5], +(m[6] ?? 0));
  if (Number.isNaN(wall)) return null;
  // The offsets in force shortly before and after: the candidates for this wall time.
  const before = offsetAt(wall - 12 * HOUR);
  const after = offsetAt(wall + 12 * HOUR);
  const candidates = [wall - before, wall - after].sort((a, b) => a - b);
  const exact = candidates.find((ms) => wallClock(ms) === wall);
  // No exact match: the wall time falls into the spring gap; the old offset moves it forward.
  return new Date(exact ?? wall - before).toISOString();
}
