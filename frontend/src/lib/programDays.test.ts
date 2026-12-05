// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { describe, expect, it } from "vitest";
import { removedDatesWithItems } from "./programDays";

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
