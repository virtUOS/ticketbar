// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { describe, expect, it } from "vitest";
import {
  dayGrid,
  dayRange,
  defaultDay,
  formatProgramDay,
  itemsOfDay,
  roomsOfDay,
  toMinutes,
  type GridCell,
  type ProgramData,
  type ProgramItem,
  type ProgramRoom,
} from "./program";

const A: ProgramRoom = { id: 1, name: "A" };
const B: ProgramRoom = { id: 2, name: "B" };
const C: ProgramRoom = { id: 3, name: "C" };

let nextId = 1;
function item(start: string, end: string, extra: Partial<ProgramItem> = {}): ProgramItem {
  return {
    id: nextId++,
    kind: "session",
    title: "T",
    abstract: "",
    date: "2027-10-05",
    start,
    end,
    room: null,
    plenary: false,
    track: null,
    contributors: [],
    changed: false,
    ...extra,
  };
}
const inRoom = (room: ProgramRoom, start: string, end: string, extra: Partial<ProgramItem> = {}) =>
  item(start, end, { room: room.id, ...extra });
const plenary = (start: string, end: string, extra: Partial<ProgramItem> = {}) =>
  item(start, end, { kind: "break", plenary: true, ...extra });

const range = (start: string, end: string) => ({ start: toMinutes(start), end: toMinutes(end) });
const cellOf = (cells: GridCell[], it: ProgramItem) => cells.find((c) => c.items.includes(it))!;

describe("toMinutes", () => {
  it("handles times after midnight", () => {
    expect(toMinutes("25:00")).toBe(1500);
  });
});

describe("dayGrid", () => {
  it("splits a room into lanes for overlapping items", () => {
    const x = inRoom(A, "10:00", "11:00");
    const y = inRoom(A, "10:30", "11:30");
    const z = inRoom(B, "10:00", "11:00");
    const grid = dayGrid([x, y, z], [A, B], range("10:00", "12:00"));
    expect(grid.columns).toEqual([
      { room: A, span: 2 },
      { room: B, span: 1 },
    ]);
    expect(cellOf(grid.cells, x)).toMatchObject({ colStart: 1, colSpan: 1 });
    expect(cellOf(grid.cells, y)).toMatchObject({ colStart: 2, colSpan: 1 });
    expect(cellOf(grid.cells, z)).toMatchObject({ colStart: 3, colSpan: 1 });
  });

  it("uses the least common multiple of the lane counts as the room's span", () => {
    const items = [
      inRoom(A, "09:00", "10:00"),
      inRoom(A, "09:30", "10:30"),
      inRoom(A, "11:00", "12:00"),
      inRoom(A, "11:00", "12:00"),
      inRoom(A, "11:00", "12:00"),
    ];
    const grid = dayGrid(items, [A, B], range("09:00", "12:00"));
    expect(grid.columns[0].span).toBe(6);
    expect(cellOf(grid.cells, items[0])).toMatchObject({ colStart: 1, colSpan: 3 });
    expect(cellOf(grid.cells, items[1])).toMatchObject({ colStart: 4, colSpan: 3 });
    expect(cellOf(grid.cells, items[4])).toMatchObject({ colStart: 5, colSpan: 2 });
  });

  it("spans a plenary item without overlap across all columns", () => {
    const pause = plenary("12:00", "13:00");
    const grid = dayGrid([inRoom(A, "10:00", "11:00"), pause, inRoom(B, "10:00", "11:00")], [A, B], range("10:00", "13:00"));
    expect(cellOf(grid.cells, pause)).toEqual({ items: [pause], rowStart: 25, rowEnd: 37, colStart: 1, colSpan: 2 });
  });

  it("merges a plenary item and the items it overlaps into one full-width cell", () => {
    const pause = plenary("12:00", "13:00");
    const talk = inRoom(A, "12:30", "13:30");
    const grid = dayGrid([talk, pause], [A, B], range("12:00", "14:00"));
    expect(grid.cells).toEqual([{ items: [pause, talk], rowStart: 1, rowEnd: 19, colStart: 1, colSpan: 2 }]);
  });

  it("pulls items of other rooms into the merged cell when they overlap its time", () => {
    const pause = plenary("12:00", "13:00");
    const a = inRoom(A, "12:30", "13:30");
    const b = inRoom(B, "13:15", "14:00");
    const grid = dayGrid([pause, a, b], [A, B], range("12:00", "14:00"));
    expect(grid.cells).toEqual([{ items: [pause, a, b], rowStart: 1, rowEnd: 25, colStart: 1, colSpan: 2 }]);
  });

  it("counts rows of five minutes, rounded outward", () => {
    const x = inRoom(A, "09:02", "09:09");
    const y = inRoom(B, "09:00", "09:01");
    const grid = dayGrid([x, y], [A, B], range("09:00", "10:00"));
    expect(cellOf(grid.cells, x)).toMatchObject({ rowStart: 1, rowEnd: 3 });
    expect(cellOf(grid.cells, y)).toMatchObject({ rowStart: 1, rowEnd: 2 });
  });

  it("gives a single column without rooms", () => {
    const pause = plenary("12:00", "13:00");
    const grid = dayGrid([pause], [], range("12:00", "13:00"));
    expect(grid.columns).toEqual([{ room: null, span: 1 }]);
    expect(grid.cells).toEqual([{ items: [pause], rowStart: 1, rowEnd: 13, colStart: 1, colSpan: 1 }]);
  });

  it("never lets cells that share rows share columns", () => {
    const items = [
      inRoom(A, "09:00", "10:00"),
      inRoom(A, "09:30", "10:30"),
      inRoom(B, "09:00", "09:45"),
      inRoom(C, "09:15", "10:15"),
      inRoom(C, "09:45", "11:00"),
      inRoom(C, "10:00", "10:20"),
      plenary("11:00", "11:30"),
      inRoom(A, "11:20", "12:00"),
      inRoom(B, "12:00", "13:00"),
      inRoom(B, "12:00", "12:30"),
      inRoom(A, "13:00", "13:02"),
      inRoom(A, "13:03", "13:05"),
    ];
    const grid = dayGrid(items, [A, B, C], range("09:00", "14:00"));
    const total = grid.columns.reduce((s, c) => s + c.span, 0);
    expect(grid.cells.flatMap((c) => c.items).length).toBe(items.length);
    // The 11:00 break overlaps the 11:20 talk in A: both end up in one full-width cell.
    expect(grid.cells.find((c) => c.items.some((i) => i.plenary))?.items).toHaveLength(2);
    for (const c of grid.cells) {
      expect(c.rowEnd).toBeGreaterThan(c.rowStart);
      expect(c.colStart + c.colSpan - 1).toBeLessThanOrEqual(total);
    }
    for (const [i, p] of grid.cells.entries()) {
      for (const q of grid.cells.slice(i + 1)) {
        const rows = p.rowStart < q.rowEnd && q.rowStart < p.rowEnd;
        const cols = p.colStart < q.colStart + q.colSpan && q.colStart < p.colStart + p.colSpan;
        expect(rows && cols).toBe(false);
      }
    }
  });
});

