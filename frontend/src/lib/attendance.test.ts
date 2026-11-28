// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { describe, expect, it } from "vitest";
import de from "../locales/de/translation.json";
import { attendanceLabel, formatReminderDays, parseReminderDays, showsPromoteWarning } from "./attendance";

type Opts = Record<string, unknown> | undefined;
const interpolate = (text: string, opts: Opts) =>
  text.replace(/\{\{(\w+)\}\}/g, (_, k: string) => String(opts?.[k] ?? ""));
const tEn = (key: string, opts?: Opts) => interpolate(key, opts);
const tDe = (key: string, opts?: Opts) => interpolate((de as Record<string, string>)[key] ?? key, opts);

describe("parseReminderDays", () => {
  it("parses comma-separated days", () => {
    expect(parseReminderDays("7, 1")).toEqual([7, 1]);
    expect(parseReminderDays(" 14,7 ,1 ")).toEqual([14, 7, 1]);
    expect(parseReminderDays("60")).toEqual([60]);
  });
  it("treats empty text as no reminders", () => {
    expect(parseReminderDays("")).toEqual([]);
    expect(parseReminderDays("  ")).toEqual([]);
  });
  it.each(["1, 1", "0", "61", "1,2,3,4", "a", "1,,2", "1.5", "-1", "7,"])("rejects %j", (text) => {
    expect(parseReminderDays(text)).toBeNull();
  });
});

describe("formatReminderDays", () => {
  it("joins days", () => {
    expect(formatReminderDays([7, 1])).toBe("7, 1");
    expect(formatReminderDays([])).toBe("");
  });
});

describe("showsPromoteWarning", () => {
  const base = { attendance_enabled: true, attendance_deadline_days: 2, promote_until_hours_before: 72 as number | null };
  it("warns when the deadline lies after promotion has stopped", () => {
    expect(showsPromoteWarning(base)).toBe(true);
    expect(showsPromoteWarning({ ...base, attendance_deadline_days: "2", promote_until_hours_before: "72" as never })).toBe(true);
  });
  it("does not warn otherwise", () => {
    expect(showsPromoteWarning({ ...base, attendance_enabled: false })).toBe(false);
    expect(showsPromoteWarning({ ...base, promote_until_hours_before: null })).toBe(false);
    expect(showsPromoteWarning({ ...base, promote_until_hours_before: "" as never })).toBe(false);
    expect(showsPromoteWarning({ ...base, promote_until_hours_before: 48 })).toBe(false);
    expect(showsPromoteWarning({ ...base, attendance_deadline_days: "" })).toBe(false);
  });
});

describe("attendanceLabel", () => {
  const fmt = (v: string) => `<${v}>`;
  const entry = { status: "confirmed" as const, attendance_due_at: null as string | null, attendance_confirmed_at: null as string | null };
  it("says confirmed", () => {
    const e = { ...entry, attendance_due_at: "2027-01-01T10:00:00Z", attendance_confirmed_at: "2026-12-30T10:00:00Z" };
    expect(attendanceLabel(e, tEn, fmt)).toBe("Attendance confirmed");
    expect(attendanceLabel(e, tDe, fmt)).toBe("Teilnahme zugesagt");
  });
  it("shows the open deadline", () => {
    const e = { ...entry, attendance_due_at: "2027-01-01T10:00:00Z" };
    expect(attendanceLabel(e, tEn, fmt)).toBe("Attendance open until <2027-01-01T10:00:00Z>");
    expect(attendanceLabel(e, tDe, fmt)).toBe("Zusage offen bis <2027-01-01T10:00:00Z>");
  });
  it("is empty without a request or for other statuses", () => {
    expect(attendanceLabel(entry, tEn, fmt)).toBe("");
    expect(attendanceLabel({ ...entry, status: "cancelled", attendance_due_at: "2027-01-01T10:00:00Z" }, tEn, fmt)).toBe("");
  });
});
