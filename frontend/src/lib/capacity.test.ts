// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { describe, expect, it } from "vitest";
import type { Quota } from "../api/types";
import { ApiError } from "../api/client";
import { capacityFieldError, capacityForm, capacityInput, capacityMode, isSimple, sameCapacity } from "./capacity";

function quota(over: Partial<Quota> = {}): Quota {
  return {
    id: 1, name: "Allgemein", position: 0, seats: 30, access: "public", opens_at: null, closes_at: null,
    acceptance: "auto", auto_limit: null, when_full: "waitlist", release_to: null, release_at: null,
    released_at: null, uni_only: false, uni_all_accounts: true, uni_claim_key: "", uni_claim_values: [],
    held: 0, confirmed: 0, pending: 0, waitlisted: 0, ...over,
  };
}

describe("isSimple", () => {
  it("public with automatic or review acceptance", () => {
    expect(isSimple(quota())).toBe(true);
    expect(isSimple(quota({ acceptance: "review" }))).toBe(true);
  });
  it("is false for finer settings", () => {
    expect(isSimple(quota({ access: "code" }))).toBe(false);
    expect(isSimple(quota({ uni_only: true }))).toBe(false);
    expect(isSimple(quota({ opens_at: "2027-01-01T10:00:00Z" }))).toBe(false);
    expect(isSimple(quota({ closes_at: "2027-01-01T10:00:00Z" }))).toBe(false);
    expect(isSimple(quota({ acceptance: "auto_until" }))).toBe(false);
    expect(isSimple(quota({ release_to: 2 }))).toBe(false);
  });
});

describe("capacityMode", () => {
  it("no quota is simple without quota", () => {
    expect(capacityMode([])).toEqual({ kind: "simple", quota: null });
  });
  it("one simple quota", () => {
    const q = quota();
    expect(capacityMode([q])).toEqual({ kind: "simple", quota: q });
  });
  it("several quotas are split", () => {
    expect(capacityMode([quota({ seats: 12 }), quota({ id: 2, seats: 8 })])).toEqual({ kind: "split", seats: 20, count: 2 });
  });
  it("one non-simple quota is split", () => {
    expect(capacityMode([quota({ seats: 30, access: "code" })])).toEqual({ kind: "split", seats: 30, count: 1 });
  });
});

describe("capacityForm", () => {
  it("defaults without quota", () => {
    expect(capacityForm(null)).toEqual({ seats: "", acceptance: "auto", when_full: "waitlist" });
  });
  it("reads the quota", () => {
    expect(capacityForm(quota({ seats: 30, acceptance: "review", when_full: "closed" })))
      .toEqual({ seats: "30", acceptance: "review", when_full: "closed" });
  });
});

describe("sameCapacity", () => {
  it("compares seats trimmed", () => {
    const rest = { acceptance: "auto", when_full: "waitlist" } as const;
    expect(sameCapacity({ seats: " 30 ", ...rest }, { seats: "30", ...rest })).toBe(true);
    expect(sameCapacity({ seats: "31", ...rest }, { seats: "30", ...rest })).toBe(false);
    expect(sameCapacity({ seats: "30", ...rest }, { seats: "30", acceptance: "review", when_full: "waitlist" })).toBe(false);
  });
});

describe("capacityInput", () => {
  const form = { seats: "30", acceptance: "auto", when_full: "waitlist" } as const;
  it("is null without quota and without seats", () => {
    expect(capacityInput({ ...form, seats: "" }, null, "Allgemein")).toBeNull();
    expect(capacityInput({ ...form, seats: "  " }, null, "Allgemein")).toBeNull();
  });
  it("creates the full quota without quota", () => {
    expect(capacityInput(form, null, "Allgemein")).toEqual({
      name: "Allgemein", seats: 30, access: "public", acceptance: "auto", when_full: "waitlist", position: 0,
    });
  });
  it("patches only the three fields with quota", () => {
    expect(capacityInput({ ...form, acceptance: "review" }, quota(), "Allgemein"))
      .toEqual({ seats: 30, acceptance: "review", when_full: "waitlist" });
  });
  it("sends empty seats as empty string with quota", () => {
    expect(capacityInput({ ...form, seats: "" }, quota(), "Allgemein"))
      .toEqual({ seats: "", acceptance: "auto", when_full: "waitlist" });
  });
});

describe("capacityFieldError", () => {
  it("maps seats_below_held to the seats field", () => {
    expect(capacityFieldError(new ApiError(409, "seats_below_held"))).toBe("seats_below_held");
  });
  it("leaves other errors to the top note", () => {
    expect(capacityFieldError(new ApiError(409, "event_locked"))).toBeNull();
    expect(capacityFieldError(new Error("x"))).toBeNull();
    expect(capacityFieldError(null)).toBeNull();
  });
});
