// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Pure helpers of the public program (no React). Times stay "HH:MM" text in
 *  Europe/Berlin and never pass through `Date`; minutes count from midnight and
 *  may exceed 1440 for items past midnight ("25:00" = 1500). */
import { TRACK_SWATCH } from "../../lib/contributions";
import { laneColumns, toMinutes } from "../../lib/planner";

export { toMinutes };

export type ProgramDay = { date: string; start: string | null; end: string | null };
export type ProgramRoom = { id: number; name: string };
export type ProgramTrack = { id: number; name: string; color: string };
export type ProgramItem = {
  id: number;
  kind: "session" | "break";
  title: string;
  abstract: string;
  date: string;
  start: string;
  end: string;
  room: number | null;
  plenary: boolean;
  track: number | null;
  contributors: { name: string; affiliation: string }[];
  /** Changed within the last 24 hours (the server decides). */
  changed: boolean;
};
export type ProgramData = {
  event: { slug: string; title: string };
  pages: { slug: string; title: string }[];
  published: boolean;
  days: ProgramDay[];
  rooms: ProgramRoom[];
  tracks: ProgramTrack[];
  items: ProgramItem[];
};

/** Dot classes per track colour. */
export const TRACK_DOT: Record<string, string> = TRACK_SWATCH;

const byStart = (a: ProgramItem, b: ProgramItem) =>
  toMinutes(a.start) - toMinutes(b.start) || toMinutes(a.end) - toMinutes(b.end) || a.id - b.id;

/** Items of one day; with a track only that track's items, plus plenary items
 *  without a track. */
export function itemsOfDay(data: ProgramData, date: string, track: number | null): ProgramItem[] {
  return data.items.filter(
    (i) => i.date === date && (track === null || i.track === track || (i.plenary && i.track === null)),
  );
}

const HALF_HOUR = 30;

/** Minutes shown for a day: its hours and all items, rounded outward to half hours. */
export function dayRange(day: ProgramDay, items: ProgramItem[]): { start: number; end: number } {
  const starts = items.map((i) => toMinutes(i.start));
  const ends = items.map((i) => toMinutes(i.end));
  if (day.start !== null) starts.push(toMinutes(day.start));
  if (day.end !== null) ends.push(toMinutes(day.end));
  // Nothing to show at all: an empty working day rather than an infinite range.
  if (starts.length === 0) starts.push(9 * 60);
  if (ends.length === 0) ends.push(Math.max(...starts) + 8 * 60);
  return {
    start: Math.floor(Math.min(...starts) / HALF_HOUR) * HALF_HOUR,
    end: Math.ceil(Math.max(...ends) / HALF_HOUR) * HALF_HOUR,
  };
}

export type GridCell = {
  /** One item, or for a merged plenary group all its items by start. */
  items: ProgramItem[];
  rowStart: number;
  rowEnd: number;
  colStart: number;
  colSpan: number;
};
export type DayGrid = { columns: { room: ProgramRoom | null; span: number }[]; cells: GridCell[] };

const ROW_MINUTES = 5;
const gcd = (a: number, b: number): number => (b === 0 ? a : gcd(b, a % b));
const lcm = (a: number, b: number) => (a / gcd(a, b)) * b;

/** CSS grid layout of one day. Rows are 5 minutes from `range.start`; grid lines
 *  are 1-based and leave out the time column (the page adds it). Overlapping items
 *  of a room share its columns (the room's span is the lcm of its lane counts). A
 *  plenary item spans all columns; if it overlaps anything, the whole time-connected
 *  group becomes one full-width cell. Overlap is decided on the rounded rows, so two
 *  cells that share a row never share a column. */