describe("defaultDay", () => {
  const days = [
    { date: "2027-10-05", start: "09:00", end: "17:00" },
    { date: "2027-10-06", start: "09:00", end: "17:00" },
    { date: "2027-10-07", start: "09:00", end: "17:00" },
  ];
  const items = [item("10:00", "11:00", { date: "2027-10-06" }), item("10:00", "11:00", { date: "2027-10-07" })];

  it("prefers today if it has items", () => {
    expect(defaultDay(days, items, "2027-10-07")).toBe("2027-10-07");
  });
  it("falls back to the first day with items", () => {
    expect(defaultDay(days, items, "2027-10-05")).toBe("2027-10-06");
  });
  it("falls back to the first day without items", () => {
    expect(defaultDay(days, [], "2027-10-06")).toBe("2027-10-05");
  });
  it("is null without days", () => {
    expect(defaultDay([], [], "2027-10-06")).toBeNull();
  });
});

describe("dayRange", () => {
  it("covers the day's hours and items past midnight", () => {
    expect(dayRange({ date: "2027-10-05", start: "09:00", end: "17:00" }, [item("23:30", "25:00")])).toEqual({
      start: 540,
      end: 1500,
    });
  });
  it("uses only the items when the day has no hours, rounded to half hours", () => {
    expect(
      dayRange({ date: "2027-10-05", start: null, end: null }, [item("10:10", "11:00"), item("13:00", "14:40")]),
    ).toEqual({ start: 600, end: 900 });
  });
});

describe("itemsOfDay", () => {
  it("filters by date and track, keeping plenary items without a track", () => {
    const p = plenary("12:00", "13:00");
    const mine = inRoom(A, "10:00", "11:00", { track: 1 });
    const other = inRoom(A, "11:00", "12:00", { track: 2 });
    const otherPlenary = plenary("13:00", "14:00", { track: 2 });
    const tomorrow = inRoom(A, "10:00", "11:00", { date: "2027-10-06", track: 1 });
    const data: ProgramData = {
      event: { slug: "x", title: "X" },
      pages: [],
      published: true,
      days: [],
      rooms: [A],
      tracks: [],
      items: [p, mine, other, otherPlenary, tomorrow],
    };
    expect(itemsOfDay(data, "2027-10-05", 1)).toEqual([p, mine]);
    expect(itemsOfDay(data, "2027-10-05", null)).toEqual([p, mine, other, otherPlenary]);
  });
});

describe("roomsOfDay", () => {
  it("keeps rooms with items in their order", () => {
    expect(roomsOfDay([A, B, C], [inRoom(C, "10:00", "11:00"), inRoom(A, "10:00", "11:00")])).toEqual([A, C]);
  });
  it("is empty with only plenary items", () => {
    expect(roomsOfDay([A, B], [plenary("12:00", "13:00", { room: A.id })])).toEqual([]);
  });
});

describe("formatProgramDay", () => {
  it("formats the date without shifting it", () => {
    const de = formatProgramDay("2027-10-05", "de");
    expect(de).toContain("5.");
    expect(de).toContain("Okt");
    const en = formatProgramDay("2027-10-05", "en");
    expect(en).toContain("Oct");
    expect(en).toContain("5");
  });
});
