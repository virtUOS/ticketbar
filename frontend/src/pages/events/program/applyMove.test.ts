// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { describe, expect, it, vi } from "vitest";
import { ApiError } from "../../../api/client";
import type { Plan, PlanDay, PlanItem } from "../../../api/types";
import {
  applyMove, clampStart, displayRange, dropPlacement, homeShift, keyboardMove, laneId, parseLane, pickLane, samePlacement,
  sortByStart, unscheduledItems,
} from "./applyMove";

const DAY: PlanDay = { date: "2027-10-05", start: "09:00", end: "17:00" };

const item = (over: Partial<PlanItem> = {}): PlanItem => ({
  id: 1, kind: "session", title_de: "T", title_en: "", duration_minutes: 30, track: null,
  date: null, start_time: null, room: null, plenary: false, version: 3, changed_at: null, contributors: [],
  ...over,
});

const plan = (items: PlanItem[] = []): Plan => ({
  days: [DAY], rooms: [], tracks: [], items, warnings: [], snap_minutes: 15, published: false,
  pending_schedule_notifications: 0,
});

const PLACEMENT = { version: 3, date: DAY.date, start_time: "10:00", room: 7, plenary: false };

describe("applyMove", () => {
  it("returns the plan of placeItem and sends the version", async () => {
    const fresh = plan([item({ version: 4 })]);
    const deps = { placeItem: vi.fn().mockResolvedValue(fresh), getPlan: vi.fn() };
    const result = await applyMove(5, 1, PLACEMENT, deps);
    expect(result).toEqual({ plan: fresh, reloaded: false });
    expect(deps.placeItem).toHaveBeenCalledWith(5, 1, PLACEMENT);
    expect(deps.placeItem.mock.calls[0][2].version).toBe(3);
    expect(deps.getPlan).not.toHaveBeenCalled();
  });

  it("reloads once on stale (someone else moved the item) and keeps the error", async () => {
    // Two team members move the same item; the second move carries the old version.
    const stale = new ApiError(409, "stale");
    const reloaded = plan([item({ version: 5, start_time: "11:00", date: DAY.date, room: 2 })]);
    const deps = { placeItem: vi.fn().mockRejectedValue(stale), getPlan: vi.fn().mockResolvedValue(reloaded) };
    const result = await applyMove(5, 1, PLACEMENT, deps);
    expect(deps.getPlan).toHaveBeenCalledTimes(1);
    expect(deps.getPlan).toHaveBeenCalledWith(5);
    expect(result.reloaded).toBe(true);
    expect(result.plan).toBe(reloaded);
    expect(result.error).toBe(stale);
  });

  it("passes other errors on without reloading", async () => {
    const offGrid = new ApiError(400, "invalid", { start_time: ["off_grid"] });
    const deps = { placeItem: vi.fn().mockRejectedValue(offGrid), getPlan: vi.fn() };
    const result = await applyMove(5, 1, PLACEMENT, deps);
    expect(result).toEqual({ error: offGrid, reloaded: false });
    expect(deps.getPlan).not.toHaveBeenCalled();
  });

  it("still reports stale when the reload fails", async () => {
    const stale = new ApiError(409, "stale");
    const deps = {
      placeItem: vi.fn().mockRejectedValue(stale),
      getPlan: vi.fn().mockRejectedValue(new ApiError(0, "network")),
    };
    const result = await applyMove(5, 1, PLACEMENT, deps);
    expect(result).toEqual({ error: stale, reloaded: false });
  });
});

describe("clampStart", () => {
  it("keeps a start inside the day", () => {
    expect(clampStart(600, 30, DAY, 15)).toBe(600);
  });
  it("clamps a negative or early start to the day's start", () => {
    expect(clampStart(-15, 30, DAY, 15)).toBe(540);
    expect(clampStart(300, 30, DAY, 15)).toBe(540);
  });
  it("clamps a start at or past the end so the item ends with the day", () => {
    expect(clampStart(24 * 60, 30, DAY, 15)).toBe(990);
    expect(clampStart(1000, 30, DAY, 15)).toBe(990);
  });
  it("stays on the grid at both edges", () => {
    // 09:15 start with a 10-minute grid: first grid time is 09:20.
    expect(clampStart(500, 30, { ...DAY, start: "09:15" }, 10)).toBe(560);
    // 50 minutes before 17:00 is 16:10, off a 15-minute grid: round down to 16:00.
    expect(clampStart(1200, 50, DAY, 15)).toBe(960);
  });
  it("puts an item longer than the day at the day's start", () => {
    expect(clampStart(700, 600, DAY, 15)).toBe(540);
  });
});

