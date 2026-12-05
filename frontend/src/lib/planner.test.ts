// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { describe, expect, it } from "vitest";
import type { PlanDay, PlanItem, PlanWarning } from "../api/types";
import {
  fromMinutes, isPlaced, itemsOfDay, keyboardStep, minutesFromOffset, snap, timeOptions, toMinutes,
  warningLabelKey, warningsByItem,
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
});
