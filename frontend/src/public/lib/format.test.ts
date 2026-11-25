// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { describe, expect, it } from "vitest";
import { formatDateRange } from "./format";

describe("formatDateRange (Europe/Berlin)", () => {
  it("same day: date once, then start–end time (winter, UTC+1)", () => {
    expect(formatDateRange("2027-02-12T13:00:00Z", "2027-02-12T16:00:00Z", "de")).toBe(
      "12.02.2027, 14:00–17:00",
    );
    expect(formatDateRange("2027-02-12T13:00:00Z", "2027-02-12T16:00:00Z", "en")).toBe(
      "12/02/2027, 14:00–17:00",
    );
  });

  it("summer time (UTC+2)", () => {
    expect(formatDateRange("2027-07-01T07:30:00Z", "2027-07-01T09:05:00Z", "de")).toBe(
      "01.07.2027, 09:30–11:05",
    );
  });

  it("multi-day: both dates", () => {
    expect(formatDateRange("2027-02-12T13:00:00Z", "2027-02-13T16:00:00Z", "de")).toBe(
      "12.02.2027, 14:00 – 13.02.2027, 17:00",
    );
    expect(formatDateRange("2027-02-12T13:00:00Z", "2027-02-13T16:00:00Z", "en")).toBe(
      "12/02/2027, 14:00 – 13/02/2027, 17:00",
    );
  });

  it("uses the Berlin calendar day, not the UTC one", () => {
    // 23:30Z on the 12th is already the 13th in Berlin; both ends fall on the 13th.
    expect(formatDateRange("2027-02-12T23:30:00Z", "2027-02-13T01:00:00Z", "de")).toBe(
      "13.02.2027, 00:30–02:00",
    );
    // Same UTC day, different Berlin days.
    expect(formatDateRange("2027-02-12T20:00:00Z", "2027-02-12T23:30:00Z", "de")).toBe(
      "12.02.2027, 21:00 – 13.02.2027, 00:30",
    );
  });

  it("accepts Date objects and unknown languages fall back to German", () => {
    expect(
      formatDateRange(new Date("2027-02-12T13:00:00Z"), new Date("2027-02-12T16:00:00Z"), "fr"),
    ).toBe("12.02.2027, 14:00–17:00");
  });
});
