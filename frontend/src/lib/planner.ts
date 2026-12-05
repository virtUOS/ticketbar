// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Pure helpers of the program planner (no React). Times are minutes since midnight. */
import type { PlanDay, PlanItem, PlanWarning } from "../api/types";

export const PX_PER_MINUTE = 2;

export function toMinutes(time: string): number {
  const [h, m] = time.split(":");
  return Number(h) * 60 + Number(m);
}

export function fromMinutes(minutes: number): string {
  return `${String(Math.floor(minutes / 60)).padStart(2, "0")}:${String(minutes % 60).padStart(2, "0")}`;
}

/** Rounds to the nearest multiple of `step`. */
export function snap(minutes: number, step: number): number {
  return Math.round(minutes / step) * step;
}

export function minutesFromOffset(dayStart: number, offsetPx: number, step: number): number {
  return snap(dayStart + offsetPx / PX_PER_MINUTE, step);
}

export const isPlaced = (item: PlanItem): boolean =>
  item.date !== null && item.start_time !== null && (item.plenary || item.room !== null);

export function itemsOfDay(
  items: PlanItem[],
  date: string,
): { plenary: PlanItem[]; byRoom: Map<number, PlanItem[]> } {
  const plenary: PlanItem[] = [];
  const byRoom = new Map<number, PlanItem[]>();
  for (const item of items) {
    if (!isPlaced(item) || item.date !== date) continue;
    if (item.plenary) plenary.push(item);
    else if (item.room !== null) byRoom.set(item.room, [...(byRoom.get(item.room) ?? []), item]);
  }
  return { plenary, byRoom };
}

export function warningsByItem(warnings: PlanWarning[]): Map<number, PlanWarning[]> {
  const map = new Map<number, PlanWarning[]>();
  for (const w of warnings) for (const id of w.items) map.set(id, [...(map.get(id) ?? []), w]);
  return map;
}

const WARNING_LABELS: Readonly<Record<string, string>> = {
  person_overlap: "Person in two items at the same time",
  room_overlap: "Overlap in the same room",
  break_overlap: "Overlaps a break or plenary item",
  outside_day: "Outside the day's hours",
  registration_ended: "Registration cancelled or rejected",
};

/** English text (the i18n key) of a warning code. */
export const warningLabelKey = (code: string): string =>
  Object.prototype.hasOwnProperty.call(WARNING_LABELS, code) ? WARNING_LABELS[code] : "Conflict";

export interface GridPosition {
  start: number;
  roomIndex: number;
}

/** Arrow keys move an item by one grid step or one room; null at the edge or for other keys. */
export function keyboardStep(
  current: GridPosition,
  key: string,
  ctx: { step: number; roomCount: number },
): GridPosition | null {
  switch (key) {
    case "ArrowUp":
      return { ...current, start: current.start - ctx.step };
    case "ArrowDown":
      return { ...current, start: current.start + ctx.step };
    case "ArrowLeft":
      return current.roomIndex > 0 ? { ...current, roomIndex: current.roomIndex - 1 } : null;
    case "ArrowRight":
      return current.roomIndex < ctx.roomCount - 1 ? { ...current, roomIndex: current.roomIndex + 1 } : null;
    default:
      return null;
  }
}

/** All grid times within the day (both ends included). The grid counts from midnight
 *  (`minutes % step == 0`), not from the day's start: a day from 09:15 with step 10 starts at 09:20. */
export function timeOptions(day: PlanDay, step: number): string[] {
  const out: string[] = [];
  for (let m = Math.ceil(toMinutes(day.start) / step) * step; m <= toMinutes(day.end); m += step) out.push(fromMinutes(m));
  return out;
}

/** Grid time closest to `time` (ties go to the earlier one). */
export function nearestGridTime(time: string, step: number): string {
  return fromMinutes(Math.floor((toMinutes(time) + (step - 1) / 2) / step) * step);
}

/** A stored start if it lies on the current grid, else the nearest grid time (the grid may have
 *  changed since the item was placed; saving an off-grid time would fail with `off_grid`). */
export function startOnGrid(start: string | null, step: number): string | null {
  if (start === null) return null;
  return toMinutes(start) % step === 0 ? start : nearestGridTime(start, step);
}

export interface LaneSlot {
  /** 0-based column of the item inside its lane. */
  column: number;
  /** Number of columns the lane is split into while this item is shown. */
  columns: number;
}

/** Side-by-side layout of the cards in one lane, like a calendar's day view: items that overlap
 *  (directly or through others) form a group; each item takes the first column free at its start,
 *  and every item of a group shares the group's column count. Items without a time are left out.
 *  `range` gives an item's [start, end) in any unit; by default its minutes (the grid passes the
 *  drawn pixel range, since items outside the day's hours are drawn at the edge). */
export function laneColumns<T extends { id: number; start_time: string | null; duration_minutes: number }>(
  items: T[],
  range: (item: T) => [number, number] = (i) => {
    const start = toMinutes(i.start_time as string);
    return [start, start + i.duration_minutes];
  },
): Map<number, LaneSlot> {
  const timed = items
    .filter((i) => i.start_time !== null)
    .map((i) => {
      const [start, end] = range(i);
      return { id: i.id, start, end: Math.max(end, start + 1) };
    })
    .sort((a, b) => a.start - b.start || b.end - a.end || a.id - b.id);
  const result = new Map<number, LaneSlot>();
  let group: { id: number; column: number }[] = [];
  let columnEnds: number[] = [];
  let groupEnd = -Infinity;
  const close = () => {
    for (const g of group) result.set(g.id, { column: g.column, columns: columnEnds.length });
    group = [];
    columnEnds = [];
  };
  for (const entry of timed) {
    if (entry.start >= groupEnd) close();
    let column = columnEnds.findIndex((end) => end <= entry.start);
    if (column < 0) {
      column = columnEnds.length;
      columnEnds.push(entry.end);
    } else {
      columnEnds[column] = entry.end;
    }
    group.push({ id: entry.id, column });
    groupEnd = Math.max(groupEnd, entry.end);
  }
  close();
  return result;
}
