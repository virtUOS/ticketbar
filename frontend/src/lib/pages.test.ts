// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { describe, expect, it } from "vitest";
import { moveId, suggestPageSlug } from "./pages";

describe("suggestPageSlug", () => {
  it("slugifies the title", () => {
    expect(suggestPageSlug("Anfahrt & Parken", [])).toBe("anfahrt-parken");
  });
  it("avoids reserved slugs", () => {
    expect(suggestPageSlug("Program", [])).toBe("program-2");
    expect(suggestPageSlug("Contributions", [])).toBe("contributions-2");
  });
  it("avoids taken slugs", () => {
    expect(suggestPageSlug("Hotels", ["hotels"])).toBe("hotels-2");
    expect(suggestPageSlug("Hotels", ["hotels", "hotels-2"])).toBe("hotels-3");
  });
  it("falls back for an empty title", () => {
    expect(suggestPageSlug("", [])).toBe("seite");
    expect(suggestPageSlug("&&&", [])).toBe("seite");
  });
  it("stays within 60 characters with the suffix", () => {
    const long = "a".repeat(80);
    expect(suggestPageSlug(long, [])).toHaveLength(50);
    const taken = [suggestPageSlug(long, [])];
    expect(suggestPageSlug(long, taken).length).toBeLessThanOrEqual(60);
  });
});

describe("moveId", () => {
  it("keeps the bounds", () => {
    expect(moveId([1, 2, 3], 3, 1)).toEqual([1, 2, 3]);
    expect(moveId([1, 2, 3], 1, -1)).toEqual([1, 2, 3]);
  });
  it("swaps neighbours", () => {
    expect(moveId([1, 2, 3], 2, -1)).toEqual([2, 1, 3]);
    expect(moveId([1, 2, 3], 1, 1)).toEqual([2, 1, 3]);
  });
  it("ignores unknown ids", () => {
    expect(moveId([1, 2], 9, 1)).toEqual([1, 2]);
  });
});
