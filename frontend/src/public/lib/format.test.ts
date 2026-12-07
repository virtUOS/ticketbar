// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { describe, expect, it } from "vitest";
import { formatDateRange, formatDays, formatEventShort, formatEventWhen } from "./format";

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

const D1 = { starts_at: "2026-12-02T08:00:00Z", ends_at: "2026-12-02T11:30:00Z" };
const D2 = { starts_at: "2026-12-03T08:00:00Z", ends_at: "2026-12-03T11:30:00Z" };
const base = { starts_at: D1.starts_at, ends_at: D2.ends_at };

describe("formatDays / formatEventWhen / formatEventShort", () => {
  it("one line per day with weekday", () => {
    expect(formatDays([D1, D2], "de")).toEqual([
      "Mi, 02.12.2026, 09:00–12:30",
      "Do, 03.12.2026, 09:00–12:30",
    ]);
    expect(formatDays([D1], "en")).toEqual(["Wed, 02/12/2026, 09:00–12:30"]);
  });

  it("across midnight", () => {
    const night = { starts_at: "2026-12-02T21:00:00Z", ends_at: "2026-12-03T01:00:00Z" };
    expect(formatDays([night], "de")).toEqual(["Mi, 02.12.2026, 22:00 – Do, 03.12.2026, 02:00"]);
  });

  it("formatEventWhen: single day as before, several days as lines", () => {
    expect(formatEventWhen({ ...base, days: [D1] }, "de")).toEqual(["02.12.2026, 09:00–12:30"]);
    expect(formatEventWhen({ ...base, days: [D1, D2] }, "de")).toHaveLength(2);
  });

  it("has no lines for an event without dates (draft)", () => {
    const draft = { starts_at: null, ends_at: null, days: [] };
    expect(formatEventWhen(draft, "de")).toEqual([]);
    expect(formatEventWhen({ starts_at: null, ends_at: null }, "de")).toEqual([]);
    expect(formatEventShort(draft, "de")).toBe("");
  });

  it("falls back to starts_at/ends_at without days", () => {
    const ev = { starts_at: D1.starts_at, ends_at: D1.ends_at };
    expect(formatEventWhen(ev, "de")).toEqual(["02.12.2026, 09:00–12:30"]);
    expect(formatEventWhen({ ...ev, days: [] }, "de")).toEqual(["02.12.2026, 09:00–12:30"]);
    expect(formatEventShort(ev, "de")).toBe("02.12.2026, 09:00–12:30");
  });

  it("short form: a last day running past midnight does not extend the range", () => {
    const d = (day: string) => ({ starts_at: `2026-12-${day}T21:00:00Z`, ends_at: `2026-12-${String(Number(day) + 1).padStart(2, "0")}T01:00:00Z` });
    expect(formatEventShort({ ...base, days: [d("02"), d("03")] }, "de")).toBe("02.–03.12.2026 (2 Tage)");
  });

  it("short form: same month, month change, year change", () => {
    expect(formatEventShort({ ...base, days: [D1, D2] }, "de")).toBe("02.–03.12.2026 (2 Tage)");
    const nov = { starts_at: "2026-11-30T08:00:00Z", ends_at: "2026-11-30T09:00:00Z" };
    expect(formatEventShort({ ...base, days: [nov, D2] }, "de")).toBe("30.11.–03.12.2026 (2 Tage)");
    const dec = { starts_at: "2026-12-30T08:00:00Z", ends_at: "2026-12-30T09:00:00Z" };
    const jan = { starts_at: "2027-01-02T08:00:00Z", ends_at: "2027-01-02T09:00:00Z" };
    expect(formatEventShort({ ...base, days: [dec, jan] }, "de")).toBe("30.12.2026–02.01.2027 (2 Tage)");
    expect(formatEventShort({ ...base, days: [D1, D2] }, "en")).toBe("02/12/2026–03/12/2026 (2 days)");
  });

  it("daylight-saving change keeps the wall-clock time", () => {
    // 2026-10-25 is the end of summer time; 09:00 Berlin = 08:00Z.
    const day = { starts_at: "2026-10-25T08:00:00Z", ends_at: "2026-10-25T09:00:00Z" };
    expect(formatDays([day], "de")).toEqual(["So, 25.10.2026, 09:00–10:00"]);
  });
});
