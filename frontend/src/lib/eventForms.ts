// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Form state of the event tabs "Übersicht" and "Einstellungen" and the PATCH
 *  bodies built from it: only fields that differ from the loaded form, so an
 *  untouched time never goes back to the API (a changed time or place of a
 *  published event mails every participant). */
import type { Event, EventPatch } from "../api/types";
import { fromLocalInput, toLocalInput } from "./datetime";
import { sameDays, type DayForm } from "./schedule";
import { formatReminderDays, parseReminderDays } from "./attendance";
import { changedFields } from "./events";
import { formatDurations, parseDurations } from "./contributions";

/** Rich-text HTML without text or image (like @basicbar/ui's isEmptyHtml, without DOM). */
export function isEmptyRichText(html: string): boolean {
  if (/<img[\s>]/i.test(html)) return false;
  return html.replace(/<[^>]*>/g, "").replace(/&nbsp;|\s/g, "") === "";
}

export type OverviewForm = {
  title_de: string; title_en: string;
  summary_de: string; summary_en: string;
  description_de: string; description_en: string;
  /** Sent only when changed, so events with legacy (off-grid) days stay saveable. */
  days: DayForm[];
  venue: number | null; location_text: string; online_url: string;
};
export const OVERVIEW_FIELDS: (keyof OverviewForm)[] = [
  "title_de", "title_en", "summary_de", "summary_en", "description_de", "description_en",
  "days", "venue", "location_text", "online_url",
];

export function overviewForm(e: Event): OverviewForm {
  return {
    title_de: e.title_de, title_en: e.title_en,
    summary_de: e.summary_de, summary_en: e.summary_en,
    description_de: e.description_de, description_en: e.description_en,
    days: e.days.map((d) => ({ date: d.date, start_time: d.start_time.slice(0, 5), duration_minutes: d.duration_minutes })),
    venue: e.venue, location_text: e.location_text, online_url: e.online_url,
  };
}

export function overviewPatch(initial: OverviewForm, form: OverviewForm): EventPatch {
  const { days, ...rest } = changedFields(initial, form);
  const patch: EventPatch = rest;
  // The rich-text editor turns an emptied text into "<p></p>": still empty.
  for (const key of ["description_de", "description_en"] as const) {
    if (patch[key] !== undefined && isEmptyRichText(patch[key]) && isEmptyRichText(initial[key])) delete patch[key];
  }
  if (days !== undefined && !sameDays(initial.days, days)) patch.days = days;
  return patch;
}

export type SettingsForm = {
  listed: boolean;
  require_email_verification: boolean;
  verification_hours: string;
  max_companions: string;
  /** "" = promote until the event starts. */
  promote_until_hours_before: string;
  /** Comma-separated days, see `parseReminderDays`. */
  reminder_days: string;
  attendance_enabled: boolean;
  attendance_request_days: string;
  attendance_deadline_days: string;
  contact_email: string;
  registration_opens_at: string;
  registration_closes_at: string;
  submissions_enabled: boolean;
  submissions_open_at: string;
  submissions_close_at: string;
  /** Comma-separated minutes, see `parseDurations`. */
  submission_durations: string;
  /** "" = unlimited. */
  submission_limit: string;
  submission_hint_de: string;
  submission_hint_en: string;
};
export const SETTINGS_FIELDS: (keyof SettingsForm)[] = [
  "listed",
  "require_email_verification", "verification_hours", "max_companions", "promote_until_hours_before",
  "reminder_days", "attendance_enabled", "attendance_request_days", "attendance_deadline_days",
  "contact_email", "registration_opens_at", "registration_closes_at",
  "submissions_enabled", "submissions_open_at", "submissions_close_at", "submission_durations",
  "submission_limit", "submission_hint_de", "submission_hint_en",
];

