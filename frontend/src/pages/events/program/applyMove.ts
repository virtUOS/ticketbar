// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Pure logic of the planner page (no React, no dnd-kit): saving a move with a reload on
 *  `stale`, clamping starts to the day and the grid, turning a drop into a placement, keyboard
 *  steps in pixels, and the lists. Times are minutes since midnight. */
import { ApiError } from "../../../api/client";
import type { PlacementInput, Plan, PlanDay, PlanItem } from "../../../api/types";
import { PX_PER_MINUTE, fromMinutes, isPlaced, keyboardStep, minutesFromOffset, toMinutes } from "../../../lib/planner";

export interface MoveDeps {
  placeItem: (eventId: number, itemId: number, data: PlacementInput) => Promise<Plan>;
  getPlan: (eventId: number) => Promise<Plan>;
}

export interface MoveResult {
  plan?: Plan;
  error?: unknown;
  reloaded: boolean;
}

/** Saves a placement. On `stale` (someone else changed the item meanwhile) the plan is loaded
 *  again and returned together with the error, so the page shows both; nothing is retried. */
export async function applyMove(
  eventId: number,
  itemId: number,
  placement: PlacementInput,
  deps: MoveDeps,
): Promise<MoveResult> {
  try {
    return { plan: await deps.placeItem(eventId, itemId, placement), reloaded: false };
  } catch (error) {
    if (error instanceof ApiError && error.code === "stale") {
      try {
        return { plan: await deps.getPlan(eventId), error, reloaded: true };
      } catch {
        return { error, reloaded: false };
      }
    }
    return { error, reloaded: false };
  }
}

/** Latest start (on the grid) at which an item of `duration` still ends within the day,
 *  and never before the day's first grid time. */
export function clampStart(start: number, duration: number, day: PlanDay, step: number): number {
  const lower = Math.ceil(toMinutes(day.start) / step) * step;
  const upper = Math.floor((toMinutes(day.end) - duration) / step) * step;
  return Math.max(lower, Math.min(start, upper));
}

/** Pixel position of a card; items outside the day's hours are shown at the edge. */
export function displayRange(item: PlanItem, day: PlanDay): { top: number; height: number } {
  const dayStart = toMinutes(day.start);
  const length = toMinutes(day.end) - dayStart;
  const duration = Math.min(item.duration_minutes, length);
  const start = item.start_time === null ? dayStart : toMinutes(item.start_time);
  const offset = Math.max(0, Math.min(start - dayStart, length - duration));
  return { top: offset * PX_PER_MINUTE, height: duration * PX_PER_MINUTE };
}

export type Lane = { plenary: true } | { plenary: false; room: number };

const PLENARY_LANE = "lane-plenary";
const ROOM_LANE = "lane-room-";

/** Droppable id of the plenary lane (`room === null`) or a room column. */
export const laneId = (room: number | null): string => (room === null ? PLENARY_LANE : `${ROOM_LANE}${room}`);

export function parseLane(id: string): Lane | null {
  if (id === PLENARY_LANE) return { plenary: true };
  if (id.startsWith(ROOM_LANE)) {
    const room = Number(id.slice(ROOM_LANE.length));
    if (Number.isInteger(room)) return { plenary: false, room };
  }
  return null;
}

/** Placement for a drop `offsetPx` below the top of `lane` (whose top is `day.start`).
 *  A break always becomes plenary; the start is snapped and clamped to the day. */
export function dropPlacement(item: PlanItem, lane: Lane, offsetPx: number, day: PlanDay, step: number): PlacementInput {
  const start = clampStart(minutesFromOffset(toMinutes(day.start), offsetPx, step), item.duration_minutes, day, step);
  const plenary = item.kind === "break" || lane.plenary;
  return {
    version: item.version,
    date: day.date,
    start_time: fromMinutes(start),
    room: lane.plenary || item.kind === "break" ? null : lane.room,
    plenary,
  };
}

/** True if saving `placement` would not change the item (e.g. a clamped move at the edge). */
export const samePlacement = (item: PlanItem, placement: PlacementInput): boolean =>
  isPlaced(item) &&
  item.date === placement.date &&
  item.start_time === placement.start_time &&
  item.plenary === placement.plenary &&
  (item.plenary || item.room === placement.room);

