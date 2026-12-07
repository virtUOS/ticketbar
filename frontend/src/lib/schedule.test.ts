// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { describe, expect, it } from "vitest";
import type { ScheduleLimits } from "../api/types";
import {
  combineDuration, endTime, formatDuration, hourOptions, minuteOptions, nextDay, sameDays, timeOptions, tomorrow, validateDays, type DayForm,
} from "./schedule";

const limits: ScheduleLimits = { start_hour_min: 6, start_hour_max: 22, step_minutes: 15, max_duration_minutes: 720, max_days: 14 };
const day = (date: string, start_time = "10:00", duration_minutes = 120): DayForm => ({ date, start_time, duration_minutes });

describe("options", () => {
  it("time grid 6–22 has 65 entries including 22:00", () => {
    const o = timeOptions(limits);
    expect(o).toHaveLength(65);
    expect(o[0]).toBe("06:00");
    expect(o[o.length - 1]).toBe("22:00");
    expect(o).not.toContain("22:15");
  });
  it("time grid follows the limits", () => {
    const o = timeOptions({ ...limits, start_hour_min: 7, start_hour_max: 20 });
    expect(o).toHaveLength(53);
    expect([o[0], o[o.length - 1]]).toEqual(["07:00", "20:00"]);
  });
});

describe("hours and minutes", () => {
  it("hourOptions 0…12", () => expect(hourOptions(limits)).toEqual([0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12]));
  it("minuteOptions per hour", () => {
    expect(minuteOptions(limits, 0)).toEqual([15, 30, 45]);
    expect(minuteOptions(limits, 5)).toEqual([0, 15, 30, 45]);
    expect(minuteOptions(limits, 12)).toEqual([0]);
  });
  it("combineDuration clamps to the nearest allowed value", () => {
    expect(combineDuration(limits, 12, 30)).toBe(720);
    expect(combineDuration(limits, 0, 0)).toBe(15);
    expect(combineDuration(limits, 2, 30)).toBe(150);
    expect(combineDuration(limits, 1, 50)).toBe(105);
  });
});

describe("formatDuration", () => {
  it.each([[210, "3:30"], [15, "0:15"], [720, "12:00"], [120, "2:00"]])("%i → %s", (m, s) => {
    expect(formatDuration(m)).toBe(s);
  });
});

describe("endTime", () => {
  it("same day", () => expect(endTime(day("2027-01-01", "10:00", 90))).toEqual({ time: "11:30", nextDay: false }));
  it("over midnight", () => expect(endTime(day("2027-01-01", "22:00", 240))).toEqual({ time: "02:00", nextDay: true }));
  it("DST: autumn night is one hour longer", () => {
    expect(endTime(day("2026-10-24", "22:00", 360))).toEqual({ time: "03:00", nextDay: true });
  });
  it("DST: spring night is one hour shorter", () => {
    expect(endTime(day("2026-03-28", "22:00", 360))).toEqual({ time: "05:00", nextDay: true });
  });
  it("exactly midnight counts as next day", () => {
    expect(endTime(day("2027-01-01", "22:00", 120))).toEqual({ time: "00:00", nextDay: true });
  });
});

describe("nextDay", () => {
  it("starts tomorrow 10:00 for 2 hours without days", () => {
    expect(nextDay([], new Date("2027-03-10T12:00:00Z"))).toEqual(day("2027-03-11", "10:00", 120));
  });
  it("takes the day after the last, with its start and duration", () => {
    expect(nextDay([day("2027-03-10", "09:00", 60), day("2027-03-11", "14:30", 180)])).toEqual(day("2027-03-12", "14:30", 180));
  });
  it("crosses the year boundary", () => expect(nextDay([day("2027-12-31")]).date).toBe("2028-01-01"));
  it("crosses a month boundary incl. leap day", () => expect(nextDay([day("2028-02-28")]).date).toBe("2028-02-29"));
  it("uses the latest date of unsorted input", () => {
    expect(nextDay([day("2027-05-05"), day("2027-05-01", "08:00", 30)])).toEqual(day("2027-05-06", "08:00", 30));
    expect(nextDay([day("2027-05-09", "08:00", 30), day("2027-05-01")]).date).toBe("2027-05-10");
  });
});

describe("tomorrow", () => {
  it("uses the Berlin calendar day regardless of the browser zone", () => {
    expect(tomorrow(new Date("2027-12-31T23:30:00Z"))).toBe("2028-01-02"); // already 1 Jan in Berlin
    expect(tomorrow(new Date("2027-07-01T21:59:00Z"))).toBe("2027-07-02"); // still 1 Jul in Berlin
  });
});

describe("sameDays", () => {
  it("two empty lists are the same", () => expect(sameDays([], [])).toBe(true));
  it("empty differs from a day", () => expect(sameDays([], [day("2027-01-01")])).toBe(false));
});

describe("validateDays", () => {
  it("accepts valid days", () => expect(validateDays([day("2027-01-01", "22:00", 720)], limits)).toEqual([]));
  it("required", () => expect(validateDays([], limits)).toEqual(["required"]));
  it("too_many", () => {
    const many = Array.from({ length: 15 }, (_, i) => day(`2027-01-${String(i + 1).padStart(2, "0")}`));
    expect(validateDays(many, limits)).toEqual(["too_many"]);
  });
  it("duplicate_date", () => expect(validateDays([day("2027-01-01"), day("2027-01-01")], limits)).toEqual(["duplicate_date"]));
  it("empty date is required", () => expect(validateDays([day("")], limits)).toEqual(["required"]));
  it("date_range", () => {
    expect(validateDays([day("9999-12-31")], limits)).toEqual(["date_range"]);
    expect(validateDays([day("1999-12-31")], limits)).toEqual(["date_range"]);
    expect(validateDays([day("2100-12-31")], limits)).toEqual([]);
  });
  it("combines codes like the backend", () => {
    expect(validateDays([day("2027-01-01", "05:10", 7)], limits)).toEqual(["start_grid", "start_hours", "duration_grid"]);
    expect(validateDays([day("2027-01-01", "10:00", 735 + 1)], limits)).toEqual(["duration_grid", "duration_range"]);
  });
  it("start_grid", () => expect(validateDays([day("2027-01-01", "14:07")], limits)).toEqual(["start_grid"]));
  it("start_hours", () => {
    expect(validateDays([day("2027-01-01", "05:45")], limits)).toEqual(["start_hours"]);
    expect(validateDays([day("2027-01-01", "22:15")], limits)).toEqual(["start_hours"]);
  });
  it("duration_grid", () => expect(validateDays([day("2027-01-01", "10:00", 165 + 1)], limits)).toEqual(["duration_grid"]));
  it("duration_range", () => {
    expect(validateDays([day("2027-01-01", "10:00", 0)], limits)).toEqual(["duration_range"]);
    expect(validateDays([day("2027-01-01", "10:00", 735)], limits)).toEqual(["duration_range"]);
  });
});

describe("sameDays", () => {
  it("compares by value", () => {
    expect(sameDays([day("2027-01-01")], [day("2027-01-01")])).toBe(true);
    expect(sameDays([day("2027-01-01")], [day("2027-01-01", "10:15")])).toBe(false);
    expect(sameDays([day("2027-01-01")], [])).toBe(false);
  });
});
