// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { describe, expect, it, vi } from "vitest";
import { confirmRemovedDays, removedDatesWithItems } from "./programDays";

const days = (...dates: string[]) => dates.map((date) => ({ date }));

describe("removedDatesWithItems", () => {
  it("is 0 when no day is removed", () => {
    expect(removedDatesWithItems(days("2027-10-05", "2027-10-06"), days("2027-10-05", "2027-10-06", "2027-10-07"),
      { "2027-10-05": 4 })).toBe(0);
  });
  it("counts the items of a removed day", () => {
    expect(removedDatesWithItems(days("2027-10-05", "2027-10-06"), days("2027-10-05"),
      { "2027-10-05": 4, "2027-10-06": 3 })).toBe(3);
  });
  it("counts a moved date as removed", () => {
    expect(removedDatesWithItems(days("2027-10-05"), days("2027-10-12"), { "2027-10-05": 2 })).toBe(2);
  });
  it("ignores removed days without items", () => {
    expect(removedDatesWithItems(days("2027-10-05"), [], {})).toBe(0);
  });
  it("does not count a date twice", () => {
    expect(removedDatesWithItems(days("2027-10-05", "2027-10-05"), [], { "2027-10-05": 2 })).toBe(2);
  });
});

describe("confirmRemovedDays", () => {
  const OLD = days("2027-10-05", "2027-10-06");
  it("asks with the fetched count when a day with items is removed", async () => {
    const fetchCounts = vi.fn().mockResolvedValue({ "2027-10-06": 5 });
    const ask = vi.fn().mockResolvedValue(true);
    expect(await confirmRemovedDays(OLD, days("2027-10-05"), fetchCounts, ask)).toBe(true);
    expect(fetchCounts).toHaveBeenCalledOnce();
    expect(ask).toHaveBeenCalledWith(5);
  });
  it("returns false when the user cancels", async () => {
    const ask = vi.fn().mockResolvedValue(false);
    expect(await confirmRemovedDays(OLD, [], vi.fn().mockResolvedValue({ "2027-10-05": 1 }), ask)).toBe(false);
  });
  it("neither fetches nor asks for a time-only change", async () => {
    const fetchCounts = vi.fn();
    const ask = vi.fn();
    expect(await confirmRemovedDays(OLD, days("2027-10-06", "2027-10-05"), fetchCounts, ask)).toBe(true);
    expect(fetchCounts).not.toHaveBeenCalled();
    expect(ask).not.toHaveBeenCalled();
  });
  it("does not ask when the fetched counts are 0 (items were unplaced meanwhile)", async () => {
    const ask = vi.fn();
    expect(await confirmRemovedDays(OLD, days("2027-10-05"), vi.fn().mockResolvedValue({}), ask)).toBe(true);
    expect(ask).not.toHaveBeenCalled();
  });
});
