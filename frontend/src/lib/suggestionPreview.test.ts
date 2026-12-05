// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { describe, expect, it } from "vitest";
import type { Plan, PlanItem, Suggestion } from "../api/types";
import { mergePreview, previewItems } from "./suggestionPreview";

const item = (id: number, over: Partial<PlanItem> = {}): PlanItem => ({
  id, kind: "session", title_de: "", title_en: "", duration_minutes: 30, track: null,
  date: null, start_time: null, room: null, plenary: false, version: 1, changed_at: null, contributors: [],
  ...over,
});
const plan = (items: PlanItem[]): Plan => ({
  days: [], rooms: [], tracks: [], items, warnings: [], snap_minutes: 15, published: false,
  pending_schedule_notifications: 0,
});

describe("previewItems", () => {
  it("takes date, start and room from the suggestion and clears plenary", () => {
    const s: Suggestion = {
      placements: [{ id: 1, version: 1, date: "2027-10-05", start_time: "09:30", room: 7 }], unplaced: [],
    };
    const [one] = previewItems(plan([item(1, { plenary: true, title_de: "A" })]), s);
    expect(one).toMatchObject({ id: 1, date: "2027-10-05", start_time: "09:30", room: 7, plenary: false, title_de: "A" });
  });
  it("leaves out items that are not in the suggestion", () => {
    const s: Suggestion = { placements: [{ id: 2, version: 1, date: "2027-10-05", start_time: "10:00", room: 7 }], unplaced: [1] };
    expect(previewItems(plan([item(1), item(2)]), s).map((i) => i.id)).toEqual([2]);
  });
  it("skips unknown ids and does not change the plan", () => {
    const original = item(1);
    const s: Suggestion = { placements: [
      { id: 99, version: 1, date: "2027-10-05", start_time: "10:00", room: 7 },
      { id: 1, version: 1, date: "2027-10-05", start_time: "11:00", room: 7 },
    ], unplaced: [] };
    expect(previewItems(plan([original]), s).map((i) => i.id)).toEqual([1]);
    expect(original.start_time).toBeNull();
  });
});

describe("mergePreview", () => {
  const placed = item(1, { date: "2027-10-05", start_time: "09:00", room: 7 });
  const s: Suggestion = { placements: [{ id: 2, version: 1, date: "2027-10-05", start_time: "10:00", room: 8 }], unplaced: [3] };
  const merged = mergePreview(plan([placed, item(2), item(3)]), s);
  it("keeps placed items and puts the proposed ones at their proposed place", () => {
    expect(merged.items.map((i) => i.id)).toEqual([1, 2, 3]);
    expect(merged.items[0]).toBe(placed);
    expect(merged.items[1]).toMatchObject({ start_time: "10:00", room: 8 });
    expect(merged.items[2].start_time).toBeNull();
  });
  it("marks only the proposed ids as ghosts", () => {
    expect([...merged.ghostIds]).toEqual([2]);
  });
});