export function settingsForm(e: Event): SettingsForm {
  return {
    listed: e.listed,
    require_email_verification: e.require_email_verification,
    verification_hours: String(e.verification_hours),
    max_companions: String(e.max_companions),
    promote_until_hours_before: e.promote_until_hours_before === null ? "" : String(e.promote_until_hours_before),
    reminder_days: formatReminderDays(e.reminder_days),
    attendance_enabled: e.attendance_enabled,
    attendance_request_days: String(e.attendance_request_days),
    attendance_deadline_days: String(e.attendance_deadline_days),
    contact_email: e.contact_email,
    registration_opens_at: toLocalInput(e.registration_opens_at),
    registration_closes_at: toLocalInput(e.registration_closes_at),
    submissions_enabled: e.submissions_enabled,
    submissions_open_at: toLocalInput(e.submissions_open_at),
    submissions_close_at: toLocalInput(e.submissions_close_at),
    submission_durations: formatDurations(e.submission_durations),
    submission_limit: e.submission_limit === null ? "" : String(e.submission_limit),
    submission_hint_de: e.submission_hint_de,
    submission_hint_en: e.submission_hint_en,
  };
}

/** Number field value → number; "" stays "" so the API reports the field. */
const num = (v: string) => (v.trim() === "" ? v : Number(v));

export function settingsPatch(initial: SettingsForm, form: SettingsForm): EventPatch {
  const c = changedFields(initial, form);
  const patch: Record<string, unknown> = {};
  if (c.listed !== undefined) patch.listed = c.listed;
  if (c.require_email_verification !== undefined) patch.require_email_verification = c.require_email_verification;
  if (c.verification_hours !== undefined) patch.verification_hours = num(c.verification_hours);
  if (c.max_companions !== undefined) patch.max_companions = num(c.max_companions);
  if (c.promote_until_hours_before !== undefined) {
    patch.promote_until_hours_before = c.promote_until_hours_before.trim() === "" ? null : Number(c.promote_until_hours_before);
  }
  if (c.reminder_days !== undefined) {
    // Invalid text never reaches the API: the page blocks saving (see EventSettings).
    const days = parseReminderDays(c.reminder_days);
    if (days) patch.reminder_days = days;
  }
  if (c.attendance_enabled !== undefined) patch.attendance_enabled = c.attendance_enabled;
  if (c.attendance_request_days !== undefined) patch.attendance_request_days = num(c.attendance_request_days);
  if (c.attendance_deadline_days !== undefined) patch.attendance_deadline_days = num(c.attendance_deadline_days);
  if (c.contact_email !== undefined) patch.contact_email = c.contact_email.trim();
  if (c.registration_opens_at !== undefined) patch.registration_opens_at = fromLocalInput(c.registration_opens_at);
  if (c.registration_closes_at !== undefined) patch.registration_closes_at = fromLocalInput(c.registration_closes_at);
  if (c.submissions_enabled !== undefined) patch.submissions_enabled = c.submissions_enabled;
  if (c.submissions_open_at !== undefined) patch.submissions_open_at = fromLocalInput(c.submissions_open_at);
  if (c.submissions_close_at !== undefined) patch.submissions_close_at = fromLocalInput(c.submissions_close_at);
  if (c.submission_durations !== undefined) {
    // Invalid text never reaches the API: the page blocks saving (see EventSettings).
    const minutes = parseDurations(c.submission_durations);
    if (minutes) patch.submission_durations = minutes;
  }
  if (c.submission_limit !== undefined) {
    // "" = unlimited; anything but a whole number goes as text, so the API reports the field
    // (Number() would give NaN, which JSON sends as null = unlimited).
    const text = c.submission_limit.trim();
    const limit = Number(text);
    patch.submission_limit = text === "" ? null : Number.isInteger(limit) ? limit : text;
  }
  if (c.submission_hint_de !== undefined) patch.submission_hint_de = c.submission_hint_de;
  if (c.submission_hint_en !== undefined) patch.submission_hint_en = c.submission_hint_en;
  return patch as EventPatch;
}
