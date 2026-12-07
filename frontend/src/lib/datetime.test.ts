// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { describe, expect, it } from "vitest";
import { DEFAULT_HOUR, fromLocalInput, hourOptions, splitLocal, toLocalInput, withDate, withHour } from "./datetime";

describe("toLocalInput (Europe/Berlin)", () => {
  it("winter (UTC+1) and summer (UTC+2)", () => {
    expect(toLocalInput("2027-02-12T13:00:00Z")).toBe("2027-02-12T14:00");
    expect(toLocalInput("2027-07-01T07:30:00Z")).toBe("2027-07-01T09:30");
  });
  it("accepts offsets and drops seconds", () => {
    expect(toLocalInput("2027-02-12T14:00:59+01:00")).toBe("2027-02-12T14:00");
    expect(toLocalInput("2027-07-01T09:30:00.123+02:00")).toBe("2027-07-01T09:30");
  });
  it("uses the Berlin calendar day", () => {
    expect(toLocalInput("2027-02-12T23:30:00Z")).toBe("2027-02-13T00:30");
  });
  it("is empty for null, empty and invalid values", () => {
    expect(toLocalInput(null)).toBe("");
    expect(toLocalInput(undefined)).toBe("");
    expect(toLocalInput("")).toBe("");
    expect(toLocalInput("nonsense")).toBe("");
  });
  it("around the spring change (2027-03-28, 02:00 CET → 03:00 CEST)", () => {
    expect(toLocalInput("2027-03-28T00:59:00Z")).toBe("2027-03-28T01:59");
    expect(toLocalInput("2027-03-28T01:00:00Z")).toBe("2027-03-28T03:00");
  });
  it("around the autumn change (2027-10-31, 03:00 CEST → 02:00 CET)", () => {
    expect(toLocalInput("2027-10-31T00:30:00Z")).toBe("2027-10-31T02:30");
    expect(toLocalInput("2027-10-31T01:30:00Z")).toBe("2027-10-31T02:30");
    expect(toLocalInput("2027-10-31T02:00:00Z")).toBe("2027-10-31T03:00");
  });
});

describe("fromLocalInput (Europe/Berlin)", () => {
  it("winter (UTC+1) and summer (UTC+2)", () => {
    expect(fromLocalInput("2027-02-12T14:00")).toBe("2027-02-12T13:00:00.000Z");
    expect(fromLocalInput("2027-07-01T09:30")).toBe("2027-07-01T07:30:00.000Z");
  });
  it("accepts seconds", () => {
    expect(fromLocalInput("2027-02-12T14:00:30")).toBe("2027-02-12T13:00:30.000Z");
  });
  it("is null for empty and invalid values", () => {
    expect(fromLocalInput("")).toBeNull();
    expect(fromLocalInput("2027-02-12")).toBeNull();
    expect(fromLocalInput("garbage")).toBeNull();
  });
  it("around the spring change", () => {
    expect(fromLocalInput("2027-03-28T01:59")).toBe("2027-03-28T00:59:00.000Z");
    expect(fromLocalInput("2027-03-28T03:00")).toBe("2027-03-28T01:00:00.000Z");
    // 02:30 does not exist that night: it moves forward by the gap (→ 03:30 CEST).
    expect(fromLocalInput("2027-03-28T02:30")).toBe("2027-03-28T01:30:00.000Z");
  });
  it("around the autumn change", () => {
    // 02:30 happens twice that night: the first (still summer time, UTC+2) wins.
    expect(fromLocalInput("2027-10-31T02:30")).toBe("2027-10-31T00:30:00.000Z");
    expect(fromLocalInput("2027-10-31T01:59")).toBe("2027-10-30T23:59:00.000Z");
    expect(fromLocalInput("2027-10-31T03:00")).toBe("2027-10-31T02:00:00.000Z");
  });
  it("round-trips with toLocalInput", () => {
    for (const iso of ["2027-01-01T00:00:00.000Z", "2027-06-15T22:15:00.000Z", "2027-12-31T23:00:00.000Z"]) {
      expect(fromLocalInput(toLocalInput(iso))).toBe(iso);
    }
  });
});

describe("date and hour parts", () => {
  it("splits a local value", () => {
    expect(splitLocal("2027-03-01T14:00")).toEqual({ date: "2027-03-01", time: "14:00" });
    expect(splitLocal("")).toEqual({ date: "", time: "" });
  });
  it("picking a date keeps the hour, or uses the default hour", () => {
    expect(withDate("2027-03-01T14:00", "2027-03-05")).toBe("2027-03-05T14:00");
    expect(withDate("", "2027-03-05")).toBe(`2027-03-05T${DEFAULT_HOUR}`);
  });
  it("clearing the date clears the value", () => {
    expect(withDate("2027-03-01T14:00", "")).toBe("");
  });
  it("picking an hour needs a date", () => {
    expect(withHour("2027-03-01T14:00", "08:00")).toBe("2027-03-01T08:00");
    expect(withHour("", "08:00")).toBe("");
  });
  it("offers full hours and keeps an older time off the hour", () => {
    const plain = hourOptions("14:00");
    expect(plain).toHaveLength(24);
    expect(plain[0]).toEqual({ value: "00:00", previous: false });
    expect(plain[23]).toEqual({ value: "23:00", previous: false });
    const kept = hourOptions("14:30");
    expect(kept).toHaveLength(25);
    expect(kept.find((o) => o.previous)).toEqual({ value: "14:30", previous: true });
    expect(kept.map((o) => o.value).indexOf("14:30")).toBe(15);
  });
});
