// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { describe, expect, it } from "vitest";
import { activeTotal, usageSegments } from "./usage";

const q = (seats: number, confirmed: number, pending: number, waitlisted = 0) => ({
  seats, confirmed, pending, waitlisted, held: confirmed + pending,
});

describe("usageSegments", () => {
  it("splits the seats into confirmed, pending and free", () => {
    expect(usageSegments(q(50, 20, 5))).toEqual({ confirmed: 20, pending: 5, free: 25, overflow: 0 });
  });
  it("is all free for an empty quota", () => {
    expect(usageSegments(q(10, 0, 0))).toEqual({ confirmed: 0, pending: 0, free: 10, overflow: 0 });
  });
  it("full quota: nothing free; the waiting list does not count", () => {
    expect(usageSegments(q(10, 8, 2, 7))).toEqual({ confirmed: 8, pending: 2, free: 0, overflow: 0 });
  });
  it("more held than seats (e.g. seats reduced by a release): overflow", () => {
    expect(usageSegments(q(10, 9, 3))).toEqual({ confirmed: 9, pending: 3, free: 0, overflow: 2 });
  });
  it("released quota with 0 seats", () => {
    expect(usageSegments(q(0, 0, 0))).toEqual({ confirmed: 0, pending: 0, free: 0, overflow: 0 });
    expect(usageSegments(q(0, 1, 0))).toEqual({ confirmed: 1, pending: 0, free: 0, overflow: 1 });
  });
});

describe("activeTotal", () => {
  it("sums held and waiting seats over all quotas", () => {
    expect(activeTotal([q(10, 3, 1, 2), q(5, 5, 0, 4)])).toBe(15);
    expect(activeTotal([])).toBe(0);
  });
});
