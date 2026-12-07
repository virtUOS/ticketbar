// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Reminders and attendance confirmation in the management UI: form parsing and list labels. */
import type { RegistrationStatus } from "../api/types";
import type { Translate } from "./errors";

const MAX_REMINDERS = 3;
const MAX_DAYS = 60;

/** "7, 1" → [7, 1]; "" → []; invalid, duplicate, outside 1–60 or more than 3 → null. */
export function parseReminderDays(text: string): number[] | null {
  if (text.trim() === "") return [];
  const parts = text.split(",").map((p) => p.trim());
  if (parts.some((p) => !/^\d+$/.test(p))) return null;
  const days = parts.map(Number);
  if (days.length > MAX_REMINDERS || new Set(days).size !== days.length) return null;
  if (days.some((d) => d < 1 || d > MAX_DAYS)) return null;
  return days;
}

export const formatReminderDays = (days: number[]): string => days.join(", ");

/** True if the confirmation deadline lies after automatic promotion has stopped
 *  (mirror of `registrations/attendance.deadline_after_promote_cutoff`). */
export function showsPromoteWarning(form: {
  attendance_enabled: boolean;
  attendance_deadline_days: number | string;
  promote_until_hours_before: number | string | null;
}): boolean {
  if (!form.attendance_enabled) return false;
  const hours = form.promote_until_hours_before;
  if (hours === null || String(hours).trim() === "") return false;
  const days = form.attendance_deadline_days;
  if (String(days).trim() === "") return false;
  return Number(days) * 24 < Number(hours);
}

/** "Attendance confirmed", "Attendance open until …" or "" (only for confirmed registrations). */
export function attendanceLabel(
  entry: { status: RegistrationStatus; attendance_due_at: string | null; attendance_confirmed_at: string | null },
  t: Translate,
  formatDate: (value: string) => string,
): string {
  if (entry.status !== "confirmed") return "";
  if (entry.attendance_confirmed_at) return t("Attendance confirmed");
  if (entry.attendance_due_at) return t("Attendance open until {{date}}", { date: formatDate(entry.attendance_due_at) });
  return "";
}

/** Whether the team may record an attendance confirmation (mirrors `services.confirm_attendance`):
 *  confirmed, mail verified, not yet confirmed, event not started. */
export function canRecordAttendance(
  r: { status: RegistrationStatus; email_unverified: boolean; attendance_confirmed_at: string | null },
  startsAt: string | null,
  now: Date = new Date(),
): boolean {
  return r.status === "confirmed" && !r.email_unverified && !r.attendance_confirmed_at
    && (startsAt === null || now < new Date(startsAt));
}
