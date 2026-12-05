// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { describe, expect, it } from "vitest";
import type { PlanDay, PlanItem, PlanWarning } from "../api/types";
import {
  fromMinutes, isPlaced, itemsOfDay, keyboardStep, laneColumns, minutesFromOffset, nearestGridTime, snap, startOnGrid, timeOptions,
  toMinutes, warningLabelKey, warningsByItem,
} from "./planner";

const item = (id: number, over: Partial<PlanItem> = {}): PlanItem => ({
  id, kind: "session", title_de: "", title_en: "", duration_minutes: 30, track: null,
  date: null, start_time: null, room: null, plenary: false, version: 1, changed_at: null, contributors: [],
  ...over,
});

describe("minutes", () => {
  it("round-trips times", () => {
    for (const t of ["00:00", "09:30", "23:55"]) expect(fromMinutes(toMinutes(t))).toBe(t);
    expect(toMinutes("09:30")).toBe(570);
    expect(fromMinutes(570)).toBe("09:30");
  });
  it("snaps to the nearest multiple", () => {
    expect(snap(572, 15)).toBe(570);
    expect(snap(578, 15)).toBe(585);
  });
  it("converts a pixel offset", () => {
    expect(minutesFromOffset(540, 61, 15)).toBe(570);
  });
});

describe("itemsOfDay", () => {
  it("separates plenary from rooms and drops unplaced items", () => {
    const items = [
      item(1, { date: "2027-10-05", start_time: "09:00", plenary: true }),
      item(2, { date: "2027-10-05", start_time: "10:00", room: 7 }),
      item(3, { date: "2027-10-05", start_time: "11:00", room: 7 }),
      item(4, { date: "2027-10-06", start_time: "11:00", room: 7 }),
      item(5),
    ];
    expect(isPlaced(items[0])).toBe(true);
    expect(isPlaced(items[4])).toBe(false);
    const day = itemsOfDay(items, "2027-10-05");
    expect(day.plenary.map((i) => i.id)).toEqual([1]);
    expect(day.byRoom.get(7)?.map((i) => i.id)).toEqual([2, 3]);
    expect(day.byRoom.size).toBe(1);
  });
});

describe("warnings", () => {
  it("assigns a pair warning to both items", () => {
    const w: PlanWarning = { code: "person_overlap", items: [1, 2], person: "Ada" };
    const map = warningsByItem([w]);
    expect(map.get(1)).toEqual([w]);
    expect(map.get(2)).toEqual([w]);
    expect(map.get(3)).toBeUndefined();
  });
  it("falls back to Conflict", () => {
    expect(warningLabelKey("x")).toBe("Conflict");
    expect(warningLabelKey("room_overlap")).toBe("Overlap in the same room");
  });
});

describe("keyboardStep", () => {
  const ctx = { step: 15, roomCount: 3 };
  it("moves in time and across rooms", () => {
    expect(keyboardStep({ start: 540, roomIndex: 1 }, "ArrowDown", ctx)).toEqual({ start: 555, roomIndex: 1 });
    expect(keyboardStep({ start: 540, roomIndex: 1 }, "ArrowUp", ctx)).toEqual({ start: 525, roomIndex: 1 });
    expect(keyboardStep({ start: 540, roomIndex: 1 }, "ArrowRight", ctx)).toEqual({ start: 540, roomIndex: 2 });
  });
  it("returns null at the edge or for other keys", () => {
    expect(keyboardStep({ start: 540, roomIndex: 2 }, "ArrowRight", ctx)).toBeNull();
    expect(keyboardStep({ start: 540, roomIndex: 0 }, "ArrowLeft", ctx)).toBeNull();
    expect(keyboardStep({ start: 540, roomIndex: 0 }, "a", ctx)).toBeNull();
  });
});