export function dayGrid(
  items: ProgramItem[],
  rooms: ProgramRoom[],
  range: { start: number; end: number },
): DayGrid {
  const rowsOf = (i: ProgramItem): [number, number] => {
    const rowStart = Math.floor((toMinutes(i.start) - range.start) / ROW_MINUTES) + 1;
    const rowEnd = Math.ceil((toMinutes(i.end) - range.start) / ROW_MINUTES) + 1;
    return [rowStart, Math.max(rowEnd, rowStart + 1)];
  };
  const rows = new Map(items.map((i) => [i.id, rowsOf(i)]));

  // Time-connected clusters across all rooms (on rows, end exclusive).
  const sorted = [...items].sort((a, b) => rows.get(a.id)![0] - rows.get(b.id)![0] || byStart(a, b));
  const clusters: { items: ProgramItem[]; rowStart: number; rowEnd: number }[] = [];
  for (const item of sorted) {
    const [rowStart, rowEnd] = rows.get(item.id)!;
    const last = clusters[clusters.length - 1];
    if (last && rowStart < last.rowEnd) {
      last.items.push(item);
      last.rowEnd = Math.max(last.rowEnd, rowEnd);
    } else {
      clusters.push({ items: [item], rowStart, rowEnd });
    }
  }

  const fullWidth: GridCell[] = [];
  const roomItems: ProgramItem[] = [];
  for (const c of clusters) {
    if (c.items.some((i) => i.plenary)) {
      fullWidth.push({ items: [...c.items].sort(byStart), rowStart: c.rowStart, rowEnd: c.rowEnd, colStart: 1, colSpan: 0 });
    } else {
      roomItems.push(...c.items);
    }
  }

  // An item whose room is not in `rooms` is left out; the API only sends
  // rooms of the event, so this happens only with inconsistent data.
  const lanesOf = (column: number) => roomItems.filter((i) => (rooms.length === 0 ? true : i.room === rooms[column].id));
  const columnRooms: (ProgramRoom | null)[] = rooms.length === 0 ? [null] : rooms;
  const columns: DayGrid["columns"] = [];
  const cells: GridCell[] = [];
  let colStart = 1;
  columnRooms.forEach((room, index) => {
    const own = lanesOf(index);
    const slots = laneColumns(
      own.map((i) => ({ id: i.id, start_time: i.start, duration_minutes: toMinutes(i.end) - toMinutes(i.start) })),
      (i) => rows.get(i.id)!,
    );
    let span = 1;
    for (const slot of slots.values()) span = lcm(span, slot.columns);
    columns.push({ room, span });
    for (const item of own) {
      const slot = slots.get(item.id)!;
      const [rowStart, rowEnd] = rows.get(item.id)!;
      const width = span / slot.columns;
      cells.push({ items: [item], rowStart, rowEnd, colStart: colStart + slot.column * width, colSpan: width });
    }
    colStart += span;
  });

  const total = colStart - 1;
  for (const cell of fullWidth) cells.push({ ...cell, colSpan: total });
  cells.sort((a, b) => a.rowStart - b.rowStart || a.colStart - b.colStart);
  return { columns, cells };
}

/** Rooms with at least one (non-plenary) item, in their original order. */
export function roomsOfDay(rooms: ProgramRoom[], items: ProgramItem[]): ProgramRoom[] {
  const used = new Set(items.filter((i) => !i.plenary).map((i) => i.room));
  return rooms.filter((r) => used.has(r.id));
}

/** Today if it has items, else the first day with items, else the first day. */
export function defaultDay(days: ProgramDay[], items: ProgramItem[], today: string): string | null {
  const withItems = new Set(items.map((i) => i.date));
  if (withItems.has(today) && days.some((d) => d.date === today)) return today;
  return days.find((d) => withItems.has(d.date))?.date ?? days[0]?.date ?? null;
}

/** Short day label, e.g. "Di., 5. Okt." or "Tue, Oct 5". Formatted in UTC from the
 *  date's parts, so the browser's zone can never shift the day. */
export function formatProgramDay(date: string, lang: string): string {
  const [y, m, d] = date.split("-").map(Number);
  return new Intl.DateTimeFormat(lang.startsWith("en") ? "en-US" : "de-DE", {
    weekday: "short",
    day: "numeric",
    month: "short",
    timeZone: "UTC",
  }).format(new Date(Date.UTC(y, m - 1, d)));
}