describe("displayRange", () => {
  it("places an item by its start", () => {
    expect(displayRange(item({ start_time: "10:00", duration_minutes: 45 }), DAY)).toEqual({ top: 120, height: 90 });
  });
  it("clamps items outside the day to the edge", () => {
    expect(displayRange(item({ start_time: "08:00", duration_minutes: 30 }), DAY)).toEqual({ top: 0, height: 60 });
    expect(displayRange(item({ start_time: "16:50", duration_minutes: 30 }), DAY)).toEqual({ top: 900, height: 60 });
    expect(displayRange(item({ start_time: "08:00", duration_minutes: 600 }), DAY)).toEqual({ top: 0, height: 960 });
  });
});

describe("lanes", () => {
  it("round-trips lane ids", () => {
    expect(parseLane(laneId(null))).toEqual({ plenary: true });
    expect(parseLane(laneId(7))).toEqual({ plenary: false, room: 7 });
    expect(parseLane("x")).toBeNull();
  });
});

describe("dropPlacement", () => {
  it("drops a session into a room at the snapped, clamped time", () => {
    expect(dropPlacement(item(), { plenary: false, room: 7 }, 121, DAY, 15)).toEqual({
      version: 3, date: DAY.date, start_time: "10:00", room: 7, plenary: false,
    });
  });
  it("makes a session in the plenary zone plenary", () => {
    expect(dropPlacement(item(), { plenary: true }, 0, DAY, 15)).toEqual({
      version: 3, date: DAY.date, start_time: "09:00", room: null, plenary: true,
    });
  });
  it("keeps a break plenary even in a room", () => {
    const p = dropPlacement(item({ kind: "break" }), { plenary: false, room: 7 }, 60, DAY, 15);
    expect(p).toMatchObject({ room: null, plenary: true, start_time: "09:30" });
  });
  it("clamps drops above the grid and below its end", () => {
    expect(dropPlacement(item(), { plenary: false, room: 7 }, -200, DAY, 15).start_time).toBe("09:00");
    expect(dropPlacement(item(), { plenary: false, room: 7 }, 5000, DAY, 15).start_time).toBe("16:30");
  });
});

describe("samePlacement", () => {
  it("compares date, time, room and plenary", () => {
    const placed = item({ date: DAY.date, start_time: "10:00", room: 7 });
    expect(samePlacement(placed, PLACEMENT)).toBe(true);
    expect(samePlacement(placed, { ...PLACEMENT, start_time: "10:15" })).toBe(false);
    expect(samePlacement(item(), PLACEMENT)).toBe(false);
  });
});

describe("keyboardMove", () => {
  const lanes = [
    { id: laneId(null), left: 100, top: 50 },
    { id: laneId(1), left: 200, top: 50 },
    { id: laneId(2), left: 300, top: 50 },
  ];
  const base = { lanes, day: DAY, step: 15, duration: 30, isBreak: false };

  it("moves down by one step in pixels", () => {
    // Card at 10:00 in room 1: top = 50 + 60 * 2.
    expect(keyboardMove({ ...base, key: "ArrowDown", rect: { left: 200, top: 170 } })).toEqual({ dx: 0, dy: 30 });
  });
  it("moves to the next room by the lanes' distance", () => {
    expect(keyboardMove({ ...base, key: "ArrowRight", rect: { left: 200, top: 170 } })).toEqual({ dx: 100, dy: 0 });
    expect(keyboardMove({ ...base, key: "ArrowRight", rect: { left: 300, top: 170 } })).toBeNull();
  });
  it("clamps at the day's start and end", () => {
    expect(keyboardMove({ ...base, key: "ArrowUp", rect: { left: 200, top: 50 } })).toBeNull();
    // 16:30 is the last start for 30 minutes.
    expect(keyboardMove({ ...base, key: "ArrowDown", rect: { left: 200, top: 50 + 450 * 2 } })).toBeNull();
  });
  it("keeps breaks in the plenary lane", () => {
    const b = { ...base, isBreak: true };
    expect(keyboardMove({ ...b, key: "ArrowRight", rect: { left: 100, top: 170 } })).toBeNull();
    expect(keyboardMove({ ...b, key: "ArrowDown", rect: { left: 100, top: 170 } })).toEqual({ dx: 0, dy: 30 });
  });
  it("ignores other keys", () => {
    expect(keyboardMove({ ...base, key: "KeyA", rect: { left: 200, top: 170 } })).toBeNull();
  });
});

