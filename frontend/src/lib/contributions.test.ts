// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { describe, expect, it } from "vitest";
import {
  TRACK_COLORS, contributorsPayload, formatContributors, formatDurations, itemPatch, parseDurations, statusLabelKey,
} from "./contributions";

describe("parseDurations", () => {
  it("reads comma-separated minutes", () => {
    expect(parseDurations("20, 45,90")).toEqual([20, 45, 90]);
  });
  it("sorts and removes duplicates", () => {
    expect(parseDurations("90, 20, 20")).toEqual([20, 90]);
  });
  it("rejects empty, out-of-range and invalid input", () => {
    expect(parseDurations("")).toBeNull();
    expect(parseDurations("  ")).toBeNull();
    expect(parseDurations("3")).toBeNull();
    expect(parseDurations("481")).toBeNull();
    expect(parseDurations("abc")).toBeNull();
    expect(parseDurations("20, x")).toBeNull();
    expect(parseDurations("20,,45")).toBeNull();
    expect(parseDurations("2.5")).toBeNull();
  });
  it("accepts the bounds and at most 10 values", () => {
    expect(parseDurations("5, 480")).toEqual([5, 480]);
    expect(parseDurations("5,6,7,8,9,10,11,12,13,14")).toHaveLength(10);
    expect(parseDurations("5,6,7,8,9,10,11,12,13,14,15")).toBeNull();
  });
});

describe("formatDurations", () => {
  it("joins with comma and space", () => {
    expect(formatDurations([20, 45, 90])).toBe("20, 45, 90");
    expect(formatDurations([])).toBe("");
  });
});

describe("formatContributors", () => {
  it("lists names with affiliation", () => {
    expect(formatContributors([{ name: "A", affiliation: "X" }, { name: "B", affiliation: "" }])).toBe("A (X); B");
    expect(formatContributors([])).toBe("");
  });
});

describe("statusLabelKey", () => {
  it("maps statuses to i18n keys", () => {
    expect(statusLabelKey("submitted")).toBe("Submitted");
    expect(statusLabelKey("accepted")).toBe("Accepted");
    expect(statusLabelKey("rejected")).toBe("Not accepted");
    expect(statusLabelKey("withdrawn")).toBe("Withdrawn");
  });
});

describe("TRACK_COLORS", () => {
  it("mirrors the backend list", () => {
    expect(TRACK_COLORS).toEqual(["red", "blue", "green", "amber", "violet", "teal", "slate", "pink"]);
  });
});

describe("contributorsPayload", () => {
  it("sends the registration link under the key `registration` and drops empty rows", () => {
    expect(contributorsPayload([
      { key: 7, name: "A", affiliation: "X", registration: 3 },
      { key: "new-1", name: "B", affiliation: "", registration: null },
      { key: "new-2", name: " ", affiliation: "", registration: null },
    ])).toEqual([
      { name: "A", affiliation: "X", registration: 3 },
      { name: "B", affiliation: "", registration: null },
    ]);
  });
});

describe("itemPatch", () => {
  const initial = {
    title_de: "A", title_en: "", abstract_de: "", abstract_en: "", duration_minutes: 30, track: null,
    internal_note: "", contributors: [{ name: "Ada", affiliation: "", registration: 7 }],
  };
  it("sends nothing when nothing changed", () => {
    expect(itemPatch(initial, { ...initial, contributors: [{ name: "Ada", affiliation: "", registration: 7 }] })).toEqual({});
  });
  it("sends only the changed fields", () => {
    expect(itemPatch(initial, { ...initial, title_en: "A en", track: 3 })).toEqual({ title_en: "A en", track: 3 });
  });
  it("sends the contributors when a row changed", () => {
    const contributors = [{ name: "Ada", affiliation: "Uni", registration: 7 }];
    expect(itemPatch(initial, { ...initial, contributors })).toEqual({ contributors });
  });
  it("keeps an invalid duration so the API reports it", () => {
    expect(itemPatch(initial, { ...initial, duration_minutes: "x" })).toEqual({ duration_minutes: "x" });
  });
});