/** How far inside a card its left edge is read (plenary cards and keyboard drags, see `pickLane`). */
export const LANE_INSET_PX = 8;

export interface LaneRect {
  id: string;
  left: number;
  top: number;
}

/** Index of the lane under the point `x` (lanes sorted left to right), or -1. */
export function laneIndexAt(lanes: LaneRect[], x: number): number {
  let found = -1;
  lanes.forEach((lane, i) => {
    if (lane.left <= x) found = i;
  });
  return found;
}

export interface Box {
  left: number;
  right: number;
  top: number;
  bottom: number;
}

/** How far a placed card's left edge lay right of its own lane's left edge when the drag started
 *  (cards that overlap are drawn side by side, so a card need not start at its lane's edge; a
 *  plenary card in a later column may even start over a room). 0 for unplaced items or unknown lanes.
 *  Subtracting it from the card's current left edge gives the "lane edge" `pickLane` and
 *  `keyboardMove` read. */
export function homeShift(item: PlanItem, initialLeft: number, laneLeft: (id: string) => number | undefined): number {
  if (!isPlaced(item)) return 0;
  const left = laneLeft(laneId(item.plenary ? null : item.room));
  return left === undefined ? 0 : initialLeft - left;
}

/** Lane a drag is over. A placed plenary card spans all rooms, so its left edge decides; so does a
 *  keyboard drag (no pointer; `keyboardMove` puts the card's left edge into the target lane).
 *  `shift` (see `homeShift`) is taken off the left edge first. Everything else (room cards, list
 *  entries) lands in the lane under the pointer. */
export function pickLane(
  lanes: (Box & { id: string })[],
  item: PlanItem,
  rect: Box,
  pointer: { x: number; y: number } | null,
  shift = 0,
): string | null {
  const byEdge = pointer === null || (isPlaced(item) && item.plenary);
  for (const lane of lanes) {
    const vertical = byEdge
      ? rect.top < lane.bottom && rect.bottom > lane.top
      : pointer.y >= lane.top && pointer.y < lane.bottom;
    const x = byEdge ? rect.left - shift + LANE_INSET_PX : pointer.x;
    if (vertical && x >= lane.left && x < lane.right) return lane.id;
  }
  return null;
}

/** Keyboard step of a dragged card in pixels. `lanes` are the plenary lane followed by the rooms
 *  (left to right), `rect` the card's current position (its left edge minus `homeShift`). Breaks stay in the plenary lane.
 *  Null when nothing would change (other key, edge of the grid or of the day). */
export function keyboardMove(args: {
  key: string;
  rect: { left: number; top: number };
  lanes: LaneRect[];
  day: PlanDay;
  step: number;
  duration: number;
  isBreak: boolean;
}): { dx: number; dy: number } | null {
  const { key, rect, lanes, day, step, duration, isBreak } = args;
  const index = laneIndexAt(lanes, rect.left + LANE_INSET_PX);
  if (index < 0) return null;
  const lane = lanes[index];
  const dayStart = toMinutes(day.start);
  const current = clampStart(minutesFromOffset(dayStart, rect.top - lane.top, step), duration, day, step);
  const next = keyboardStep({ start: current, roomIndex: index }, key, {
    step,
    roomCount: isBreak ? 1 : lanes.length,
  });
  if (!next) return null;
  const start = clampStart(next.start, duration, day, step);
  const target = lanes[next.roomIndex];
  const dx = target.left - lane.left;
  const dy = target.top + (start - dayStart) * PX_PER_MINUTE - rect.top;
  if (dx === 0 && Math.abs(dy) < 0.5) return null;
  return { dx, dy };
}

/** Items in order of their start time (unplaced last, then by id). */
export function sortByStart(items: PlanItem[]): PlanItem[] {
  const key = (i: PlanItem) => (i.start_time === null ? Number.POSITIVE_INFINITY : toMinutes(i.start_time));
  return [...items].sort((a, b) => key(a) - key(b) || a.id - b.id);
}

export type TrackFilter = "all" | "none" | number;

/** Accepted items (the plan holds only those) that are not placed, filtered by track. */
export function unscheduledItems(items: PlanItem[], track: TrackFilter): PlanItem[] {
  return items.filter(
    (i) => !isPlaced(i) && (track === "all" || (track === "none" ? i.track === null : i.track === track)),
  );
}