describe("timeOptions", () => {
  it("lists the grid including both ends", () => {
    const day: PlanDay = { date: "2027-10-05", start: "09:00", end: "10:00" };
    expect(timeOptions(day, 15)).toEqual(["09:00", "09:15", "09:30", "09:45", "10:00"]);
  });
  it("counts the grid from midnight, not from the day's start", () => {
    const day: PlanDay = { date: "2027-10-05", start: "09:15", end: "10:05" };
    expect(timeOptions(day, 10)).toEqual(["09:20", "09:30", "09:40", "09:50", "10:00"]);
    expect(timeOptions(day, 10).every((t) => toMinutes(t) % 10 === 0)).toBe(true);
  });
});

describe("nearestGridTime", () => {
  it("rounds to the closest grid time, ties to the earlier one", () => {
    expect(nearestGridTime("09:20", 15)).toBe("09:15");
    expect(nearestGridTime("09:23", 15)).toBe("09:30");
    expect(nearestGridTime("09:25", 10)).toBe("09:20");
    expect(nearestGridTime("09:30", 15)).toBe("09:30");
  });
});

describe("startOnGrid", () => {
  it("keeps a start on the grid and replaces one off the grid", () => {
    expect(startOnGrid(null, 15)).toBeNull();
    expect(startOnGrid("09:30", 15)).toBe("09:30");
    // Placed with step 10, the step is now 15.
    expect(startOnGrid("09:20", 15)).toBe("09:15");
    expect(startOnGrid("09:40", 15)).toBe("09:45");
  });
});

describe("laneColumns", () => {
  const at = (id: number, start: string, duration = 30) => item(id, { start_time: start, duration_minutes: duration });

  it("gives items that do not overlap the full width", () => {
    const map = laneColumns([at(1, "09:00"), at(2, "09:30"), at(3, "11:00")]);
    expect([...map.values()]).toEqual([
      { column: 0, columns: 1 }, { column: 0, columns: 1 }, { column: 0, columns: 1 },
    ]);
  });

  it("puts overlapping items side by side", () => {
    const map = laneColumns([at(2, "09:15"), at(1, "09:00")]);
    expect(map.get(1)).toEqual({ column: 0, columns: 2 });
    expect(map.get(2)).toEqual({ column: 1, columns: 2 });
  });

  it("reuses a free column inside a group, and all members share the group's count", () => {
    // 1: 09:00-10:00, 2: 09:00-09:30, 3: 09:30-10:00 (fits below 2), 4: 10:00 alone.
    const map = laneColumns([at(1, "09:00", 60), at(2, "09:00"), at(3, "09:30"), at(4, "10:00")]);
    expect(map.get(1)).toEqual({ column: 0, columns: 2 });
    expect(map.get(2)).toEqual({ column: 1, columns: 2 });
    expect(map.get(3)).toEqual({ column: 1, columns: 2 });
    expect(map.get(4)).toEqual({ column: 0, columns: 1 });
  });

  it("chains overlaps into one group", () => {
    // 1 overlaps 2, 2 overlaps 3, 1 and 3 do not overlap: three items, two columns.
    const map = laneColumns([at(1, "09:00", 45), at(2, "09:30", 45), at(3, "10:00", 45)]);
    expect(map.get(1)).toEqual({ column: 0, columns: 2 });
    expect(map.get(2)).toEqual({ column: 1, columns: 2 });
    expect(map.get(3)).toEqual({ column: 0, columns: 2 });
  });

  it("splits three items at the same time into thirds and skips unplaced ones", () => {
    const map = laneColumns([at(1, "09:00"), at(2, "09:00"), at(3, "09:00"), item(4)]);
    expect([1, 2, 3].map((id) => map.get(id))).toEqual([
      { column: 0, columns: 3 }, { column: 1, columns: 3 }, { column: 2, columns: 3 },
    ]);
    expect(map.has(4)).toBe(false);
  });

  it("uses the given range (e.g. the drawn position of items outside the day)", () => {
    // By time 07:00 and 09:00 do not overlap; drawn at the day's top edge they do.
    const drawnAt = (): [number, number] => [0, 60];
    expect(laneColumns([at(1, "07:00"), at(2, "09:00")]).get(2)).toEqual({ column: 0, columns: 1 });
    expect(laneColumns([at(1, "07:00"), at(2, "09:00")], drawnAt).get(2)).toEqual({ column: 1, columns: 2 });
  });
});