describe("lists", () => {
  it("sorts by start time", () => {
    const a = item({ id: 1, start_time: "11:00" });
    const b = item({ id: 2, start_time: "09:00" });
    expect(sortByStart([a, b]).map((i) => i.id)).toEqual([2, 1]);
  });
  it("lists unplaced items, optionally of one track", () => {
    const items = [
      item({ id: 1, track: 4 }),
      item({ id: 2, track: 5 }),
      item({ id: 3, track: 4, date: DAY.date, start_time: "10:00", room: 1 }),
      item({ id: 4, kind: "break", plenary: true }),
    ];
    expect(unscheduledItems(items, "all").map((i) => i.id)).toEqual([1, 2, 4]);
    expect(unscheduledItems(items, 4).map((i) => i.id)).toEqual([1]);
    expect(unscheduledItems(items, "none").map((i) => i.id)).toEqual([4]);
  });
});

describe("pickLane", () => {
  // Plenary lane 112 px, rooms 160 px wide; all lanes span y 50..1010.
  const lanes = [
    { id: laneId(null), left: 100, right: 212, top: 50, bottom: 1010 },
    { id: laneId(1), left: 212, right: 372, top: 50, bottom: 1010 },
    { id: laneId(2), left: 372, right: 532, top: 50, bottom: 1010 },
  ];
  const placedPlenary = item({ date: DAY.date, start_time: "10:00", plenary: true });
  const placedInRoom = item({ date: DAY.date, start_time: "10:00", room: 1 });
  const unplaced = item();

  it("uses the left edge for a placed plenary card, wherever the pointer is", () => {
    // The card spans all lanes; the pointer is over room 2.
    const rect = { left: 104, right: 528, top: 170, bottom: 230 };
    expect(pickLane(lanes, placedPlenary, rect, { x: 450, y: 200 })).toBe(laneId(null));
  });

  it("uses the pointer for a room card, even if its left edge is still in the old room", () => {
    // Card 152 px wide moved 100 px right: left edge 316 is still in room 1, pointer in room 2.
    const rect = { left: 316, right: 468, top: 170, bottom: 230 };
    expect(pickLane(lanes, placedInRoom, rect, { x: 400, y: 200 })).toBe(laneId(2));
  });

  it("uses the pointer for a wide list entry (the entry's left edge would be lanes further left)", () => {
    // 288 px wide entry: left edge over the plenary lane, pointer aims at room 1.
    const rect = { left: 150, right: 438, top: 300, bottom: 360 };
    expect(pickLane(lanes, unplaced, rect, { x: 300, y: 330 })).toBe(laneId(1));
    // A break from the list too (it becomes plenary later, in dropPlacement).
    expect(pickLane(lanes, item({ kind: "break", plenary: true }), rect, { x: 450, y: 330 })).toBe(laneId(2));
  });

  it("uses the left edge without a pointer (keyboard drags)", () => {
    const rect = { left: 376, right: 528, top: 170, bottom: 230 };
    expect(pickLane(lanes, placedInRoom, rect, null)).toBe(laneId(2));
  });

  it("takes the shift off the left edge of a plenary card drawn in a later column", () => {
    // Two overlapping plenary cards share the span; the second starts over room 1 (left 320).
    const left = (id: string) => lanes.find((l) => l.id === id)?.left;
    const shift = homeShift(placedPlenary, 320, left);
    expect(shift).toBe(220);
    const rect = { left: 320, right: 528, top: 170, bottom: 230 };
    expect(pickLane(lanes, placedPlenary, rect, { x: 450, y: 200 })).toBe(laneId(1));
    expect(pickLane(lanes, placedPlenary, rect, { x: 450, y: 200 }, shift)).toBe(laneId(null));
    // Dragged 120 px right, it lands in room 1, like a card of the first column would.
    const moved = { ...rect, left: 440, right: 648 };
    expect(pickLane(lanes, placedPlenary, moved, { x: 570, y: 200 }, shift)).toBe(laneId(1));
  });

  it("keeps a keyboard drag of a room card in the right column in its lane", () => {
    const left = (id: string) => lanes.find((l) => l.id === id)?.left;
    // Second of two side-by-side cards in room 1 starts at 296.
    const shift = homeShift(placedInRoom, 296, left);
    expect(shift).toBe(84);
    expect(homeShift(unplaced, 296, left)).toBe(0);
    expect(homeShift(item({ date: DAY.date, start_time: "10:00", room: 99 }), 296, left)).toBe(0);
    const rect = { left: 296, right: 368, top: 170, bottom: 230 };
    expect(pickLane(lanes, placedInRoom, rect, null, shift)).toBe(laneId(1));
  });

  it("finds no lane outside the grid", () => {
    expect(pickLane(lanes, unplaced, { left: 600, right: 888, top: 300, bottom: 360 }, { x: 700, y: 330 })).toBeNull();
    expect(pickLane(lanes, unplaced, { left: 212, right: 372, top: 1100, bottom: 1160 }, { x: 300, y: 1130 })).toBeNull();
  });
});
