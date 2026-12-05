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

/** All times from the day's start to its end (both included) on the grid. */
export function timeOptions(day: PlanDay, step: number): string[] {
  const out: string[] = [];
  for (let m = toMinutes(day.start); m <= toMinutes(day.end); m += step) out.push(fromMinutes(m));
  return out;
}
